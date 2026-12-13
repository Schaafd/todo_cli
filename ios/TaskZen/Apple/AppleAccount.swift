import AuthenticationServices
import Combine
import CryptoKit
import Security

/// A private profile on this installation. No workspace, StoreKit entitlement,
/// email, Apple name, identity token or authorization code belongs here.
struct Profile: Equatable, Codable, Sendable {
    var name = ""
    var home: Lens = .today
}

struct ProfileRecord: Codable, Equatable, Sendable {
    // Forget the identifier on sign-out. A returning Apple user can still
    // recover their preferences. A different Apple user starts fresh.
    var subject: String?
    let fingerprint: Data
    var profile: Profile

    init(subject: String, saved: ProfileRecord?) {
        self.subject = subject
        fingerprint = Data(SHA256.hash(data: Data(("apple/" + subject).utf8)))
        profile = saved?.fingerprint == fingerprint ? saved?.profile ?? Profile() : Profile()
    }
}

protocol ProfileStorage: Sendable {
    func read() async throws -> ProfileRecord?
    func write(_ entry: ProfileRecord?) async throws
}

/// Keep keychain I/O away from animation and task-entry work on the main thread.
actor ProfileKeychain: ProfileStorage {
    private let service: String
    init(service: String = "com.schaafd.TaskZen.apple-profile") { self.service = service }

    private var key: [String: Any] {
        [kSecClass as String: kSecClassGenericPassword,
         kSecAttrService as String: service,
         kSecAttrAccount as String: "profile",
         kSecAttrSynchronizable as String: false,
         kSecUseDataProtectionKeychain as String: true]
    }

    func read() throws -> ProfileRecord? {
        var query = key
        query[kSecReturnData as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne
        var stored: CFTypeRef?
        let status = SecItemCopyMatching(query as CFDictionary, &stored)
        if status == errSecItemNotFound { return nil }
        guard status == errSecSuccess, let data = stored as? Data else {
            throw ZenError("Unlock your device to check your profile.")
        }
        return try JSONDecoder().decode(ProfileRecord.self, from: data)
    }

    func write(_ entry: ProfileRecord?) throws {
        guard let entry else {
            let result = SecItemDelete(key as CFDictionary)
            guard result == errSecSuccess || result == errSecItemNotFound else {
                throw ZenError("Couldn’t remove your local profile.")
            }
            return
        }
        let fields = [kSecAttrAccessible as String: kSecAttrAccessibleWhenUnlockedThisDeviceOnly,
                      kSecValueData as String: try JSONEncoder().encode(entry)] as [String: Any]
        var status = SecItemUpdate(key as CFDictionary, fields as CFDictionary)
        if status == errSecItemNotFound {
            let item = key.merging(fields) { _, value in value }
            status = SecItemAdd(item as CFDictionary, nil)
        }
        guard status == errSecSuccess else { throw ZenError("Couldn’t save your local profile.") }
    }
}

@MainActor
final class AppleAccount: ObservableObject {
    typealias Credential = ASAuthorizationAppleIDProvider.CredentialState
    typealias Verification = @Sendable (String) async throws -> Credential
    private let storage: any ProfileStorage
    private let verify: Verification
    private var record: ProfileRecord?
    private var attempt: String?
    private var revision = 0
    let enabled: Bool
    @Published private(set) var profile: Profile?
    @Published private(set) var hasSavedProfile = false
    @Published private(set) var working = false
    @Published private(set) var message: String?

    init(enabled: Bool, storage: any ProfileStorage = ProfileKeychain(),
         verify: @escaping Verification = { id in
             try await ASAuthorizationAppleIDProvider().credentialState(forUserID: id)
         }) {
        self.enabled = enabled
        self.storage = storage
        self.verify = verify
    }

    /// Apple authenticates through the native sheet. This app has no server
    /// session. Check the returned state and the OS credential before use.
    func prepare(_ request: ASAuthorizationAppleIDRequest) {
        guard enabled, !working else { return }
        message = nil
        let state = UUID().uuidString
        attempt = state
        request.state = state
        request.requestedScopes = []
    }

    func finish(_ result: Result<ASAuthorization, Error>) async {
        guard enabled, attempt != nil else { return }
        switch result {
        case .failure(let error):
            attempt = nil
            if (error as? ASAuthorizationError)?.code != .canceled {
                message = "Apple couldn’t sign you in. Check your Apple Account and try again."
            }
        case .success(let authorization):
            let credential = authorization.credential as? ASAuthorizationAppleIDCredential
            await accept(subject: credential?.user, state: credential?.state)
        }
    }

    func accept(subject: String?, state: String?) async {
        guard enabled, !working, let expected = attempt else { return }
        attempt = nil
        guard let subject, !subject.isEmpty, state == expected else {
            message = "The sign-in response didn’t match. Please try again."
            return
        }
        await check(subject)
    }

    func refresh() async {
        guard enabled, !working, attempt == nil else { return }
        await check(nil)
    }

    private func check(_ signingIn: String?) async {
        let token = begin()
        defer { if revision == token { working = false } }
        do {
            let saved = try await storage.read()
            guard revision == token else { return }
            hasSavedProfile = saved != nil
            guard let subject = signingIn ?? saved?.subject else {
                profile = nil
                record = nil
                return
            }
            let state = try await verify(subject)
            guard revision == token else { return }
            switch state {
            case .authorized:
                let next = ProfileRecord(subject: subject, saved: saved)
                if saved != next { try await storage.write(next) }
                guard revision == token else { return }
                record = next
                profile = next.profile
                hasSavedProfile = true
            case .revoked, .notFound, .transferred:
                if saved?.subject == subject { try await storage.write(nil) }
                guard revision == token else { return }
                hasSavedProfile = saved != nil && saved?.subject != subject
                profile = nil
                record = nil
                message = "Your Apple connection changed. Sign in again when you’re ready."
            @unknown default:
                throw ZenError("Apple couldn’t confirm your account.")
            }
        } catch {
            guard revision == token else { return }
            profile = nil
            record = nil
            message = "Couldn’t verify your profile. Unlock your device, check your connection and retry. Your tasks are available."
        }
    }

    func update(_ edits: Profile) async {
        guard enabled, !working, var next = record, next.subject != nil else { return }
        next.profile.name = String(edits.name.split(whereSeparator: \.isWhitespace).joined(separator: " ").prefix(32))
        next.profile.home = edits.home
        guard next != record else { return }
        await persist(next)
    }

    func signOut() async {
        guard enabled, !working, var next = record else { return }
        next.subject = nil
        await persist(next)
    }

    /// Revocation takes precedence over a pending sign-in or foreground check.
    func remove(revoked: Bool = false) async {
        guard enabled, revoked || !working else { return }
        attempt = nil
        if revoked { record = nil; profile = nil }
        await persist(nil)
        if !hasSavedProfile && message == nil {
            message = revoked ? "Apple access was revoked. You’re signed out." :
                "Profile deleted. You can also stop using Sign in with Apple for Task Zen in Settings."
        }
    }

    private func begin() -> Int {
        revision &+= 1
        working = true
        message = nil
        return revision
    }

    private func persist(_ next: ProfileRecord?) async {
        let token = begin()
        defer { if revision == token { working = false } }
        do {
            try await storage.write(next)
            guard revision == token else { return }
            hasSavedProfile = next != nil
            record = next?.subject == nil ? nil : next
            profile = record?.profile
        } catch {
            if revision == token {
                message = "Couldn’t update your profile in Keychain. Unlock your device and try again."
            }
        }
    }
}
