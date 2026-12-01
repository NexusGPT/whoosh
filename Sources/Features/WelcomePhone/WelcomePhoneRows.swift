import Foundation

/// What the quick start answers to the socket's `rows`: the step and its drawing id, the controls drawn (by their words), the words on
/// screen, the swipe signs, screen 6's card (never the password: its length), the camera ask, the lift's timeline. A check reads the EFFECT
/// of a tap here, never the verb's answer.
@MainActor
enum WelcomePhoneRows {
    static var flow: WelcomePhoneFlow { .shared }

    static func sources() -> [String: (AppModel) throws -> [ControlRow]] {
        [
            "iphone-welcome.step": { _ in
                let s = flow.step
                return [["ax": "iphone-welcome.step", "step": s.rawValue, "scans": flow.scans, "screen": s.screen(refusal: flow.runner.model.hasProblem),
                         "n": s.number, "of": FirstStartModel.stepCount, "step_of": WelcomePhoneWords.stepOf(s.number),
                         "counter": s == .account ? WelcomeAccountFoot.counter : WelcomePhoneWords.stepOf(s.number)]]
            },
            "iphone-welcome.controls": { _ in
                guard flow.step != .done else { return [] }
                return flow.controls.map { c -> ControlRow in ["ax": c.ax, "label": Words.text(c.label), "enabled": true] }
            },
            "iphone-welcome.fields": { _ in
                WelcomeControls.fields(flow.step).enumerated().map { ["ax": "iphone-welcome.fields.\($0.offset)", "kind": $0.element] }
            },
            "iphone-welcome.words": { _ in words(flow.step).enumerated().map { w -> ControlRow in ["ax": "iphone-welcome.words.\(w.offset)", "text": w.element] } },
            "iphone-welcome.swipes": { _ in
                guard flow.step == .swipes else { return [] }
                return WelcomeSwipeSigns.all.map { s -> ControlRow in ["ax": "iphone-welcome.swipes", "word": s.word, "how": s.how, "line": "\(s.word) · \(s.how)"] }
            },
            "iphone-welcome.add": { _ in
                guard flow.step == .account else { return [] }
                return [flow.runner.row(ax: "iphone-welcome.add")]
            },
            "iphone-add-account.add": { m in
                guard m.surface == WelcomeAddScreenDoor.surface else { return [] }
                return [flow.runner.row(ax: "iphone-add-account.add")]
            },
            // what a failing door needs to name its step: registered, pushed (the stack's routes), drawn (appears), dropped (leaves), and returns
            "iphone-add-account.state": { m in [["ax": "iphone-add-account.state", "returns": WelcomeAddScreenDoor.returns, "appears": WelcomeAddScreenDoor.appears,
                                                 "leaves": WelcomeAddScreenDoor.leaves, "registered": PhoneRegistry.screen(surface: WelcomeAddScreenDoor.surface) != nil,
                                                 "routes": PhoneRouter.shared.nav.path.map(\.surfaceName), "surface": m.surface,
                                                 "engine_accounts": m.core.accounts().count]] },
            "iphone-welcome.refusal": { _ in
                guard flow.step == .refused, let why = flow.refusal else { return [] }
                return [["ax": "iphone-welcome.refusal", "reason": why.rawValue, "text": why.words, "scan_again": true]]
            },
            "iphone-welcome.count": { _ in [["ax": "iphone-welcome.count", "arrived": flow.arrived.count, "total": flow.total, "complete": flow.complete]] },
            "iphone-welcome.accounts": { _ in
                flow.arrived.enumerated().map { i, a in
                    ["ax": "iphone-welcome.accounts.\(i)", "id": a.id, "name": a.name, "address": a.address, "group": a.group ?? "",
                     "mark_label": a.markLabel, "mark_colour": a.colour, "mark_icon": a.markIcon, "mark_attention": a.needsAttention]
                }
            },
            "iphone-welcome.notify": { _ in [["ax": "iphone-welcome.notify", "asked": flow.asked, "answer": flow.notifyAnswer]] },
            "iphone-welcome.camera": { _ in
                [["ax": "iphone-welcome.camera", "asks": flow.cameraAsks, "asked_on": flow.cameraAskedOn, "answer": flow.cameraAnswer,
                  "explained": flow.step == .scanning ? [WelcomePhoneWords.scanRow, WelcomePhoneWords.scanLine, WelcomePhoneWords.scanHold] : []]]
            },
            "iphone-welcome.scene": { _ in [WelcomeSceneLog.row] },
            "iphone-welcome.samples": { _ in WelcomeSampleFacts.rows(flow.step) },
            "iphone-welcome.lift": { _ in [WelcomeLiftTimeline.row(played: flow.liftId, mounted: flow.liftStart != nil)] },
            "iphone-welcome.sorting": { _ in [WelcomeSorting.row] },
            "iphone-welcome.ai": { m in
                guard flow.step == .ai else { return [] }
                return WelcomeAINeeds.values(m).map { v -> ControlRow in
                    ["ax": "iphone-welcome.ai." + v.need, "need": v.need, "word": v.word, "key": v.key ?? "", "missing": v.missing,
                     "meaning_state": MeaningLineModel.shared.state.key]
                }
            },
            "iphone-welcome.replies": { _ in
                guard flow.step == .replies else { return [] }
                let r = RepliesStepModel.shared
                return [["ax": "iphone-welcome.replies", "draft": r.draft.rawValue, "search": r.search.rawValue, "voice": r.voice.rawValue,
                         "open": flow.openChoice, "values": WelcomeReplies.Choice.allCases.map { WelcomeReplies.value($0) }]]
            },
            "iphone-welcome.replies-applied": { _ in [["ax": "iphone-welcome.replies-applied", "applied": WelcomeReads.shared.repliesSent,
                                                       "refusal": WelcomeReads.shared.repliesRefusal]] },
            "iphone-welcome.try": { _ in
                guard flow.step == .search else { return [] }
                let hit = FirstStartSample.match(flow.tryText)
                return [["ax": "iphone-welcome.try", "text": flow.tryText, "focused": flow.tryFocused, "found_id": hit?.id ?? "",
                         "found_sender": hit?.sender ?? "", "line": WelcomeTry.line(flow.tryText),
                         // ruling S1: the sample lines drawn under the field, top to bottom (none under the no-match sentence)
                         "lines": { let l = WelcomeTry.lines(flow.tryText); return (l.hit.map { [$0.id] } ?? []) + l.rest }()]]
            },
            "iphone-welcome.scan-row": { _ in
                guard flow.step == .account else { return [] }
                return [["ax": "iphone-welcome.scan-row", "offered": WelcomeTransfer.offered, "built": WelcomeTransfer.macToPhoneTransferExists,
                         "mark": WelcomeTransfer.offered ? "" : SettingsAIPhoneWords.comingSoon, "line": WelcomePhoneWords.scanRowLine]]
            },
            "iphone-welcome.replay": { _ in
                [["ax": "iphone-welcome.replay", "replaying": flow.replaying, "returns_to": flow.replayReturn,
                  "seen": UserDefaults.standard.bool(forKey: WelcomePhoneFlow.doneKey), "last_end_writes_flag": flow.lastEndWritesFlag.map { $0 ? "yes" : "no" } ?? ""]]
            },
        ]
    }

    /// The words the step draws, in reading order: kicker, title, line, then what the step adds (the lead reads them on the picture).
    static func words(_ s: WelcomeStep) -> [String] {
        switch s {
        case .first: [WelcomePhoneWords.welcomeKicker, FirstStartWords.appName, WelcomePhoneWords.welcomeBody]
        case .search: [FirstStartWords.searchKicker, FirstStartWords.searchTitle, FirstStartWords.searchBody, FirstStartWords.tryIt, WelcomePhoneWords.searchFoot,
                       WelcomeTry.line(flow.tryText)].filter { !$0.isEmpty }
        case .swipes: [WelcomePhoneWords.swipesKicker, WelcomePhoneWords.swipesTitle, WelcomePhoneWords.swipesBody]
        case .labels: [FirstStartWords.labelsKicker, FirstStartWords.labelsTitle, WelcomePhoneWords.labelsBody, WelcomePhoneWords.modelLegend,
                       WelcomePhoneWords.nodePlace, WelcomePhoneWords.secondDecider]
        case .privacy: [FirstStartWords.privacyKicker, WelcomePhoneWords.privacyTitle, WelcomePhoneWords.privacyBody, FirstStartWords.nothingSent]
        case .account: [AddAccountWords.welcomeTitle, AddAccountWords.welcomeLead, AddAccountWords.email, AddAccountWords.password,
                        WelcomePhoneWords.keychain, WelcomePhoneWords.scanRow, WelcomePhoneWords.scanRowLine]
        case .scanning: [WelcomePhoneWords.scanRow, WelcomePhoneWords.scanLine, WelcomePhoneWords.scanHold]
        case .refused: [WelcomePhoneWords.codeFailed, flow.refusal?.words ?? ""]
        case .arriving: [WelcomePhoneWords.yourAccounts]
        // r7 R3.1, R3.2: the Sorting line and the search line AS THE ROWS DRAW THEM (WelcomeAIRows: sortingWayLine, meaningLine)
        case .ai: [AISetupWords.stepKicker, AISetupWords.stepTitle, AISetupWords.stepBody, WelcomePhoneWords.sortingWayLine, WelcomePhoneWords.meaningLine]
            .filter { !$0.isEmpty }
        case .replies: [RepliesStepWords.kicker, RepliesStepWords.title, RepliesStepWords.body]
        case .notify: [WelcomePhoneWords.notifyKicker, WelcomePhoneWords.notifyTitle, WelcomePhoneWords.notifyBody, WelcomePhoneWords.updates, WelcomePhoneWords.listOnly]
        case .done: []
        }
    }
}
