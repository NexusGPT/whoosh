import SwiftUI

/// The open message's body (SPEC A129, owner picks B3 and F2; SPEC A146). A WRITTEN mail reads in the app's colours and type, drawn as
/// native text at the drawing's reading size (`ThreadMetrics.reading`, 16 pt): no web page, so nothing scales it down. A DESIGNED mail keeps
/// its sender's paper (ThreadPaper), scaled to fit the width with nothing cut at the right; a pinch zooms it and it then scrolls both ways.
/// More's "Original colours" / "App colours" (the Mac's words) switches the one to the other. What is not the sender's own text folds behind one three-dot pill.
struct ThreadPhoneBody: View {
    let thread: ReaderThread
    let state: ThreadPhoneState
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.colorScheme) private var scheme
    private let m = AppModel.shared
    /// D7: the found words' ranges by paragraph, and the page's passage, found after the first frame (the open never waits on them).
    @State private var marks: [Int: [Range<String.Index>]] = [:]
    @State private var page: String?
    /// Each written paragraph's box (global points), for the first mark's place: recorded ALWAYS, in a store that redraws nothing (b10b01bfc:
    /// `found_mark_top` -1 with a mark drawn: the box was kept only while marks stood, a mark changes no size, so it was never reported again).
    /// The page's stack is not lazy: a paragraph below the fold is laid out and reports its box too, so the move reaches it.
    @State private var boxes = ThreadParagraphBoxes()
    /// The page this body stands in: the move reads ITS visible box and scroll place, never a record another page wrote last.
    @Environment(\.threadPageBox) private var shownPage

    var body: some View {
        let _ = PhoneBodies.ran(.mailbody)   // unit R2.2: this body's runs in the turn
        let content = ThreadBodyWay.content(thread, m)
        Group {
            if let c = content {
                if ThreadBodyWay.colours(c) == .app { written(c) } else { paper(c) }
            } else {
                missing
            }
        }
        // b74d96fab (10.png, "logo", another mail on the page that stays): the new mail's body was not there yet when the task ran, the task
        // found no content and stopped, and its key did not change when the body came, so the marks never ran. The key holds the body's
        // presence and way, so the marks run again once the body is there.
        .task(id: (ThreadFound.passage(thread).map { ThreadFound.key($0, thread) } ?? thread.messageId)
                  + "\u{1}" + (content.map { $0.id + (ThreadBodyWay.colours($0) == .app ? "a" : "o") } ?? "none")) { await findMarks() }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("iphone-thread.body")
    }

    private func written(_ c: MessageBodyContent) -> some View {
        let parts = ThreadBodyWay.written(c)
        return VStack(alignment: .leading, spacing: ThreadMetrics.blockGap) {
            paragraphs(parts.main, colour: WhooshPalette.label, marks: marks)
            if !parts.folded.isEmpty {
                ThreadDotsPill(open: state.foldOpen) { withAnimation(reduceMotion ? nil : WhooshMotion.unfold) { _ = state.toggleFold(m) } }
                if state.foldOpen { paragraphs(parts.folded, colour: WhooshPalette.secondaryLabel).padding(.leading, WhooshSpacing.s12).transition(.opacity) }
            }
        }
    }

    private func paragraphs(_ list: [String], colour: ThemeColor, marks: [Int: [Range<String.Index>]] = [:]) -> some View {
        VStack(alignment: .leading, spacing: ThreadMetrics.blockGap) {
            ForEach(Array(list.enumerated()), id: \.offset) { i, p in
                Text(marks[i].map { ThreadFound.marked(p, $0, scheme: scheme) } ?? AttributedString(p)).whooshText(ThreadMetrics.reading).foregroundStyle(colour)
                    .fixedSize(horizontal: false, vertical: true).textSelection(.enabled)
                    .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { box in boxes.byIndex[i] = box }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    /// The found words for this mail, after the first frame: the written text's ranges by paragraph, or the page's passage (the Mac's PassageMemo).
    private func findMarks() async {
        await Task.yield()
        shownPage?.waitShown = nil   // M2.2: a new passage or another mail on the page drops a move that waits
        guard let p = ThreadFound.passage(thread), let c = ThreadBodyWay.content(thread, m) else {
            // the passage withdrawn (the same mail with none, or the search ended): the search's own move is undone (ThreadFound.withdrawn)
            boxes.waiting = nil; marks = [:]; page = nil; ThreadFound.drawn = 0; ThreadFound.drawnFor = ""; ThreadFoundWait.disarm(); ThreadFound.withdrawn(); return
        }
        if ThreadBodyWay.colours(c) == .app {
            let main = ThreadBodyWay.written(c).main
            marks = ThreadFound.ranges(p, paragraphs: main); page = nil
            ThreadFound.drawn = marks.values.reduce(0) { $0 + $1.count }
            ThreadFound.drawnFor = ThreadFound.key(p, thread)
            // the first mark into view, once the marked paragraph has its box (two turns: the marks' layout, then its geometry)
            guard let first = marks.keys.min(), let r = marks[first]?.first else { ThreadFound.lastMove = "no mark in the text"; return }   // M2.1
            await Task.yield(); await Task.yield()
            guard !main[first].isEmpty else { ThreadFound.lastMove = "empty paragraph"; return }   // M2.1
            let share = CGFloat(main[first].distance(from: main[first].startIndex, to: r.lowerBound)) / CGFloat(main[first].count)
            let key = ThreadFound.key(p, thread), words = ThreadFound.words(p)
            let move: @MainActor (CGRect) -> Void = { _ in ThreadFoundWait.run(key) }   // the paragraph's report runs the one attempt again
            // F1.2: ONE attempt for this passage, run by whichever comes last: this first try, the paragraph's box, the page shown, a forget
            ThreadFoundWait.arm(key) { [boxes, shownPage] in
                let box = boxes.byIndex[first] ?? .null
                // no box yet: the attempt waits for the paragraph's own report (ThreadParagraphBoxes.took), never given up (bed0025be)
                guard !box.isNull else { boxes.waiting = (first, move); ThreadFound.lastMove = "waiting for the paragraph's box"; return }
                // M2.2: the page not shown yet keeps the attempt; once its box reads shown, the paragraph's box as it stands then
                if !shownPage.shown, let pg = shownPage { pg.waitShown = { ThreadFoundWait.run(key) }; ThreadFound.lastMove = "waiting for the page to show"; return }
                boxes.waiting = nil
                ThreadFound.bringIntoView(top: box.minY + box.height * share, key: ThreadFound.key(p, thread), words: words, page: shownPage)
            }
            ThreadFoundWait.run(key)
        } else {
            boxes.waiting = nil; marks = [:]; ThreadFoundWait.disarm(); ThreadFound.lastMove = "waiting for the page's marks"   // F1.1: the script's answer
            // the typed words in the page by the row's rule; a related mail (no typed words) marks its passage by the Mac's own script
            page = p.letters.isEmpty ? p.page(in: thread, content: c).map { PassageMark.script($0) } : ThreadFound.pageScript(p.letters)
            ThreadFound.drawnFor = ThreadFound.key(p, thread)
        }
    }

    private func paper(_ c: MessageBodyContent) -> some View {
        VStack(alignment: .leading, spacing: ThreadMetrics.blockGap) {
            if let line = Self.picturesLine(c, asked: state.picturesOnce) { picturesLine(line, offer: c.blockedPictures > 0 && !state.picturesOnce) }
            ThreadPaper(content: c, foldOpen: state.foldOpen, fit: state.paper, loadPictures: state.picturesOnce, found: page,
                        moveKey: ThreadFound.passage(thread).map { ThreadFound.key($0, thread) } ?? "",
                        moveWords: ThreadFound.passage(thread).map { ThreadFound.words($0) } ?? [])
                .padding(.horizontal, -ThreadMetrics.side)   // `.paper{margin:0 -18px}`: the sender's page runs edge to edge
            if ThreadBodyWay.hasQuote(c) { ThreadDotsPill(open: state.foldOpen) { _ = state.toggleFold(m) } }   // unit O2.3: the kept split
        }
    }

    /// The Mac's pictures sentence (`blockedLabel`: pictures, then trackers); after Load once only the trackers part, as the Mac's line once
    /// the pictures are on screen (MessageBodyView.picturesSentence); nil when there is nothing to say.
    static func picturesLine(_ c: MessageBodyContent, asked: Bool) -> String? {
        guard asked, c.blockedPictures > 0 else { return c.blockedLabel }
        return c.pixelTrackers > 0 ? MessageBodyWords.picturesLine(pictures: 0, trackers: c.pixelTrackers) : nil
    }

    /// `.pline{padding:9px 12px;border-radius:12px;background:var(--chip);font-size:13px;color:var(--ink2)}` with
    /// `.pline a{margin-left:auto;color:var(--accent);font-weight:600}`: the sentence, then Load once at its right end.
    private func picturesLine(_ line: String, offer: Bool) -> some View {
        HStack(spacing: WhooshSpacing.s8) {
            Text(line).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(2).frame(maxWidth: .infinity, alignment: .leading)
            if offer {
                Button(MessageBodyWords.loadOnce) { state.picturesOnce = true }
                    .fontWeight(.semibold).foregroundStyle(WhooshPalette.accent).buttonStyle(PressStyle()).fixedSize()
                    .accessibilityIdentifier("iphone-thread.body.load-once")
            }
        }
        .phoneText(PhoneType.footnote)
        .padding(.horizontal, WhooshSpacing.s12).padding(.vertical, ThreadMetrics.pictureLinePad)
        .background(PhoneGround.trackFill, in: RoundedRectangle(cornerRadius: WhooshSpacing.s12, style: .continuous))
        .accessibilityElement(children: .contain).accessibilityIdentifier("iphone-thread.body.pictures")
    }

    private var missing: some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
            if !thread.preview.isEmpty {
                Text(thread.preview).whooshText(ThreadMetrics.reading).foregroundStyle(WhooshPalette.label)
                    .fixedSize(horizontal: false, vertical: true).textSelection(.enabled)
            }
            HStack(spacing: WhooshSpacing.s6) {
                Image(systemName: "arrow.down.circle")
                Text(ThreadPhoneWords.notDownloaded)
            }
            .phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
        }
        .accessibilityElement(children: .combine)
    }
}

/// `.more3`: the one three-dot pill (F2). Its tap target is 44 pt; the pill itself is 38 x 20 as drawn.
struct ThreadDotsPill: View {
    let open: Bool
    let toggle: () -> Void

    var body: some View {
        Button(action: toggle) {
            Image(systemName: "ellipsis").font(.system(size: PhoneType.headline.size, weight: .bold)).foregroundStyle(WhooshPalette.secondaryLabel)
                .frame(width: ThreadMetrics.dotsWidth, height: ThreadMetrics.dotsHeight)
                .background(PhoneGround.trackFill, in: Capsule())
                .frame(minWidth: PhoneMetrics.roundButton, minHeight: PhoneMetrics.roundButton, alignment: .leading).contentShape(Rectangle())
        }
        .buttonStyle(PressStyle())
        .accessibilityLabel(open ? ThreadPhoneWords.hideRest : ThreadPhoneWords.showRest)
        .accessibilityValue(open ? "open" : "folded")
        .accessibilityIdentifier("iphone-thread.body.dots")
    }
}
