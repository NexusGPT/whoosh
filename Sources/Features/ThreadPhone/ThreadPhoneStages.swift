import Foundation

/// UNIT S2 (the lead's order of 28 Nov 2026; the owner, 26 and 27 Nov).
/// A mail's open was ONE main-thread pass (219 ms on the closed Duo, 299 on the opened Duo, the lead's loaded Mac): the page built whole in
/// the tap's pass. Now the tap's pass draws the page's shell and the content comes in the main queue's next turns, each its own pass:
/// stage 0 the ground and the subject; stage 1 the summary card, the fold strips and the open message's head; stage 2 its body (written or
/// paper), its files and the cards. Each stage adds only below what stands (S2.2), no animation.
@MainActor
enum ThreadOpenStage {
    /// S2.4: a test copy launched with `--rig-open-one-pass` (and its socket, as PhoneRigDelay's input) draws all three in the open's pass,
    /// for the lead's comparison in one build. A Release iPhone build reads no test input.
    static let onePass: Bool = {
        #if os(macOS) || DEBUG
        let info = ProcessInfo.processInfo
        guard !(info.environment["WHOOSH_SOCKET_DIR"] ?? "").isEmpty else { return false }
        return info.arguments.contains("--rig-open-one-pass")
        #else
        return false
        #endif
    }()

    /// S2.3: the stack's top page's stage and the ms from its open's begin to each stage's pass end (-1 not yet), served on rows
    /// iphone-thread.open (`thread_stage`, `thread_stage_ms`).
    static var shown = 2
    static var shownMs: [Double] = [-1, -1, -1]
}

extension ThreadPhoneScreen {
    /// S6.1: the stage this page draws for the mail it shows: the page's stage while it is for that mail, else 0 (a new mail on the SAME page,
    /// the opened Duo's right half, draws its shell in the tap's own pass); the one-pass switch draws all. The same mail shown again keeps its
    /// stage: `stageFor` equals its id, and openStages runs only when the mail's id changes.
    func stageShown(_ id: String) -> Int { ThreadOpenStage.onePass ? 2 : stageFor == id ? stage : 0 }

    /// S2.1, S6.1, S6.3: the page's stages for the mail it shows. Stage 0 in the open's pass; the main queue's next turn, after that pass: stage 1;
    /// stage 1's marker, in the pass that drew it, advances to stage 2 a turn later (stageDrew); stage 2's marker records its pass's end. A newer
    /// open on the page drops an older advance. No timer, no polling.
    func openStages() {
        let id = ThreadPhoneState.shared.thread(m)?.messageId ?? ""
        page.openGen &+= 1
        page.openBegun = CFAbsoluteTimeGetCurrent()
        let g = page.openGen, page = page
        stageFor = id
        if ThreadOpenStage.onePass {
            stage = 2
            if page.onTop { ThreadOpenStage.shown = 2; ThreadOpenStage.shownMs = [-1, -1, -1] }
            DispatchQueue.main.async { guard page.openGen == g else { return }; if page.onTop { let t = page.sinceOpen(); ThreadOpenStage.shownMs = [t, t, t] } }
            return
        }
        stage = 0
        if page.onTop { ThreadOpenStage.shown = 0; ThreadOpenStage.shownMs = [-1, -1, -1] }
        DispatchQueue.main.async {      // enqueued in stage 0's pass: it runs after that pass
            guard page.openGen == g else { return }
            if page.onTop { ThreadOpenStage.shownMs[0] = page.sinceOpen() }
            stage = 1
            if page.onTop { ThreadOpenStage.shown = 1 }
        }
    }

    /// S6.3: stage `n`'s marker appeared in the pass that drew it (keyed by the mail, so it appears again for every mail on the same page); the
    /// main queue's next turn follows that pass: its end is recorded, and stage 1 advances to stage 2.
    func stageDrew(_ n: Int, _ id: String) {
        guard !ThreadOpenStage.onePass else { return }
        let g = page.openGen, page = page
        DispatchQueue.main.async {
            guard page.openGen == g, stageFor == id, stage == n else { return }
            if page.onTop { ThreadOpenStage.shownMs[n] = page.sinceOpen() }
            if n == 1 { stage = 2; if page.onTop { ThreadOpenStage.shown = 2 } }
        }
    }
}
