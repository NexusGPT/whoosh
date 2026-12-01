import Foundation

/// UNIT SW1 (the lead's gesture measure, 29 Nov: on Settings' home a sideways swipe across the page, 270 points in 7 s, ENDED ON Settings AI on
/// the three forms; on Mailboxes the same swipe did nothing). ONE RULE FOR A LINE'S PRESS, as a system list cell keeps it: a line is pressed only
/// by a touch that lifts near where it began; a drag presses nothing. The window's one touch watch (SearchResultTouch, SearchPhoneRows.swift:
/// installed at the launch by PhoneTouchRecord.install, slack 10 points, UIKit's allowableMovement) already measures each touch's travel; a line's
/// action asks it first. The press look is the line's own style, unchanged; the scroll and a line's own swipe gain no gesture; a tap runs at its
/// lift with no wait; VoiceOver's activation (no finger) is never "travelled". Mailboxes keeps its own guard of the same slack (MailboxesPress)
/// and the search's results ask the same watch their own way (SearchPhoneResults).
@MainActor
enum PhoneLinePress {
    /// Presses dropped since the launch because their touch travelled (a plain count; nothing reads it per frame).
    static var dropped = 0

    /// A line's action runs only when this answers true.
    static func allowed() -> Bool {
        if SearchResultTouch.travelled() { dropped &+= 1; return false }
        return true
    }
}
