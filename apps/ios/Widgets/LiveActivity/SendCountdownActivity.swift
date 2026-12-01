import ActivityKit
import AppIntents
import SwiftUI
import WidgetKit

// Screen 69: the Live Activity of a send in its undo window (the liveactivity part). The views are drawn once, in
// Sources/Features/LiveActivityPhone/SendCountdownView.swift, which this target compiles (apps/ios/project.yml, see
// docs/lanes/liveactivity.md "Outside the Owns"); the attributes come from SendCountdownAttributes.swift the same way. This file only
// lays them in the Lock Screen row and the Dynamic Island, and gives the Undo pill its intent.

@main
struct WhooshLiveActivityWidgets: WidgetBundle {
    var body: some Widget { SendCountdownActivity() }
}

struct SendCountdownActivity: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: SendCountdownAttributes.self) { context in
            SendCountdownCard(state: context.state, picture: mark, undo: undoButton(context))
                .activityBackgroundTint(WhooshPalette.background.color(.dark))
        } dynamicIsland: { context in
            DynamicIsland {
                DynamicIslandExpandedRegion(.leading) { SendCountdownTile(picture: mark) }
                DynamicIslandExpandedRegion(.center) { SendCountdownLines(state: context.state) }
                DynamicIslandExpandedRegion(.trailing) {
                    // the board's island row: mark, two lines, ring and Undo on one line
                    if context.state.phase == .undo {
                        HStack(spacing: SendCountdownMetrics.gap) { SendCountdownRing(state: context.state); undoButton(context) }
                    }
                }
            } compactLeading: {
                SendCountdownTile(size: SendCountdownMetrics.compactMark, picture: mark)
            } compactTrailing: {
                if context.state.phase == .undo { SendCountdownRing(state: context.state, size: SendCountdownMetrics.compactMark) }
            } minimal: {
                SendCountdownRing(state: context.state, size: SendCountdownMetrics.compactMark)
            }
        }
    }

    /// The app's icon: this extension's own copy of the app's icon asset (Assets.xcassets/AppMark.imageset).
    private var mark: Image { Image(SendCountdownMetrics.markAsset) }

    /// The Undo pill: a button whose intent runs in the app and cancels this send.
    private func undoButton(_ context: ActivityViewContext<SendCountdownAttributes>) -> some View {
        Button(intent: UndoSendIntent(outboxId: context.attributes.outboxId)) {
            SendCountdownUndoLabel(word: context.state.undoWord)
        }
        .buttonStyle(.plain)
    }
}
