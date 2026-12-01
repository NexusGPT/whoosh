import SwiftUI

/// UNIT ST2, P2 (the lead's order of 29 Nov 2026 07:58; the owner; his phone's start: the first pass 869 ms with
/// rounds=3, the marks scene_changes 1 and root_bodies 2): a round is one run of PhoneFrame's body, and the scene's phase read in that body
/// started one at every launch. The phase is watched HERE, by a leaf of its own: the scene becoming active runs this view alone. Its four
/// acts are the frame's as they were (PhoneFrame.swift:70 at 6291638fd), word for word. Always drawn: the frame's outermost chain holds it
/// (`.background { PhoneScenePhaseWatch() }`); clear, no touch, no accessibility.
struct PhoneScenePhaseWatch: View {
    @Environment(\.scenePhase) private var scenePhase   // K1.5 (a): the scene becoming active asks a read of the system's block

    var body: some View {
        Color.clear
            .allowsHitTesting(false).accessibilityHidden(true)
            .onChange(of: scenePhase, initial: true) { _, now in PhoneActLog.sceneMoved(active: now == .active, background: now == .background); if now == .active { PhoneSystemBlock.ask(.active); PhoneTouchRecord.install() }; if now == .background { PhoneActLog.startLeftForeground() } }   // K1.5 (a): the scene active; U2.1: a launch with no list writes its start line at the first background
    }
}
