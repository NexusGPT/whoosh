import Foundation

/// The probe rows of the pages added for the accepted drawing: Swipes, General, About (and the measures row once kept with Notifications).
extension SettingsPhoneProbe {
    /// unit N1b: the in-app Notifications page went; this row keeps the measures the account and devices pages' cases read (SettingsPhoneBoxes).
    static func notices(_ m: AppModel) -> [ControlRow] {
        let b = SettingsPhoneBoxes.shared
        return [["ax": "iphone-settings.notices", "head_left": Double(b.headLeft), "head_right": Double(b.headRight), "content_right": Double(b.contentRight),
                 "content_left": Double(b.contentLeft), "long_fits": b.headRight <= b.contentRight + 0.5, "two_line_centres": Double(b.secondMid - b.nameMid),
                 "head_top": Double(b.headTop), "head_h": Double(b.headHeight)]]
    }

    /// The four slots with the act each runs, then the sample row (present, the last act it ran in words).
    static func swipes(_ m: AppModel) -> [ControlRow] {
        let inbox = InboxPhoneState.shared
        var out: [ControlRow] = SwipeSlot.allCases.enumerated().map { i, slot in
            let a = inbox.swipes.action(slot)
            return ["ax": "iphone-settings.swipes." + slot.rawValue, "slot": slot.rawValue, "title": slot.title, "action": a.rawValue, "action_title": a.title,
                    "open": SettingsPhoneState.shared.openChoice == slot.rawValue, "order": i]
        }
        out.append(["ax": SettingsPhoneSwipes.sampleAx, "present": inbox.rows(m).first != nil, "tried": SettingsPhoneState.shared.swipeTried,
                    "note": SettingsPhoneWords.trySwipe])
        return out
    }

    /// General: the emblems switch, the undo choice, Quick start (how often Show again ran, the seen flag as the welcome part keeps it).
    static func general(_ m: AppModel) -> [ControlRow] {
        let g = GeneralStore.shared
        let q = SettingsPhoneQuickStart.shared
        return [["ax": "iphone-settings.general", "emblems": g.showEmblems, "emblems_title": SettingsPhoneWords.showEmblems, "undo": g.undoSeconds,
                 "undo_choices": GeneralStore.undoChoices.map(String.init).joined(separator: ","), "undo_open": SettingsPhoneState.shared.openChoice == "undo",
                 "quick_title": SettingsPhoneWords.quickStart, "quick_word": SettingsPhoneWords.showAgain, "quick_calls": q.calls, "quick_seen": q.seen,
                 "language": g.language, "appearance": g.appearance.rawValue]]
    }

    static func about(_ m: AppModel) -> [ControlRow] {
        [["ax": "iphone-settings.about", "title": SettingsPhoneWords.about, "name": SettingsPhoneAbout.name, "version": SettingsPhoneAbout.version,
          "words": SettingsPhoneAbout.versionWords]]
    }
}
