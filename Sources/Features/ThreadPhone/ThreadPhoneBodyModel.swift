import Foundation
import CoreGraphics
#if os(iOS)
import WebKit
#endif

/// A146 on the phone: what the paper's web view measured (the mail's natural width, the width it is shown in, the fit, the pinch on top,
/// and whether the zoomed page scrolls sideways). Written by the web view's coordinator, read by the socket only.
@MainActor
final class ThreadPaperFit {
    var natural: CGFloat = 0
    var pane: CGFloat = 0
    var fit: CGFloat = 1
    var zoom: CGFloat = 1
    var contentWidth: CGFloat = 0
    var contentHeight: CGFloat = 0
    var boundsWidth: CGFloat = 0
    var boundsHeight: CGFloat = 0
    /// The scale the page shows itself at now, as the page reports its own transform after the app's script set it, read by the socket.
    var shown: CGFloat = 1
    /// The page's laid-out height at the fit: the height the open mail gives the paper.
    var height: CGFloat = 0
    var loaded = false
    #if os(iOS)
    /// The paper's live web view: the socket reads its zoom, content size and box from it (never a view input). Every page of the root's one
    /// stack makes its own paper and all of them register here; one weak reference was left nil when the page that set it last went away
    /// (local42: "web_view False" right after the wide mail had shrunk to fit, so the pinch had no page to zoom). The views are kept weakly,
    /// and the live one is the newest still in a window (else the newest alive).
    private var views: [WeakWebView] = []
    var view: WKWebView? {
        get {
            views.removeAll { $0.view == nil }
            return views.last { $0.view?.window != nil }?.view ?? views.last?.view
        }
        set {
            guard let w = newValue else { return }
            views.removeAll { $0.view == nil || $0.view === w }
            views.append(WeakWebView(view: w))
        }
    }
    /// A web view is drawn for the paper now (int19: all widths 0 could be no view or a view not yet measured).
    var hasView: Bool { view != nil }

    /// Reads the live web view's zoom and sizes into the fields the probe serves.
    func readLive() {
        guard let s = view?.scrollView else { return }
        contentWidth = s.contentSize.width; contentHeight = s.contentSize.height
        boundsWidth = s.bounds.width; boundsHeight = s.bounds.height
    }

    /// Shows the page at `scale` by its own transform (WideMailFit.script) and keeps the scale the page reports back as `shown`.
    func show(_ scale: CGFloat, sideways: Bool) {
        guard let w = view else { return }
        w.evaluateJavaScript(WideMailFit.script(scale: scale, sideways: sideways) + "parseFloat(document.body.dataset.ws||'1')") { [weak self] value, _ in
            let read = (value as? NSNumber)?.doubleValue
            MainActor.assumeIsolated { if let self, let read { self.shown = CGFloat(read) } }
        }
    }

    /// A pinch or a double tap on the paper: the mail at its own size (from the fit), then back to the fit. False before the page measured.
    func zoomToOwnSize() -> Bool {
        guard view != nil, loaded else { return false }
        zoom = WideMailFit.smartZoom(from: zoom, fit: fit)
        show(WideMailFit.shown(fit: fit, zoom: zoom), sideways: zoom > 1)
        return true
    }
    #else
    var hasView: Bool { false }
    func readLive() {}
    func zoomToOwnSize() -> Bool { false }
    #endif

    func clear() {
        natural = 0; pane = 0; fit = 1; zoom = 1; contentWidth = 0; contentHeight = 0; boundsWidth = 0; boundsHeight = 0; shown = 1; height = 0; loaded = false
    }

    /// Nothing cut at the right: the page at the shown scale is no wider than the pane (half a point of tolerance, as WideMailFit).
    var cutAtRight: Bool { natural > 0 && pane > 0 && natural * fit > pane + WideMailFit.tolerance }
    /// After a pinch the page is larger than its box both ways, so it scrolls both ways.
    var scrollsBothWays: Bool { contentWidth > boundsWidth + WideMailFit.tolerance && contentHeight > boundsHeight + WideMailFit.tolerance }
}

/// How the open message's body is drawn now (SPEC A129, owner picks B3 and F2). Pure reads of the content and the screen's state.
@MainActor
enum ThreadBodyWay {
    /// The content the body place shows: the drive seam's sample, else the stored body of the open message.
    static func content(_ thread: ReaderThread, _ m: AppModel) -> MessageBodyContent? {
        ThreadPhoneState.shared.sample?.content ?? thread.shownBody(m)
    }

    /// The colours the mail starts in: a designed mail its sender's paper, a written one the app's; More's "Full mail" or "Its words" flips it.
    static func colours(_ c: MessageBodyContent) -> BodyColours {
        let start = BodyColours.start(for: c.layout)
        return ThreadPhoneState.shared.flipped && canFlip(c) ? start.flipped : start
    }

    /// A mail with HTML has both ways; plain text has one.
    static func canFlip(_ c: MessageBodyContent) -> Bool { c.isHTML }

    /// The sender's own text and what folds behind the three dots, as plain paragraphs for the app's way (nil folded: nothing folds).
    /// Unit O2.3: kept with the content they come from, made once per message and content (`kept`), never again at a body's evaluation.
    static func written(_ c: MessageBodyContent) -> (main: [String], folded: [String]) {
        kept(c).written
    }

    /// F2's three-dot pill: the kept split's word (unit O2.3), never `foldSplit` again in a body.
    static func hasQuote(_ c: MessageBodyContent) -> Bool { kept(c).split != nil }

    /// Unit O2.3: the parts of one content, made once: the fold's split (`foldSplit`, which joins the segments, and for an old body runs the
    /// HTML-to-text passes on its main part) and the written paragraphs (the HTML-to-text passes of the main and the folded part). A message
    /// whose content changed (a body that landed later, ReaderBodies.forget) is made again: the content is compared whole.
    struct Parts {
        let content: MessageBodyContent
        let split: (main: String, folded: String)?
        let written: (main: [String], folded: [String])
    }
    private static var keptParts: [String: Parts] = [:]
    /// Kept for a few messages at most (the open mail's and the ones just left): the oldest go when more are kept.
    private static let keptMax = 8
    private static var keptOrder: [String] = []

    static func kept(_ c: MessageBodyContent) -> Parts {
        if let k = keptParts[c.id], k.content == c { return k }
        let split = c.foldSplit
        let written: (main: [String], folded: [String])
        if let split {
            written = (paragraphs(c.isHTML ? BodyText.plain(fromHTML: split.main) : split.main),
                       paragraphs(c.isHTML ? BodyText.plain(fromHTML: split.folded) : split.folded))
        } else {
            let whole = c.isHTML ? BodyText.plain(fromHTML: c.document(for: .app) ?? "") : c.plainText
            written = (paragraphs(whole.isEmpty ? c.plainText : whole), [])
        }
        let parts = Parts(content: c, split: split, written: written)
        keptOrder.removeAll { $0 == c.id }
        keptOrder.append(c.id)
        keptParts[c.id] = parts
        while keptOrder.count > keptMax { keptParts[keptOrder.removeFirst()] = nil }
        return parts
    }

    /// Blank-line paragraphs; a text with no blank line splits on its lines. Empty lines go; at most `ThreadMetrics.paragraphsMax` paragraphs.
    static func paragraphs(_ text: String) -> [String] {
        let blocks = text.components(separatedBy: "\n\n")
        let parts = blocks.count > 1 ? blocks : text.components(separatedBy: "\n")
        return Array(parts.map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }.filter { !$0.isEmpty }.prefix(ThreadMetrics.paragraphsMax))
    }
}

#if os(iOS)
/// One weak reference to a paper's web view (ThreadPaperFit.view).
struct WeakWebView {
    weak var view: WKWebView?
}
#endif
