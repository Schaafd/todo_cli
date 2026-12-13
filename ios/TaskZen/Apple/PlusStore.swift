import Foundation
import Combine
import StoreKit

enum PlusPlan: String, CaseIterable, Identifiable {
    case monthly = "com.schaafd.TaskZen.plus.monthly"
    case yearly = "com.schaafd.TaskZen.plus.yearly"

    var id: String { rawValue }
    var name: String { self == .monthly ? "Monthly" : "Yearly" }
    var period: String { self == .monthly ? "month" : "year" }
    var usPrice: String { self == .monthly ? "US$4.99" : "US$49.99" }

    func matches(_ product: Product) -> Bool {
        guard product.id == id, product.type == .autoRenewable,
              let duration = product.subscription?.subscriptionPeriod, duration.value == 1 else { return false }
        return duration.unit == (self == .monthly ? .month : .year)
    }

    /// Both the storefront's offer and the subscriber's eligibility matter.
    /// Don't advertise a trial if Apple changes its terms or duration.
    func offersWeek(_ product: Product) async -> Bool {
        guard matches(product), let subscription = product.subscription,
              let offer = subscription.introductoryOffer, offer.type == .introductory,
              offer.paymentMode == .freeTrial, offer.price == 0, offer.periodCount == 1,
              Self.isWeek(offer.period) else { return false }
        guard await subscription.isEligibleForIntroOffer else { return false }
        return await !Self.usedIntroduction(in: subscription.subscriptionGroupID)
    }

    /// The eligibility flag can lag a just-expired trial. Check both billing
    /// periods in the current customer's signed history, including renewals.
    /// Never cache a rejection across App Store account changes.
    static func usedIntroduction(in group: String) async -> Bool {
        for await record in Transaction.all {
            guard case let .verified(sale) = record,
                  sale.productType == .autoRenewable, sale.ownershipType == .purchased,
                  sale.subscriptionGroupID == group else { continue }
            if #available(iOS 17.2, macCatalyst 17.2, *) {
                if sale.offer?.type == .introductory { return true }
            } else if sale.offerType == .introductory {
                return true
            }
        }
        return false
    }

    static func isWeek(_ period: Product.SubscriptionPeriod) -> Bool {
        (period.unit == .week && period.value == 1) || (period.unit == .day && period.value == 7)
    }
}

/// StoreKit is the source of access. A Markdown file, snapshot or user
/// preference can never grant a subscription.
@MainActor
final class PlusStore: ObservableObject {
    enum Operation { case purchase, restore }

    @Published private(set) var current: PlusPlan?
    @Published private(set) var checked = false
    @Published private(set) var products = [PlusPlan: Product]()
    @Published private(set) var trialPlans = Set<PlusPlan>()
    @Published private(set) var trialEnd: Date?
    @Published private(set) var loading = false
    @Published private(set) var operation: Operation?
    @Published private(set) var message: String?
    private(set) var sample = false
    private var listener: Task<Void, Never>?
    private var statusListener: Task<Void, Never>?
    private var serviceEnd: Date?
    private var expiry: Task<Void, Never>?
    private var pendingCheck: Task<Void, Never>?

    var unlocked: Bool { current != nil && (sample || (serviceEnd ?? .distantPast) > .now) }

    @discardableResult
    func start() -> Task<Void, Never>? {
        guard listener == nil, !sample else { return nil }
        listener = Task { [weak self] in
            for await event in Transaction.updates {
                guard !Task.isCancelled, let self else { return }
                await self.accept(event)
            }
        }
        // An expiration or a grace-period change need not deliver a new
        // purchase. Recheck the signed records while the app stays open.
        statusListener = Task { [weak self] in
            for await status in Product.SubscriptionInfo.Status.updates {
                guard !Task.isCancelled, let self else { return }
                guard case let .verified(transaction) = status.transaction,
                      PlusPlan(rawValue: transaction.productID) != nil,
                      self.current != nil || status.state == .inGracePeriod else { continue }
                await self.refresh()
            }
        }
        return Task { await refresh() }
    }

    deinit {
        listener?.cancel()
        statusListener?.cancel()
        expiry?.cancel()
    }

    #if (DEBUG && targetEnvironment(simulator)) || (ZEN_PREVIEW && targetEnvironment(macCatalyst))
    /// In-memory examples only. Never compiled into a release for a device.
    func useSample(unlocked: Bool) {
        sample = true
        current = unlocked ? .monthly : nil
        checked = true
    }
    #endif

    func refresh() async {
        guard !sample else { return }
        // Returning from the purchase sheet can trigger an app activation
        // and a transaction at the same time. Deliver each result in order
        // so purchase and restore always see their own completed check.
        let previous = pendingCheck
        let check = Task {
            await previous?.value
            await readEntitlements()
        }
        pendingCheck = check
        await check.value
        if pendingCheck == check { pendingCheck = nil }
    }

    /// An offline current transaction is valid through its signed end.
    /// Only a verified billing grace period may extend that date.
    static func accessDeadline(expires: Date, state: Product.SubscriptionInfo.RenewalState?,
                               grace: Date?, now: Date) -> Date? {
        if state == .inGracePeriod {
            guard let grace, grace > now else { return nil }
            return grace
        }
        guard state == nil || state == .subscribed, expires > now else { return nil }
        return expires
    }

    private static func verifiedDeadline(_ transaction: Transaction) async -> Date? {
        guard var end = transaction.expirationDate else { return nil }
        var state: Product.SubscriptionInfo.RenewalState?
        var grace: Date?
        // During a plan change the status may still describe a different
        // transaction in the same group. Never mix their dates.
        if let status = await transaction.subscriptionStatus,
           case let .verified(latest) = status.transaction,
           latest.id == transaction.id, latest.productID == transaction.productID {
            guard !latest.isUpgraded, latest.revocationDate == nil, let updated = latest.expirationDate else { return nil }
            end = min(end, updated)
            state = status.state
            if state == .inGracePeriod, case let .verified(renewal) = status.renewalInfo,
               renewal.originalTransactionID == transaction.originalID,
               renewal.currentProductID == transaction.productID {
                grace = renewal.gracePeriodExpirationDate
            }
        }
        return accessDeadline(expires: end, state: state, grace: grace, now: .now)
    }

    private func readEntitlements() async {
        var active: PlusPlan?
        var expires: Date?
        var trial: Date?
        for await result in Transaction.currentEntitlements {
            guard case let .verified(transaction) = result,
                  let plan = PlusPlan(rawValue: transaction.productID),
                  transaction.productType == .autoRenewable, transaction.revocationDate == nil,
                  !transaction.isUpgraded,
                  let deadline = await Self.verifiedDeadline(transaction),
                  deadline > (expires ?? .distantPast) else { continue }
            active = plan
            expires = deadline
            // Use only signed StoreKit information for a trial already in
            // progress, even if the catalog is offline or on another plan.
            trial = nil
            if #available(iOS 17.2, macCatalyst 17.2, *) {
                if transaction.offer?.type == .introductory, transaction.offer?.paymentMode == .freeTrial {
                    trial = transaction.expirationDate
                }
            } else if transaction.offerType == .introductory &&
                        transaction.offerPaymentModeStringRepresentation == "FREE_TRIAL" {
                trial = transaction.expirationDate
            }
        }
        guard !sample, !Task.isCancelled else { return }
        serviceEnd = expires
        if let end = trial, end <= Date.now { trial = nil }
        if trialEnd != trial { trialEnd = trial }
        if active != nil && !trialPlans.isEmpty { trialPlans = [] }
        if current != active {
            current = active
            message = nil
        }
        checked = true
        expiry?.cancel()
        if let expires {
            let delay = max(0.1, min(86_400, expires.timeIntervalSinceNow))
            expiry = Task { [weak self] in
                do {
                    try await Task.sleep(for: .seconds(delay))
                    await self?.refresh()
                } catch {}
            }
        }
    }

    func loadProducts() async {
        guard !sample, !loading, operation == nil else { return }
        loading = true
        defer { loading = false }
        message = nil
        products = [:]
        trialPlans = []
        do {
            let available = try await Product.products(for: PlusPlan.allCases.map(\.id))
            var catalog = [PlusPlan: Product]()
            var trials = Set<PlusPlan>()
            for product in available {
                guard let plan = PlusPlan(rawValue: product.id), plan.matches(product) else { continue }
                catalog[plan] = product
                if await plan.offersWeek(product) { trials.insert(plan) }
            }
            guard !unlocked && !Task.isCancelled else { return }
            products = catalog
            trialPlans = trials
            if catalog.isEmpty && operation == nil && !unlocked {
                message = "Plans are unavailable in this storefront. Try again or restore a purchase."
            }
        } catch {
            if operation == nil && !unlocked { message = "The App Store couldn’t load prices. Check your connection and try again." }
        }
    }

    func purchase(_ plan: PlusPlan,
                  using action: @MainActor (Product) async throws -> Product.PurchaseResult) async {
        guard let product = products[plan], operation == nil, !loading, !sample, !unlocked, checked else { return }
        operation = .purchase
        message = nil
        defer { operation = nil }
        // Account changes and purchases made on another device can make
        // the displayed offer stale. Never silently replace a trial with a sale.
        let eligible = await plan.offersWeek(product)
        guard !unlocked && !Task.isCancelled else { return }
        guard eligible == trialPlans.contains(plan) else {
            if eligible { trialPlans.insert(plan) } else { trialPlans = [] }
            message = "Your App Store offer changed. Review the price and try again."
            return
        }
        do {
            switch try await action(product) {
            case .success(let result): await accept(result)
            case .pending: message = "Awaiting approval. Plus will unlock after Apple confirms your purchase."
            case .userCancelled: break
            @unknown default: message = "Check your subscription status in the App Store."
            }
        } catch {
            message = "Purchase didn’t finish. \(error.localizedDescription)"
        }
    }

    private func accept(_ result: VerificationResult<Transaction>) async {
        guard case let .verified(transaction) = result else {
            message = "Couldn’t verify this purchase. Try Restore Purchases."
            return
        }
        guard PlusPlan(rawValue: transaction.productID) != nil else { return }
        let ended = transaction.revocationDate != nil || transaction.isUpgraded ||
            (transaction.expirationDate ?? .distantFuture) <= Date.now
        if ended {
            await refresh()
        } else {
            await confirmAccess()
        }
        if unlocked || ended {
            await transaction.finish()
        } else {
            message = "Apple is still confirming your access. Try Restore Purchases if this persists."
        }
    }

    /// A completed purchase or sync can briefly precede the updated
    /// entitlement set. Re-read only that signed set, never the purchase
    /// action or the sync that can present an authentication prompt.
    private func confirmAccess() async {
        await refresh()
        for delay in [100, 250, 550, 1_100] {
            guard !unlocked, !Task.isCancelled else { return }
            do { try await Task.sleep(for: .milliseconds(delay)) }
            catch { return }
            guard !unlocked else { return }
            await refresh()
        }
    }

    func restore() async {
        guard operation == nil, !sample else { return }
        operation = .restore
        message = nil
        defer { operation = nil }
        do {
            try await AppStore.sync()
            await confirmAccess()
            guard !Task.isCancelled else { return }
            message = unlocked ? "Purchases restored." :
                "No active Plus plan found. If you just subscribed, wait a moment and restore again."
        } catch { message = "Couldn’t restore purchases. \(error.localizedDescription)" }
    }
}
