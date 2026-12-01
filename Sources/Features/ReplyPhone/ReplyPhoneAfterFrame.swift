import SwiftUI
#if os(iOS)
import UIKit
#endif

/// Runs a piece of work AFTER the screen's first frame has been drawn (measured, 22 Nov: the first keyboard of a session loads on the main thread for 0.35 to 0.5 s once the
/// focus is asked, and nothing of the page can be drawn until it ends). On a phone: the first display tick after the call marks `first_frame` (the frame that held the first
/// build has been presented), the second runs the work, so one drawn frame is guaranteed between the opening and the focus. A fallback timer runs the work once if no display
/// tick comes (a screen that is off): the focus is never lost. Elsewhere: the next turn.
@MainActor
final class ReplyPhoneAfterFrame: NSObject {
    private static let fallbackSeconds = 0.25      // the longest the focus may wait for a display tick that does not come
    private var work: (@MainActor () -> Void)?
    private var ticks = 0
    #if os(iOS)
    private var link: CADisplayLink?
    #endif

    static func run(_ work: @escaping @MainActor () -> Void) {
        let h = ReplyPhoneAfterFrame()
        h.work = work
        #if os(iOS)
        let l = CADisplayLink(target: h, selector: #selector(tick(_:)))
        l.add(to: .main, forMode: .common)
        h.link = l
        DispatchQueue.main.asyncAfter(deadline: .now() + fallbackSeconds) { MainActor.assumeIsolated { h.finish() } }
        #else
        DispatchQueue.main.async { MainActor.assumeIsolated { ReplyPhoneMarks.mark("first_frame"); h.finish() } }
        #endif
    }

    #if os(iOS)
    @objc private func tick(_ l: CADisplayLink) {
        ticks += 1
        if ticks == 1 { ReplyPhoneMarks.mark("first_frame") }
        if ticks >= 2 { finish() }
    }
    #endif

    private func finish() {
        #if os(iOS)
        link?.invalidate(); link = nil
        #endif
        guard let w = work else { return }
        work = nil
        ReplyPhoneMarks.mark("first_frame")
        w()
    }
}
