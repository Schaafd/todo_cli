import StoreKit
import SwiftUI

enum PlusFeature: String, CaseIterable, Identifiable {
    case packs = "Background packs"
    case subtasks = "Subtasks"
    case boards = "Boards"

    var id: Self { self }
    var symbol: String {
        switch self {
        case .packs: return "photo.on.rectangle.angled"
        case .subtasks: return "list.bullet.indent"
        case .boards: return "rectangle.split.3x1"
        }
    }
    var detail: String {
        switch self {
        case .packs: return "Explore wildlife, art, prints, color and gradients."
        case .subtasks: return "Turn a long note into small, checkable steps."
        case .boards: return "Drag work between columns as it moves along."
        }
    }
}

struct PlusBadge: View {
    var body: some View {
        Text("PLUS").font(.system(.caption2, design: .rounded, weight: .bold)).tracking(1)
            .padding(.horizontal, 7).padding(.vertical, 4)
            .foregroundStyle(Color.ink)
            .background(LinearGradient(colors: [.jade, .sky], startPoint: .leading, endPoint: .trailing),
                        in: Capsule())
            .accessibilityLabel("Task Zen Plus")
    }
}

/// Present over the calling view, keeping an unsaved draft or selection intact.
struct PlusSheet: View {
    @EnvironmentObject private var library: Library
    @Environment(\.dismiss) private var dismiss
    var feature: PlusFeature?

    var body: some View {
        NavigationStack {
            Membership(store: library.plus, feature: feature)
                .toolbar { ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }.accessibilityIdentifier("close-plus")
                } }
        }.preferredColorScheme(.dark).tint(Color.jade)
    }
}

struct Membership: View {
    @ObservedObject var store: PlusStore
    var feature: PlusFeature?
    @State private var choice = PlusPlan.monthly
    @State private var manage = false
    @Environment(\.dynamicTypeSize) private var textSize
    @Environment(\.purchase) private var purchase
    @Environment(\.accessibilityReduceTransparency) private var solid

    private var trial: Bool { !store.unlocked && store.trialPlans.contains(choice) }
    private var available: Bool { store.products[choice] != nil && store.checked && !store.sample }
    private var features: [PlusFeature] {
        guard let feature else { return PlusFeature.allCases }
        return [feature] + PlusFeature.allCases.filter { $0 != feature }
    }

    var body: some View {
        ScrollView {
            VStack(spacing: 22) {
                header
                VStack(alignment: .leading, spacing: 18) {
                    ForEach(features) { benefit in
                        HStack(alignment: .firstTextBaseline, spacing: 15) {
                            Image(systemName: benefit.symbol).foregroundStyle(Color.jade).frame(width: 26)
                                .accessibilityHidden(true)
                            VStack(alignment: .leading, spacing: 3) {
                                Text(benefit.rawValue).font(.headline)
                                Text(benefit.detail).foregroundStyle(Color.dim).font(.subheadline)
                            }
                        }.accessibilityElement(children: .combine)
                    }
                }.frame(maxWidth: .infinity, alignment: .leading)
                if store.unlocked {
                    active
                } else {
                    plans
                }
                if let message = store.message {
                    Text(message).font(.callout).foregroundStyle(Color.sun)
                        .multilineTextAlignment(.center).accessibilityIdentifier("plus-message")
                }
                footer
            }.padding(.horizontal, 22).padding(.bottom, 28)
                .frame(maxWidth: 530).frame(maxWidth: .infinity)
        }
        .background(Color.ink.ignoresSafeArea())
        .foregroundStyle(.white)
        .navigationBarTitleDisplayMode(.inline)
        .navigationTitle("Task Zen Plus")
        .manageSubscriptionsSheet(isPresented: $manage)
        .onChange(of: manage) { _, showing in if !showing { Task { await store.refresh() } } }
        .onChange(of: store.unlocked) { _, active in
            if !active { Task { await loadPlans() } }
        }
        .task {
            await store.refresh()
            if !store.unlocked { await loadPlans() }
        }
    }

    private var header: some View {
        VStack(spacing: 12) {
            Mark(size: 54).shadow(color: .black, radius: 15)
            Text(store.unlocked ? (store.trialEnd == nil ? "Plus is active" : "Your free trial") : "Task Zen Plus")
                .font(.system(.largeTitle, design: .serif).weight(.medium))
                .multilineTextAlignment(.center)
                .accessibilityAddTraits(.isHeader)
        }
        .padding(.top, 38).padding(.bottom, 22)
        .frame(maxWidth: .infinity, minHeight: 184)
        .background {
            GeometryReader { proxy in
                Image(uiImage: UIImage(named: "Aurora.jpg") ?? UIImage()).resizable().scaledToFill()
                    .frame(width: proxy.size.width, height: proxy.size.height).clipped()
                    .overlay(LinearGradient(colors: [Color.ink.opacity(solid ? 0.8 : 0.14), Color.ink.opacity(0.28), .ink],
                                            startPoint: .top, endPoint: .bottom))
            }.accessibilityHidden(true)
        }
        .clipShape(RoundedRectangle(cornerRadius: 28, style: .continuous))
        .accessibilityIdentifier("plus-heading")
    }

    private var active: some View {
        VStack(spacing: 12) {
            if store.sample { Text("Sample workspace · no purchases").foregroundStyle(Color.dim) }
            else {
                if let end = store.trialEnd {
                    Label("Trial ends \(end.formatted(date: .abbreviated, time: .shortened))",
                          systemImage: "calendar").foregroundStyle(Color.jade)
                        .accessibilityIdentifier("trial-end")
                    Text("Check your next billing date or cancel in Manage Subscription.")
                        .font(.footnote).foregroundStyle(Color.dim)
                        .multilineTextAlignment(.center)
                }
                Text((store.current?.name ?? "Plus") + " subscription").font(.headline)
                Button("Manage Subscription") { manage = true }
                    .buttonStyle(.bordered).controlSize(.large).disabled(store.operation != nil)
            }
        }
    }

    private var plans: some View {
        VStack(spacing: 10) {
            ForEach(PlusPlan.allCases) { plan in
                let selected = choice == plan
                let product = store.products[plan]
                let intro = store.trialPlans.contains(plan)
                Button { choice = plan } label: {
                    let layout = textSize.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading)) :
                        AnyLayout(HStackLayout(spacing: 12))
                    layout {
                        Label(plan.name, systemImage: selected ? "checkmark.circle.fill" : "circle")
                            .foregroundStyle(selected ? Color.jade : .white).font(.headline)
                        if !textSize.isAccessibilitySize { Spacer() }
                        VStack(alignment: textSize.isAccessibilitySize ? .leading : .trailing, spacing: 3) {
                            Text(priceLabel(product, for: plan)).font(.body.weight(.semibold)).foregroundStyle(.white)
                            if intro { Text("First 7 days free").font(.footnote).foregroundStyle(Color.jade) }
                        }
                    }.frame(maxWidth: .infinity, minHeight: 38, alignment: .leading).padding(12)
                        .background(selected ? Color.jade.opacity(0.08) : .white.opacity(0.05),
                                    in: RoundedRectangle(cornerRadius: 17))
                        .overlay(RoundedRectangle(cornerRadius: 17).strokeBorder(
                            selected ? Color.jade : .white.opacity(0.18), lineWidth: selected ? 1.6 : 0.8))
                }.buttonStyle(.plain).accessibilityAddTraits(selected ? .isSelected : [])
                    .disabled(product == nil || store.operation != nil)
                    .accessibilityLabel(plan.name + (intro ? ", first seven days free, then " : ", ") + priceLabel(product, for: plan))
                    .accessibilityIdentifier("plus-" + plan.period)
            }
            if store.loading || !store.checked {
                ProgressView("Checking the App Store…").frame(minHeight: 52)
            } else if store.sample {
                Text("Purchases are off in this sample.").font(.footnote)
            } else if available, let price = store.products[choice]?.displayPrice {
                if trial {
                    Text("7 days free, then \(price) per \(choice.period)")
                        .font(.headline).multilineTextAlignment(.center)
                        .accessibilityIdentifier("trial-terms")
                }
                Button {
                    let plan = choice
                    Task { await store.purchase(plan) { try await purchase($0) } }
                } label: {
                    Group {
                        if store.operation == .purchase { ProgressView("Confirming purchase…") }
                        else if trial { Text("Start 7-day free trial").fontWeight(.semibold) }
                        else { Text("Subscribe · \(price) / \(choice.period)").fontWeight(.semibold) }
                    }.frame(maxWidth: .infinity, minHeight: 36)
                }.buttonStyle(.borderedProminent).controlSize(.large)
                    .tint(Color.jade).foregroundStyle(Color.ink)
                    .disabled(store.operation != nil).accessibilityIdentifier("subscribe")
            } else {
                Button("Retry prices") { Task { await loadPlans() } }
                    .buttonStyle(.bordered).controlSize(.large).disabled(store.operation != nil)
            }
            Text((trial ? "Cancel at least 24 hours before the trial ends to avoid a charge. " : "") +
                 "Billed to your Apple Account. Renews automatically each \(choice.period) until canceled. Manage or cancel in Settings → Apple Account → Subscriptions.")
                .font(.footnote).foregroundStyle(Color.dim).multilineTextAlignment(.center)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    private func priceLabel(_ product: Product?, for plan: PlusPlan) -> String {
        if let product { return product.displayPrice + " / " + plan.period }
        if store.sample { return plan.usPrice + " / " + plan.period }
        return store.loading || !store.checked ? "Checking…" : "Unavailable"
    }

    private func loadPlans() async {
        await store.loadProducts()
        if store.products[choice] == nil, let first = PlusPlan.allCases.first(where: { store.products[$0] != nil }) {
            choice = first
        }
    }

    private var footer: some View {
        VStack(spacing: 10) {
            Text("Lists, natural-language capture, alerts and sync stay free. You can always read and finish your existing subtasks.")
                .font(.footnote).multilineTextAlignment(.center).foregroundStyle(Color.dim)
            Button {
                Task { await store.restore() }
            } label: {
                if store.operation == .restore { ProgressView("Restoring purchases…") }
                else { Text("Restore Purchases") }
            }
            .frame(minHeight: 44).disabled(store.operation != nil || store.sample)
            .accessibilityIdentifier("restore-plus")
            ViewThatFits {
                HStack(spacing: 22) { links }
                VStack { links }
            }.font(.footnote)
        }.tint(Color.jade)
    }

    @ViewBuilder private var links: some View {
        Link("Privacy Policy", destination: URL(string: "https://github.com/Schaafd/todo_cli/blob/codex/task-zen/ios/TaskZenGuide/Privacy.md")!)
        Link("Terms of Use", destination: URL(string: "https://www.apple.com/legal/internet-services/itunes/dev/stdeula/")!)
    }
}
