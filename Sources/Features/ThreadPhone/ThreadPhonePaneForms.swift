import SwiftUI

/// Where the open mail stands decides the form of its head (moved out of ThreadPhoneScreen.swift, unchanged): the phone's whole head, the
/// Duo's head under the column (C2, O1), the upright split's top half (O4), and the whole thread beside a reply (O2, M3).
extension ThreadPhoneScreen {
    /// The closed Duo (drawing C2): the frame draws the screen's keys in the side column, and Back, the arrows and "n of N" are keys there, so the
    /// top line is not drawn and the title starts at the top. Read from the frame's own context, as the inbox's top does (InboxPhoneTop.swift:18),
    /// never from a size.
    /// The same in the upright split (drawing O4, `O.up`): the frame draws the mail half's own top (`.htop`, up and down, "1 of 23", Done,
    /// Snooze, Label, More) from this screen's keys, so this screen draws none. Read from the frame's arrangement word, never a size.
    var frameDrawsTop: Bool {
        (frame.columnEdge != nil && frame.columnPlace == .own) || frame.arrangement == PhoneArrangementRule.uprightSplit
    }

    /// The title's top inset for where this screen stands (ThreadSubject.top): the Duo board's `.mailm` and `.dtp` rules, else the phone's.
    var subjectTop: CGFloat {
        if frame.arrangement == PhoneArrangementRule.uprightSplit { return ThreadMetrics.subjectTopUpright }
        return frameDrawsTop ? ThreadMetrics.subjectTopInColumn : WhooshSpacing.s6
    }

    /// The title's type: 22 on the Duo's mail (`.mailm .subj h4`), 23 on the phone; the socket serves the size drawn.
    var subjectStyle: TextStyleToken { frameDrawsTop ? ThreadMetrics.subjectDuo : ThreadMetrics.subject }

    /// O2 and M3, "the mail stays whole on the left while you write on the right": the reply is written beside the mail. The pane draws the
    /// WHOLE thread (the title, its chip and Why here?, the Summary card, every earlier message as its row) and marks the answered message;
    /// the compact head of 38003073d is gone (the owner, 21 Nov 02:27).
    var besideReply: Bool { frame.arrangement == PhoneArrangementRule.twoPanes && DuoPanesActs.leftHoldsTheMail(m) }
    // R2.3: the message the open reply answers is read by a leaf (ThreadAnswerReader, ThreadPhoneLeaves.swift), not by the page.
}
