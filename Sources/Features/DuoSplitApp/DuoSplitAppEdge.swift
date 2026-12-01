import SwiftUI

/// M9, Whoosh beside another app on the opened Duo (docs/design/boards/iphone-duo-s1, d.mjs "M9"; Apple: "each one places controls along its
/// outer edge, so the left app has controls on the left"). Whoosh gets one half of the opened screen: the space it is given is that of the closed
/// screen, so the one stack arrangement shows (PhoneArrangementRule), and its key column stands on the OUTER edge of its half.
///
/// The rule, one place (the frame calls it where it chose the column's edge, `PhoneFrame.context`):
///  1. the edge the system reports for its vertical bar always wins (the system knows where it put the column);
///  2. else the rig's `--vertical-bar-edge` (a test copy only, PhoneFrameInputs);
///  3. else, beside another app, the OUTER edge: the edge of the screen Whoosh's half touches (`--outer-edge leading|trailing`, a test copy only;
///     on a device the system's own report in 1 carries it). It counts only in the stack arrangement: a space wide enough for two panes is not a half.
///  4. else no edge: the keys stay in the foot bar. An edge is never inferred from a size, a device or an orientation.
/// No Duo size is typed here: "a half" is whatever space the app is given.
enum DuoSplitAppEdge {
    static func resolve(system: HorizontalEdge?, barInput: HorizontalEdge?, outer: HorizontalEdge?, arrangement: String) -> HorizontalEdge? {
        if let system { return system }
        if let barInput { return barInput }
        return arrangement == PhoneArrangementRule.stack ? outer : nil
    }

    /// True when the column edge in force came from the outer edge (rule 3): Whoosh is beside another app.
    static func besideApp(system: HorizontalEdge?, barInput: HorizontalEdge?, outer: HorizontalEdge?, arrangement: String) -> Bool {
        system == nil && barInput == nil && arrangement == PhoneArrangementRule.stack && outer != nil
    }
}
