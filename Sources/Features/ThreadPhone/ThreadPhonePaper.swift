import SwiftUI
#if os(iOS)
import WebKit
#endif

/// A designed mail on its sender's paper (B3), on the phone. The page is the Mac's own document (MessageBodyDocument, the sender's colours),
/// given a phone viewport so iOS lays it out at the screen's width instead of a 980 px desktop page shrunk to a third (the measured
/// 5 pt body). A mail wider than the screen is shown whole at the fit (SPEC A146: zoom = screen / mail, nothing cut at the right); a pinch
/// zooms it up to WIDE_MAIL_ZOOM_MAX and it then scrolls both ways inside its box. The box is as tall as the page at the fit, so the
/// mail's own scroll stays still at rest and the open mail scrolls as one.
struct ThreadPaper: View {
    @Environment(\.threadPageBox) private var page
    let content: MessageBodyContent
    let foldOpen: Bool
    let fit: ThreadPaperFit
    /// Load once (frame 25): the page is made again with its pictures asked for, as the Mac's `picturesAsked`.
    var loadPictures = false
    /// D7: the script that marks the found words in this page (ThreadFound.pageScript), run once the page has loaded; nil takes the marks off.
    var found: String? = nil
    /// The passage's key for the one move (ThreadFound.bringIntoView); "" when nothing is to be brought.
    var moveKey = ""
    var moveWords: [String] = []
    @State private var height: CGFloat = ThreadMetrics.paperStart
    @State private var box: CGRect = .null

    var body: some View {
        let _ = PhoneBodies.ran(.paper)   // unit R2.2: this body's runs in the turn
        #if os(iOS)
        ThreadPaperWeb(html: Self.document(content, foldOpen: foldOpen, loadPictures: loadPictures), fit: fit, found: found,
                       place: { share in
                           guard !moveKey.isEmpty else { ThreadFound.lastMove = "no passage key"; return }   // F1.1: the page way's stop says its word
                           let key = moveKey
                           ThreadFoundWait.arm(key) { [page] in   // F1.2: the paper's one attempt, run now and by the page's shown report
                               guard !box.isNull else { ThreadFound.lastMove = "no paper box"; return }   // M2.1
                               if !page.shown, let pg = page {   // M2.2: the page not shown yet keeps the attempt, the paper's box read as it stands then
                                   pg.waitShown = { ThreadFoundWait.run(key) }
                                   ThreadFound.lastMove = "waiting for the page to show"; return
                               }
                               ThreadFound.bringIntoView(top: box.minY + box.height * share, key: key, words: moveWords, page: page)
                           }
                           ThreadFoundWait.run(key) }) { h in if abs(h - height) > 0.5 { height = h } }
            .frame(height: height)
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { box = $0 }
            .background(Color.white)
            .accessibilityIdentifier("iphone-thread.body.paper")
        #else
        // The Mac test copy draws no phone web view: the page's words, on the paper.
        Text(content.plainText).whooshText(ThreadMetrics.reading).foregroundStyle(Color.black)
            .padding(ThreadMetrics.side).frame(maxWidth: .infinity, alignment: .leading).background(Color.white)
            .accessibilityIdentifier("iphone-thread.body.paper")
        #endif
    }

    /// The sender's page with a phone viewport: the device's width, the fit allowed down to a tenth, a pinch up to WIDE_MAIL_ZOOM_MAX.
    static func document(_ c: MessageBodyContent, foldOpen: Bool, loadPictures: Bool = false) -> String {
        let page = MessageBodyDocument.html(for: c, quotedOpen: foldOpen, scheme: .light, colours: .original, loadPictures: loadPictures)
        let max = String(format: "%.1f", Double(WideMailFit.zoomMax))
        let viewport = "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, minimum-scale=0.1, maximum-scale=\(max), user-scalable=yes, shrink-to-fit=no\">"
        return page.replacingOccurrences(of: "<head>", with: "<head>" + viewport + ThreadFound.pageStyle)
    }
}

#if os(iOS)
/// The web view: script-less (the app's own measure runs through evaluateJavaScript), opaque white, its zoom the page's fit.
struct ThreadPaperWeb: UIViewRepresentable {
    let html: String
    let fit: ThreadPaperFit
    let found: String?
    /// The first mark's place as a share of the page's height, once the script has marked it (the page's own answer).
    let place: @MainActor (CGFloat) -> Void
    let onHeight: @MainActor (CGFloat) -> Void

    func makeCoordinator() -> ThreadPaperCoordinator { ThreadPaperCoordinator() }

    func makeUIView(context: Context) -> WKWebView {
        PhoneActLog.made()   // unit P1.2: made= (this struct stands inside the file's #if os(iOS), :51)
        let w = ThreadPaperWebView(frame: .zero, configuration: MessageBodyPolicy.makeConfiguration())
        w.isOpaque = true
        w.backgroundColor = .white
        w.scrollView.bounces = false
        w.scrollView.showsHorizontalScrollIndicator = false
        w.scrollView.contentInsetAdjustmentBehavior = .never
        w.navigationDelegate = context.coordinator
        w.onWidth = { [weak coordinator = context.coordinator] v in coordinator?.measure(v) }
        fit.view = w
        return w
    }

    func updateUIView(_ w: WKWebView, context: Context) {
        let c = context.coordinator
        c.fit = fit
        c.onHeight = onHeight
        c.place = place
        if c.found != found { c.found = found; if c.finished { c.markFound(w) } }
        guard c.loaded != html else { return }
        c.loaded = html
        c.finished = false
        fit.clear()
        fit.view = w
        w.loadHTMLString(html, baseURL: nil)
    }
}

/// The paper's web view: it says when its box gets a new width, so the fit is measured on the width the mail is shown in (int8: the view is
/// made at zero width and loaded before SwiftUI lays it out; a measure on that box can set the fit from the wrong width, and nothing measured again).
final class ThreadPaperWebView: WKWebView {
    var onWidth: (@MainActor (WKWebView) -> Void)?
    private var measuredWidth: CGFloat = 0

    override func layoutSubviews() {
        super.layoutSubviews()
        guard bounds.width > 0, abs(bounds.width - measuredWidth) > WideMailFit.tolerance else { return }
        measuredWidth = bounds.width
        onWidth?(self)
    }
}

/// Measures the page once it is loaded AND its box has a width, again at each new width, and sets the fit: the zoom that shows the mail's
/// whole width, the box's height at that zoom.
@MainActor
final class ThreadPaperCoordinator: NSObject, WKNavigationDelegate {
    var fit: ThreadPaperFit?
    var onHeight: (@MainActor (CGFloat) -> Void)?
    var loaded: String?
    /// The page in the view finished loading (a new page sets it back to false before its load).
    var finished = false

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        finished = true
        measure(webView)
        markFound(webView)
    }

    /// D7: the found words' page script (nil: none); `markFound` runs it, or the Mac's PassageMark.script(nil) to take old marks off.
    var found: String?
    var place: (@MainActor (CGFloat) -> Void)?
    func markFound(_ webView: WKWebView) {
        guard found != nil || ThreadFound.drawn > 0 else { return }
        webView.evaluateJavaScript(found ?? PassageMark.script(nil)) { [weak self] value, _ in
            let v = (value as? [NSNumber]) ?? []
            let made = v.first?.intValue ?? 0, share = v.count > 1 ? CGFloat(v[1].doubleValue) : 0
            MainActor.assumeIsolated {
                ThreadFound.drawn = made
                if made > 0 { self?.place?(share) } else if self?.found != nil { ThreadFound.lastMove = "no mark in the page" }   // F1.1: a script that marked nothing says so
            }
        }
    }

    /// No measure before the page is loaded or while the box has no width: the box's width is the pane.
    func measure(_ webView: WKWebView) {
        guard finished, webView.bounds.width > 0 else { return }
        webView.evaluateJavaScript(WideMailFit.measureScript) { [weak self, weak webView] value, _ in
            MainActor.assumeIsolated {
                guard let self, let webView, let v = (value as? [NSNumber])?.map({ CGFloat($0.doubleValue) }), v.count >= 5 else { return }
                self.apply(layout: v[0], natural: v[3], pane: v[4], in: webView)
            }
        }
    }

    /// The fit (A146) on the web view's own zoom: the floor is the fit, the pinch's ceiling WIDE_MAIL_ZOOM_MAX.
    func apply(layout: CGFloat, natural measured: CGFloat, pane: CGFloat, in w: WKWebView) {
        // The box's own width in points is the pane: the page's clientWidth can be a layout viewport WebKit widened for a wide mail.
        let pane = w.bounds.width > 0 ? w.bounds.width : pane
        // The content's width as WebKit lays it out (its scroll view's content at zoom 1), when the page's own measure reads it narrower.
        let s0 = w.scrollView
        let natural = max(measured, s0.zoomScale > 0 ? s0.contentSize.width / s0.zoomScale : 0)
        let scale = WideMailFit.scale(content: natural, pane: pane)
        // int12: the scroll view's zoom was set to the fit and read back 1 (`shown` 1, fit 0.549): WebKit keeps the scale its viewport asks
        // (`initial-scale=1`). The fit is the page's own transform instead, the Mac's route (WideMailFit.script), read back from the page.
        w.scrollView.contentOffset = .zero
        let height = WideMailFit.height(layout: layout, scale: scale)
        if let f = fit {
            f.natural = natural; f.pane = pane; f.fit = scale; f.zoom = 1; f.height = height; f.loaded = true
            f.show(scale, sideways: false)
        }
        onHeight?(height)
    }
}
#endif
