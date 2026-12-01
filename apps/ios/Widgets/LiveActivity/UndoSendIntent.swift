import AppIntents
import Foundation

// The Undo pill's intent (screen 69). A LiveActivityIntent runs in the APP's process, so this file is compiled into the app target too
// (apps/ios/project.yml, docs/lanes/liveactivity.md "Outside the Owns"). It does one thing: names the send in a notification; the app's
// SendCountdownController (Sources/Features/LiveActivityPhone) cancels it. The notification's name and key are typed again here because this
// file cannot import the package; checks/liveactivityphone-check.py reads both and fails when they differ.
struct UndoSendIntent: LiveActivityIntent {
    static let title: LocalizedStringResource = "Undo"

    @Parameter(title: "Send")
    var outboxId: String

    init() {}

    init(outboxId: String) {
        self.outboxId = outboxId
    }

    func perform() async throws -> some IntentResult {
        NotificationCenter.default.post(name: Notification.Name("whoosh.liveactivity.undo"), object: nil, userInfo: ["outboxId": outboxId])
        return .result()
    }
}
