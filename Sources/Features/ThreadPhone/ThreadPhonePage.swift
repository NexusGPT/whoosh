import SwiftUI

/// One page's own geometry (global points), kept by reference: a report changes no state, so nothing is redrawn for it. Every open pushes a
/// page onto the one stack and each page writes ITS boxes here; the shared records the socket reads (ThreadDrawn, ThreadCardFrames) take a
/// page's box only while that page is on the screen. The device run of 23 Nov (bcdec6d3b): the found word's move read ThreadDrawn.viewport,
/// written last by a lifted page (-393 to 437), and judged the word in view at 81.9 while the page shown stood elsewhere.
@MainActor
final class ThreadPageBox {
    var view: CGRect = .null { didSet { if let w = waitShown, shown { waitShown = nil; DispatchQueue.main.async { w() } } } }
    /// Unit M2.2: the found word's move refused while this page was not shown, kept until the page's own box first reads shown, then run once on
    /// the main queue's next turn (the mover reads its box as it stands then). One nil test per box report while nothing waits; no timer.
    var waitShown: (@MainActor () -> Void)?
    /// Unit S2.1: the open this page's stages advance for; a newer open (another mail on the page) drops an older advance.
    var openGen = 0
    /// Unit S6.3: when the open the stages time began, and the ms since then.
    var openBegun: CFAbsoluteTime = 0
    func sinceOpen() -> Double { ((CFAbsoluteTimeGetCurrent() - openBegun) * 1000).rounded() }
    var scrollY: CGFloat = 0
    var content: CGRect = .null
    var rows: [Int: CGRect] = [:]
    /// The page's own number (r5, served `cards_page`): which page's cards wrote the shared record last. Read by the socket only.
    let serial: Int
    private static var made = 0
    init() { Self.made += 1; serial = Self.made }

    /// r5 round 2 (probe s61 on 23c4ecfa3: page 249, the page on screen, dropped its draft card's reports from the reply's cover on, and its
    /// own box never read as shown again; the card came only with page 266 two to four seconds later): the stack's word that this page is
    /// its top (the root's `phoneOnTop`, written by the screen), and its cards' last box whatever the box test said (ThreadCardsSlot).
    var onTop = true
    var cards: CGRect = .null

    /// On the screen: its scroll view starts at or under the screen's top and at or right of its leading edge (a lifted page stands above
    /// the screen, a page a push covers slides left of it). Before its first box a page counts as shown: there is nothing else to go by.
    var shown: Bool { view.isNull || (view.minY >= 0 && view.minX >= -0.5) }
    /// r5 round 4 (899a43173, threadphone-controls/scroll-place-served-and-steady: scroll_y 206.3 then 124.7): the stack's word is taken for
    /// the CARDS only (their record and their one scroll). Taken for every shared record (926778a11), a second copy of the top page wrote
    /// ThreadDrawn too. The box test above stays the test of every other record.
    var takesCards: Bool { shown || (onTop && !ThreadCardFocus.coverMoves) }

    /// Writes a shared record only while this page is on the screen.
    func onScreen(_ write: () -> Void) { if shown { write() } }
}

@MainActor
extension Optional where Wrapped == ThreadPageBox {
    /// Outside a page (a view drawn alone) a view counts as shown.
    var shown: Bool { self?.shown ?? true }
    /// Outside a page (a view drawn alone) the record is written as before.
    func onScreen(_ write: () -> Void) { if let p = self { p.onScreen(write) } else { write() } }
}

private struct ThreadPageBoxKey: EnvironmentKey {
    nonisolated(unsafe) static let defaultValue: ThreadPageBox? = nil
}

extension EnvironmentValues {
    /// The page a view stands in (ThreadPhoneScreen sets it once; the reference never changes, so nothing redraws for it).
    var threadPageBox: ThreadPageBox? {
        get { self[ThreadPageBoxKey.self] }
        set { self[ThreadPageBoxKey.self] = newValue }
    }
}
