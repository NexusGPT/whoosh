import Foundation

/// The iPhone Live Activity part's registrations for the socket: the rows that report what the system holds, and the door of the preview
/// host. Needs one line in FeatureRegistry.all (docs/lanes/liveactivity.md "Outside the Owns": `LiveActivityPhoneFeature.self`).
public enum LiveActivityPhoneFeature: FeatureModule {
    public static let id = "liveactivity"
    public static let surfaces: [String] = [LiveActivityPhoneIds.surface]

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        [
            LiveActivityPhoneIds.activity: { _ in LiveActivityPhoneProbe.activities() },
            LiveActivityPhoneIds.status: { _ in LiveActivityPhoneProbe.status() },
            LiveActivityPhoneIds.preview: { _ in LiveActivityPhoneProbe.preview() },
        ]
    }

    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        [
            // the screen's door: setting the overlay word makes the router open the registered screen (docs/IPHONE-CONTRACT.md section 1)
            LiveActivityPhoneIds.open: { m in m.overlay = LiveActivityPhoneIds.overlay; return true },
            LiveActivityPhoneIds.back: { m in m.overlay = nil; return true },
            LiveActivityPhoneIds.undo: { _ in LiveActivityPhoneProbe.tapUndo() },
        ]
    }
}
