import AuthenticationServices
import SwiftUI

struct AccountLink: View {
    @ObservedObject var account: AppleAccount

    var body: some View {
        NavigationLink { AccountView(account: account) } label: {
            LabeledContent {
                if let profile = account.profile {
                    Text(profile.name.isEmpty ? "Signed in" : profile.name).lineLimit(1)
                } else if account.enabled {
                    Text("Sign in")
                }
            } label: {
                Label("Account", systemImage: "person.crop.circle")
            }
        }.accessibilityIdentifier("account-settings")
    }
}

struct ProfileShortcut: View {
    @ObservedObject var account: AppleAccount
    @EnvironmentObject private var desk: Desk

    var body: some View {
        if let home = account.profile?.home {
            Button { desk.choose(home) } label: {
                Label("Home · \(home.title)", systemImage: "house")
            }
        }
    }
}

private struct AccountView: View {
    @ObservedObject var account: AppleAccount
    @EnvironmentObject private var desk: Desk
    @State private var deleting = false
    @State private var draft = Profile()

    var body: some View {
        Form {
            Section {
                VStack(spacing: 12) {
                    Mark(size: 54).accessibilityHidden(true)
                    Text(account.profile.map { $0.name.isEmpty ? "Signed in with Apple" : $0.name } ?? "Make it yours")
                        .font(.title2.weight(.medium))
                    if account.profile == nil {
                        Text("Sign in to save a name and a shortcut to your favorite list on this device.")
                            .font(.callout).foregroundStyle(.secondary)
                    }
                }
                .multilineTextAlignment(.center).frame(maxWidth: .infinity).padding(.vertical, 6)
            }.listRowBackground(Color.clear)

            if let profile = account.profile {
                Section {
                    TextField("Display name (optional)", text: $draft.name)
                        .textContentType(.nickname)
                        .onChange(of: draft.name) { _, value in
                            if value.count > 32 { draft.name = String(value.prefix(32)) }
                        }
                    Picker("Home list", selection: $draft.home) {
                        ForEach(Lens.allCases) { lens in Label(lens.title, systemImage: lens.icon).tag(lens) }
                    }
                    if profile != draft {
                        Button("Save changes") {
                            Task {
                                await account.update(draft)
                                if let saved = account.profile, account.message == nil { draft = saved }
                            }
                        }
                    } else {
                        Button {
                            desk.choose(profile.home)
                            desk.panel = nil
                        } label: { Label("Open \(profile.home.title)", systemImage: "house") }
                    }
                } footer: {
                    Text("Find your Home shortcut under More in Calm mode. Task Zen still opens where you left off.")
                }
                Section {
                    Button("Sign out") { Task { await account.signOut() } }
                } footer: {
                    Text("Your profile stays in this device’s Keychain for your next sign-in. Signing in with a different Apple Account replaces it.")
                }
            } else {
                Section {
                    if account.enabled {
                        SignInWithAppleButton(.signIn, onRequest: { account.prepare($0) }, onCompletion: { result in
                            Task { await account.finish(result) }
                        })
                        .signInWithAppleButtonStyle(.white).frame(height: 52)
                        .listRowInsets(EdgeInsets()).listRowBackground(Color.clear)
                    } else {
                        Label("Sign in with Apple is unavailable in this preview.", systemImage: "person.crop.circle")
                            .accessibilityIdentifier("sample-account")
                    }
                } footer: {
                    Text("Sign-in is optional. Apple verifies your identity without sharing your name or email with Task Zen.")
                }
            }
            if account.working { ProgressView("Checking your profile…") }
            if let message = account.message {
                Section { Text(message).font(.callout) }
            }
            Section {
                Text("Your tasks, iCloud Drive folder, Reminders and Plus subscription are independent of this profile. Signing out or deleting it leaves your workspace accessible on this device.")
                    .font(.callout).foregroundStyle(.secondary)
                if account.hasSavedProfile {
                    Button("Delete profile", role: .destructive) { deleting = true }
                }
                Link("Manage Sign in with Apple", destination: URL(string: "https://support.apple.com/en-us/102571")!)
            } header: { Text("Your data") } footer: {
                Text("To disconnect from Apple as well, open your device’s Settings → your name → Sign in with Apple → Task Zen → Delete.")
            }
        }
        .disabled(account.working)
        .onChange(of: account.profile, initial: true) { _, next in draft = next ?? Profile() }
        .navigationTitle("Account").navigationBarTitleDisplayMode(.inline)
        .confirmationDialog("Delete your Task Zen profile?", isPresented: $deleting, titleVisibility: .visible) {
            Button("Delete profile", role: .destructive) { Task { await account.remove() } }
            Button("Cancel", role: .cancel) {}
        } message: {
            Text("This permanently removes your Apple identifier, saved name and Home shortcut from this device. Your tasks and Plus subscription stay as they are.")
        }
    }
}
