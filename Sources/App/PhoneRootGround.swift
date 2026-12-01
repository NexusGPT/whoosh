#if os(iOS)
import SwiftUI

/// UNIT ST2, P3 (the lead's order of 29 Nov 2026 07:58): THE GROUND UNDER EVERYTHING (the owner, 21 Nov 02:27), the screen on top's ground token under the whole window, drawn by this leaf, which reads the router's top screen itself. A write
/// of the router's nav runs this view alone, in the same update (the ground follows in the same frame), and never PhoneRootStack's body, so it
/// hands the frame no new content and starts no round.
struct PhoneRootGround: View {
    var body: some View {
        PhoneFrameGrounds.ground(for: PhoneFrameKeys.topSurface).color.ignoresSafeArea(.container, edges: .all)
    }
}
#else
import SwiftUI

/// The Mac target compiles PhoneRootStack.swift, which names this view: the same ground for the Mac's compile.
struct PhoneRootGround: View {
    var body: some View {
        PhoneFrameGrounds.ground(for: PhoneFrameKeys.topSurface).color.ignoresSafeArea(.container, edges: .all)
    }
}
#endif
