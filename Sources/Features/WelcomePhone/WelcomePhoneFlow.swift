import Foundation
import Observation

/// The first launch on the phone. Mail data stays in the core; this holds only what the quick start's screens own.
/// Properties the add path and the scan path write (WelcomeAddFlow.swift, WelcomeScanFlow.swift) are `internal` on purpose: an extension in another file cannot write `private(set)`.
@MainActor @Observable
final class WelcomePhoneFlow {
    static let shared = WelcomePhoneFlow()
    /// The "seen" flag: a real phone that finished the quick start once (read by Settings, General, "Quick start": SettingsPhoneQuickStart.seen).
    static let doneKey = "whoosh.welcomephone.done"

    var step: WelcomeStep
    var refusal: WelcomeRefusal?
    var arrived: [PhoneAccount] = []
    var total = 0
    /// "", "allowed", "declined", or "skipped-in-test" (a test copy never asks the system).
    private(set) var notifyAnswer = ""
    private(set) var asked = 0
    var scans = 0
    /// The camera: asked only after the tap on "Scan the code from your Mac" (docs/PRD.md:38). `cameraAsks` counts the asks, `cameraAnswer`
    /// is "", "granted", "denied" or "skipped-in-test"; `cameraAskedOn` names the step the ask came from.
    var cameraAsks = 0
    var cameraAnswer = ""
    var cameraAskedOn = ""
    /// The veil lift: a new id plays it once over the inbox; its start is the tap.
    private(set) var liftId = 0
    private(set) var liftStart: Date?
    /// Step 2's try-it: the word typed in the stage's field, and whether the field holds the keyboard (the socket's `type` lands here).
    var tryText = ""
    var tryFocused = false
    /// Step 8: the choice whose options are open under its row ("draft", "search", "voice"), or "".
    var openChoice = ""
    /// the last step change went back (Back), so the next stage comes in from the leading side
    var movedBack = false
    /// Settings, General, "Show again" (SPEC A170): the quick start replays over a phone that has accounts. True from `showAgain` until the walk
    /// ends; while it is true the "seen" flag is never written, Skip at 6 goes on to 7 (there is no empty inbox), and the end returns to the opener.
    private(set) var replaying = false
    /// The screen word that opened the replay (Settings): the end of the replay puts the person back there, not on the inbox.
    private(set) var replayReturn = ""
    /// Whether the last end of the walk wrote (on a real phone) or would write (in a test copy, which never writes) the "seen" flag.
    private(set) var lastEndWritesFlag: Bool?
    /// Ruling A1 (lead, 24 Nov): step 7's way on opened the AI settings' page through the router (WelcomeAIWay). The quick start steps aside
    /// while that page is on top of the stack (it is drawn OVER the stack, WelcomePhoneRoot) and comes back on step 7 when the stack is back to
    /// its depth before the open (`asideDepth`). Main actor.
    var aside = false
    @ObservationIgnored var asideDepth = 0; @ObservationIgnored var aloneAsk = false   // aloneAsk: 8a shown alone over the app (NoticeLive.askOnce): one screen
    @ObservationIgnored var arrival: Task<Void, Never>?
    @ObservationIgnored lazy var mac = WelcomeMacSide()

    private init() {
        // A phone that finished the welcome but lost every account (it was removed) shows it again (PhoneRoot.launchIsDone, tested).
        step = PhoneRoot.launchIsDone(flagDone: UserDefaults.standard.bool(forKey: Self.doneKey), accounts: CoreHost.shared.core.accounts().count,
                                      testCopy: WelcomeTestCopy.on) ? .done : .first
    }

    var complete: Bool { total > 0 && arrived.count == total }

    // MARK: moving between steps (the Mac's FirstStartModel rules, its steps 6 to 10 as the phone has them)

    func go(_ to: WelcomeStep) {
        if to == .search, step != .search { tryText = ""; tryFocused = false }   // the try-it starts empty each time, as the Mac's step 2
        WelcomeReads.shared.load()   // the reads of the steps to come start now, off the main thread; this step draws what is known (round 13)
        if to == .account, step != .account { enterAccount() }
        if step == .account, to != .account { leaveAccount() }
        movedBack = to.number < step.number   // the stage slides in the direction of travel (WelcomeCoachContent.stageMove)
        step = to
    }

    /// Continue: 1 to 5 one step on; 6 is the add card's own Continue (WelcomeAddFlow.submit); the arrived accounts, 7 and 8 go on.
    @discardableResult
    func next(_ m: AppModel) -> Bool {
        switch step {
        case .first: go(.search)
        case .search: go(.swipes)
        case .swipes: go(.labels)
        case .labels: go(.privacy)
        case .privacy: go(.account)
        case .account: return submit(m)
        case .arriving: skipArrival(m); go(.ai)
        case .ai: go(.replies)
        case .replies: openChoice = ""; WelcomeReads.shared.applyReplies(RepliesStepModel.shared); go(.notify)   // written off the main thread
        default: return false
        }
        return true
    }

    /// Back: one step back; none at step 1; Cancel on the scanner returns to screen 6.
    @discardableResult
    func back() -> Bool {
        switch step {
        case .search: go(.first)
        case .swipes: go(.search)
        case .labels: go(.swipes)
        case .privacy: go(.labels)
        case .account: go(.privacy)
        case .scanning: go(.account)
        case .ai: go(.account)
        case .replies: go(.ai)
        case .notify: if aloneAsk { finish(AppModel.shared) } else { go(.replies) }   // shown alone: back where he was
        default: return false
        }
        return true
    }

    /// Skip: 1 to 5 jump to 6; at 6 the inbox (8c when it has no account); at 7 and 8 one step on.
    @discardableResult
    func skip() -> Bool {
        switch step {
        case .first, .search, .swipes, .labels, .privacy: go(.account)
        // the Mac's skipToEmptyInbox: the quick start ends on the inbox (the flag set, the veil lifts); with no account it is the inbox's own
        // empty state, "No account yet" and Add account (screen 8c). A replay has accounts: it goes on to 7.
        case .account: if replaying { go(.ai) } else { finish(AppModel.shared) }
        case .ai: go(.replies)
        case .replies: go(.notify)
        default: return false
        }
        return true
    }

    /// "No Mac yet" on the scanner or its refusal: screen 6, where the person types an address and a password.
    func noMacYet() { if step == .scanning || step == .refused { go(.account) } }

    // MARK: notifications, asked once (8a), then the veil lifts (8b)

    func answerNotify(allow: Bool, _ m: AppModel) {
        guard step == .notify, asked == 0 else { return }
        asked = 1
        if !allow { notifyAnswer = "declined"; return finish(m) }
        Task { [weak self] in
            let answer = await WelcomeNotifications.request()
            self?.notifyAnswer = answer
            self?.finish(m)
        }
    }

    /// The quick start ends: the flag is set, the inbox takes the window and the veil lifts over it once (WelcomeLift).
    func finish(_ m: AppModel) {
        lastEndWritesFlag = !replaying; aloneAsk = false
        if !WelcomeTestCopy.on && !replaying { UserDefaults.standard.set(true, forKey: Self.doneKey) }
        if replaying {   // back where the person was (Settings); the lift belongs to a first run, over the inbox
            replaying = false
            go(.done)
            m.surface = replayReturn.isEmpty ? "iphone-inbox" : replayReturn
            return
        }
        liftStart = Date(); liftId += 1
        go(.done)
        m.surface = "iphone-inbox"
    }

    /// The lift's window is over (WelcomeLift's own task, at start + WelcomeLiftTimeline.totalS): it leaves the tree, so no timeline of the quick
    /// start stays alive at rest (lead, 23 Nov: the timeline had ticked at the display's rate for the rest of the run). A later lift has its own id.
    func endLift(_ id: Int) { if id == liftId { liftStart = nil } }

    /// Settings, General, "Show again": step 1 over a phone that has accounts. The "seen" flag keeps its value; the end returns to `m.surface`.
    func showAgain(_ m: AppModel) {
        let opener = m.surface
        reset()
        replayReturn = opener == WelcomePhoneFeature.surface ? "" : opener
        replaying = true
        step = .first
        m.surface = WelcomePhoneFeature.surface
    }

    /// `fixture reset`: the leftovers a person (or a check) could leave on the quick start's screens go: the try-it's word, an open choice
    /// of step 8, the 6a route opened by its test door (and the 6a screen it led to). The STEP stays: a check that judges the welcome starts
    /// it with its own door (test-restart), and every other check has left the quick start already (step done), which a reset must not undo.
    func fixtureReset() {
        tryText = ""; tryFocused = false; openChoice = ""; aside = false
        WelcomeTransfer.testOpen = false
        if step == .scanning || step == .refused || step == .arriving { arrival?.cancel(); go(.account) }
    }

    /// The test door: the first launch again, as a fresh install would show it. Only a test copy calls it.
    func restartForTest(_ m: AppModel) {
        reset()
        replaying = false; replayReturn = ""; aside = false
        step = .first
        m.surface = WelcomePhoneFeature.surface
    }

    /// What a new walk starts without: the scan, the arrival, the asks, the add card.
    private func reset() {
        arrival?.cancel(); runner.stop()
        refusal = nil; arrived = []; total = 0; notifyAnswer = ""; asked = 0; scans = 0
        cameraAsks = 0; cameraAnswer = ""; cameraAskedOn = ""; openChoice = ""
        RepliesStepModel.shared.reset(); WelcomeReads.shared.resetReplies()
        runner.model.startOver(); WelcomeProviderPick.shared.reset()
    }
}

/// A test copy: a launch by the test tools, which name a control socket or the hidden rig. It never asks the system for the camera or
/// for notifications, and it never remembers that the welcome was done (every launch is a first launch). The sample mail engine alone is
/// NOT a test copy (lead, 20 Nov): the owner's look build runs it with neither signal, keeps the "seen" flag like the real app, and a
/// reinstall over its data does not put him back at step 1. Every rig launch carries both signals (scripts/iphone-rig.sh exports them).
/// NOT the same rule as PhoneSignInSheet.testCopy (Sources/Features/SignIn/PhoneSignInSheet.swift), on purpose: this one says "does this copy start
/// fresh for a check", that one "may this copy reach a real sign-in" and keeps counting the sample engine (no real account on a simulator). Never merge them.
enum WelcomeTestCopy {
    @MainActor static var on: Bool {
        #if os(macOS) || DEBUG   // root round 15e: no test name and no test engine in a Release iPhone build
        let env = ProcessInfo.processInfo.environment
        return env["WHOOSH_SOCKET_DIR"] != nil || env["WHOOSH_RIG_HIDDEN"] == "1"
        #else
        return false   // a Release iPhone build never opens the test engine (CoreHost.swift) and reads no test name
        #endif
    }
}
