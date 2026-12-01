import Observation

/// Unit PP1 (the lead's order of 29 Nov, point 3): the provider picked by hand at add account, ONE plain store. The phone writes it
/// (WelcomePhone/WelcomeProviderPick.swift, the only writer: framelook FL650); the model reads it before the detection's provider
/// (AddAccountOAuth.swift `oauthKind`). On the Mac nothing writes it, so it stays nil and the Mac's card reads as before.
@MainActor @Observable
final class AddAccountProviderPick {
    static let shared = AddAccountProviderPick()
    var picked: ProviderKind?
}
