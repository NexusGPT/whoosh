import SwiftUI

/// Registration of the background download's hooks (lane bg-hooks). Listed in FeatureRegistry.all by the lead.
/// The socket region `mac-main.background` has one row: what the app read, what the engine was told, and what that makes the
/// crawl do (see BackgroundState.row).
public enum BackgroundWorkFeature: FeatureModule {
    public static let id = "bg-hooks"
    public static let region = "mac-main.background"

    public static func rowSources() -> [String: (AppModel) throws -> [ControlRow]] {
        [region: { m in
            var row = BackgroundState.shared.row(floor: WhooshConstants.ATTACHMENT_INDEX_BATTERY_MIN, enginePause: BackgroundState.enginePause(m.core))
            row["model"] = MeaningModelStore.shared.state.key
            return [row]
        },
         MeaningModelDoor.region: { _ in [MeaningModelDoor.row()] }]
    }

    /// The buttons of the search model's row, for a check: Download (or Retry) starts the download, false when nothing can start;
    /// Cancel stops the running one, false when none runs.
    public static func clickTargets() -> [String: (AppModel) -> Bool] {
        [MeaningModelDoor.downloadId: { _ in MeaningModelStore.shared.startInBackground() },
         MeaningModelDoor.cancelId: { _ in MeaningModelStore.shared.cancel() }]
    }

    /// Draws nothing. The shell asks every feature for its view at launch, the one launch hook a feature has (EmbeddingFeature
    /// does the same): the first reading of the battery and heat is taken here, off the main thread.
    #if os(iOS)
    public static func view(for slot: SurfaceSlot) -> AnyView? { nil }   // ST4 S5: the walk runs inside the first body; the phone starts the work after the first frame (AppLaunch) or in a background task's run
    #else
    public static func view(for slot: SurfaceSlot) -> AnyView? { BackgroundWork.start(); return nil }
    #endif
}
