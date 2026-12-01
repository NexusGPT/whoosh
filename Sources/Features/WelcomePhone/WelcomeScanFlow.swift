import Foundation

/// The phone's second way in at step 6: the Mac's code (screen 6a). The engine has no transfer from a Mac yet (SPEC A185), so a real
/// scan is refused in words; a test copy redeems against the stand-in Mac side (WelcomeMacSide) and the accounts arrive.
extension WelcomePhoneFlow {
    /// The tap on "Scan the code from your Mac": the screen explains the camera first, then the system asks (a test copy never reaches it).
    func start() {
        guard WelcomeTransfer.offered else { return }   // "Coming soon": the row does nothing, no 6a, no camera (WelcomeTransfer)
        guard step == .account || step == .refused else { return }
        refusal = nil
        cameraAsks += 1
        cameraAskedOn = step.rawValue
        go(.scanning)
        if WelcomeTestCopy.on { cameraAnswer = "skipped-in-test"; return }
        Task { [weak self] in
            let granted = await WelcomeCamera.request()
            guard let self, self.step == .scanning else { return }
            self.cameraAnswer = granted ? "granted" : "denied"
            if !granted || !WelcomeScanner.canScan { self.refuse(.noCamera) }
        }
    }

    /// `type` on the scanning step: a test word, or a payload as if scanned. False when this step takes no code.
    func typed(_ text: String, _ m: AppModel) -> Bool {
        if step == .search { tryType(text); return true }   // step 2's try-it field takes the typed word (the Mac's FirstStartModel.tryType)
        guard step == .scanning else { return false }
        if WelcomeTestCopy.on {
            let word = mac.testWord(text.trimmingCharacters(in: .whitespacesAndNewlines))
            if word.known { if let p = word.payload { scanned(p, m) }; return true }
        }
        scanned(text, m)
        return true
    }

    /// A payload as the camera (or the socket) read it. The engine has no transfer from a Mac yet (SPEC A185): a real scan is refused in words.
    func scanned(_ payload: String, _ m: AppModel) {
        guard step == .scanning else { return }
        scans += 1
        guard WelcomeTestCopy.on else { return refuse(.unreachable) }
        switch mac.redeem(payload) {
        case .paired: arrive(m)
        case .refused(let why): refuse(why)
        }
    }

    func refuse(_ why: WelcomeRefusal) { refusal = why; go(.refused) }

    /// The accounts land one by one with a count. Nothing waits on the animation: Continue completes it.
    func arrive(_ m: AppModel) {
        let all = Self.accounts(m)
        arrived = []; total = all.count
        go(.arriving)
        arrival?.cancel()
        if WelcomeTestCopy.on || all.isEmpty { arrived = all; return }
        arrival = Task { [weak self] in
            for a in all {
                try? await Task.sleep(for: .milliseconds(WelcomeMetrics.arrivalStepMs))
                guard !Task.isCancelled, let self, self.step == .arriving else { return }
                self.arrived.append(a)
            }
        }
    }

    static func accounts(_ m: AppModel) -> [PhoneAccount] {
        m.core.accounts().map { a in
            PhoneAccount(id: a.id, name: AccountNames.display(a), address: a.address, colour: a.colour, group: a.group, iconId: a.iconId,
                         needsAttention: a.health != nil)
        }
    }

    func skipArrival(_ m: AppModel) {
        guard step == .arriving, !complete else { return }
        arrival?.cancel()
        arrived = Self.accounts(m)
    }
}
