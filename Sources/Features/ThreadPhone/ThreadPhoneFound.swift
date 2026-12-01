import SwiftUI

/// D7 (drawing O3): the words a search found, marked in the mail opened from its result, by the Mac's own rule (MessageBodyPassage.swift: PassageMark,
/// the accent at PassageMark.tint behind the found letters; the Mac reader's earlier messages, ReaderEarlier.swift:51, and its page script). The mark stands
/// while the search does: opening the mail another way clears the passage (ThreadPhoneState.reset), and a search that ends takes it away.
@MainActor
enum ThreadFound {
    /// The search's hand-over for this conversation, while the search stands. Its typed words are marked wherever the open mail's text holds them,
    /// whatever place the engine found them in first (b1b4cdc3e, the opened Duo: "quote" found in the subject and the file's name stood unmarked
    /// in "Please find the signed quote attached": the passage was the file's, `marksText` false, so nothing was marked).
    static func passage(_ t: ReaderThread) -> ReaderPassage? {
        guard let p = ThreadPhoneState.shared.found, p.isFor(t), !p.letters.isEmpty || p.marksText, SearchPhoneModel.shared.active else { return nil }   // S4.2: `active` read only for this mail's own passage
        return p
    }

    /// The marked ranges of each paragraph (index to ranges), off the first frame (the caller runs it in a task): every occurrence of the typed
    /// words by the search row's own rule (SearchPhoneWords.spans: each word's stem at a word's start, case and accent blind); a related mail (no
    /// typed words) marks its passage (the Mac's PassageMark).
    /// The terms to look for: each handed word, and each handed PHRASE kept whole (a term holding white space: its words in order, the white
    /// space folded to one space), its quotes taken off its ends. 16e07a6db (13.png): '"0.84 EUR"' split into "0.84" and "EUR" marked every
    /// "EUR" of the mail; the Mac marks a quoted phrase only whole (SearchEngine.exactRanges, SearchEngine.swift:168-181).
    static func words(_ p: ReaderPassage) -> [String] {
        let quotes = CharacterSet(charactersIn: "\"'\u{201C}\u{201D}\u{2018}\u{2019}\u{00AB}\u{00BB}")
        return SearchLetters.words(p.letters.map { $0.trimmingCharacters(in: quotes.union(.whitespacesAndNewlines))
            .split(whereSeparator: { $0.isWhitespace }).joined(separator: " ") })
    }

    static func ranges(_ p: ReaderPassage, paragraphs: [String]) -> [Int: [Range<String.Index>]] {
        let terms = words(p)
        let phrases = terms.filter { $0.contains(" ") }, free = terms.filter { !$0.contains(" ") }
        var out: [Int: [Range<String.Index>]] = [:]
        for (i, text) in paragraphs.enumerated() {
            var r = p.letters.isEmpty ? PassageMark.ranges(passage: p.text, letters: [], in: text) : SearchPhoneWords.spans(free, in: text)
            if !p.letters.isEmpty { r += phrases.flatMap { phraseRanges($0, in: text) } }
            r.sort { $0.lowerBound < $1.lowerBound }
            if !r.isEmpty { out[i] = r }
        }
        return out
    }

    /// Where a phrase stands whole: its words in order, any white space between them (a space, a line break, a no-break space), case blind, not
    /// glued to a letter, a figure or a joining sign before it nor to a letter or figure after it (the Mac's exactRanges rule).
    static func phraseRanges(_ phrase: String, in text: String) -> [Range<String.Index>] {
        let body = phrase.split(separator: " ").map { NSRegularExpression.escapedPattern(for: String($0)) }.joined(separator: "\\s+")
        guard !body.isEmpty, let re = try? NSRegularExpression(pattern: "(?<![\\p{L}\\p{N}.,/-])" + body + "(?![\\p{L}\\p{N}])",
                                                              options: [.caseInsensitive]) else { return [] }
        return re.matches(in: text, range: NSRange(text.startIndex..., in: text)).compactMap { Range($0.range, in: text) }
    }

    /// The page script that marks every occurrence of the typed words in a designed page, by the same rule (each stem at a word's start, case
    /// blind; accents are not folded in the page), as `mark.pm` (the Mac script's class, so PassageMark.script(nil) takes them off). Answers
    /// [marks made, where the first stands as a share of the page's height].
    static func pageScript(_ words: [String]) -> String {
        let quotes = CharacterSet(charactersIn: "\"'\u{201C}\u{201D}\u{2018}\u{2019}\u{00AB}\u{00BB}")
        let terms = words.map { $0.trimmingCharacters(in: quotes.union(.whitespacesAndNewlines)).split(whereSeparator: { $0.isWhitespace }).map { $0.lowercased() } }
        // a phrase stays whole (its words in order, \s+ between, the Mac's not-glued rule); a free word is its stem at a word's start
        let stems = terms.filter { $0.count == 1 }.map { SearchEngine.stem($0[0]) }.filter { !$0.isEmpty }
        let phrases = terms.filter { $0.count > 1 }.map { $0.map { NSRegularExpression.escapedPattern(for: $0) }.joined(separator: "\\s+") }
        let arg = (try? JSONEncoder().encode([stems, phrases])).flatMap { String(data: $0, encoding: .utf8) } ?? "[[],[]]"
        return """
        (function(A){
        var S=A[0],P=A[1];
        var old=document.querySelectorAll('mark.pm');
        for(var i=0;i<old.length;i++){var m=old[i],p=m.parentNode;while(m.firstChild)p.insertBefore(m.firstChild,m);p.removeChild(m);p.normalize();}
        if(!S.length&&!P.length)return [0,0];
        var root=document.getElementById('m')||document.body,w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT),nodes=[],n;
        while((n=w.nextNode()))nodes.push(n);
        var made=0,L=/[\\p{L}\\p{N}]/u;
        for(var a=0;a<nodes.length;a++){var nd=nodes[a],s=nd.nodeValue,low=s.toLowerCase(),hits=[];
         for(var j=0;j<S.length;j++){var st=S[j],at=0,k;while((k=low.indexOf(st,at))>=0){if(k===0||!L.test(s.charAt(k-1)))hits.push([k,k+st.length]);at=k+st.length;}}
         for(var g=0;g<P.length;g++){var re=new RegExp('(^|[^\\p{L}\\p{N}.,/-])('+P[g]+')(?![\\p{L}\\p{N}])','giu'),mm;
          while((mm=re.exec(s))){var b0=mm.index+mm[1].length;hits.push([b0,b0+mm[2].length]);if(re.lastIndex===mm.index)re.lastIndex++;}}
         if(!hits.length)continue;
         hits.sort(function(x,y){return x[0]-y[0];});
         var keep=[],end=-1;for(var h=0;h<hits.length;h++){if(hits[h][0]>=end){keep.push(hits[h]);end=hits[h][1];}}
         for(var q=keep.length-1;q>=0;q--){var mid=nd.splitText(keep[q][0]);mid.splitText(keep[q][1]-keep[q][0]);
          var mk=document.createElement('mark');mk.className='pm';mid.parentNode.replaceChild(mk,mid);mk.appendChild(mid);made++;}
        }
        var first=document.querySelector('mark.pm'),y=0;
        if(first){y=first.getBoundingClientRect().top/(document.body.getBoundingClientRect().height||1);}
        return [made,y];
        })(\(arg))
        """
    }

    /// A paragraph with its found words on the phone's search mark: the same token as the search's result row (WhooshPalette.searchMark,
    /// SearchPhoneRow's `tint`; the lead's ruling, 23 Nov: one mark, one look), the text's colour unchanged.
    static func marked(_ text: String, _ ranges: [Range<String.Index>], scheme: ColorScheme) -> AttributedString {
        var a = AttributedString(text)
        for r in ranges { if let ar = Range(r, in: a) { a[ar].backgroundColor = WhooshPalette.searchMark.color(scheme) } }
        return a
    }

    /// The page's style for the script's marks: the same token on the sender's light paper. It outranks the Mac page's own `mark.pm` rule (the
    /// accent at PassageMark.tint, MessageBodyDocument.swift:159) by one element; the colour is the token's, never typed here.
    static var pageStyle: String {
        let c = WhooshPalette.searchMark.value(.light)
        func v(_ x: Double) -> Int { Int((x * 255).rounded()) }
        return "<style>html.original body mark.pm,html.app body mark.pm{background:rgb(\(v(c.red)),\(v(c.green)),\(v(c.blue)))!important}</style>"
    }

    /// The marks drawn now in the open mail (the written text's ranges, or the page script's count), for the socket.
    static var drawn = 0
    /// The passage key the marks' task last finished for ("" when withdrawn): served beside the current key, so a reader tells a task
    /// still to run (late) from marks that finished and found nothing (round 5, b7f68be4f: found_marks 0 under a load of 300 to 470).
    static var drawnFor = ""

    // MARK: the first found word brought into view (the Mac reader's own move: ReaderPane.swift:103, :160)

    /// The first mark's top as drawn (global points; -1 before any) and the box the person can see: the page's view, above the keyboard.
    static var markTop: CGFloat = -1
    static var visible: CGRect { visibleBox(in: nil) }
    /// The box of the page the word stands in (its own scroll view, ThreadPageBox), above the keyboard; the shared record outside a page.
    static func visibleBox(in page: ThreadPageBox?) -> CGRect {
        var v = page?.view ?? ThreadDrawn.viewport
        let f = PhoneFrameState.shared
        if !v.isNull, f.keyboardHeight > 0, f.keyboardTop > v.minY { v.size.height = min(v.height, f.keyboardTop - v.minY) }
        return v
    }
    /// The passage the page was last moved for: the move runs ONCE per opened mail and passage, never again while the person types on with
    /// the same mail open (the passage is set at the open, not by the typing) and never against the person's own scroll after it.
    private static var movedFor = "", movedOn: ObjectIdentifier? = nil   // FW1: and the page it moved: a page opened again for the same mail and words moves again

    /// Moves the open mail so that `top` (the first mark's top, global points) stands a quarter down the visible box; no move when it already
    /// stands inside it. Runs after the marks are drawn (never on the first frame), through the page's own scroll door (ThreadPhoneState.scrollAsk).
    static func bringIntoView(top: CGFloat, key: String, words: [String], page: ThreadPageBox?) {
        guard page.shown else { lastMove = "page not shown"; return }      // a page off the screen never moves the mail nor takes the passage's one move (M2.1: said)
        markTop = top
        // the person's scroll holds the move for the same search only: a longer word keeps it, other words (a new search) let go of it
        if !words.isEmpty, !lastWords.isEmpty, !zip(words, lastWords).allSatisfy({ $0.hasPrefix($1) || $1.hasPrefix($0) }) || words.count != lastWords.count {
            heldByPerson = false
        }
        lastWords = words
        guard key != movedFor || page.map(ObjectIdentifier.init) != movedOn else { lastMove = "same key"; return }
        guard top >= 0 else { lastMove = "no top"; return }
        guard !heldByPerson else { lastMove = "held by the person"; return }
        movedFor = key; movedOn = page.map(ObjectIdentifier.init)
        let v = visibleBox(in: page)
        guard !v.isNull, v.height > 0 else { lastMove = "no visible box"; return }
        if top >= v.minY + WhooshSpacing.s8, top <= v.maxY - ThreadMetrics.reading.lineHeight * 2 { lastMove = "in view"; return }
        let here = page?.scrollY ?? ThreadDrawn.scrollY
        let y = max(0, here + top - (v.minY + v.height / 4))
        lastMove = "moved"
        if placeBefore == nil { placeBefore = ThreadDrawn.scrollY }      // the place before this search's first move (the shown page's record)
        // the door is re-armed first: an ask equal to one a page left unread would change nothing and move nothing
        ThreadPhoneState.shared.scrollAsk = nil
        DispatchQueue.main.async { ThreadPhoneState.shared.scrollAsk = y }
    }

    /// THE MOVE BELONGS TO THE PASSAGE (the lead, 24 Nov, s19 pictures 10 to 19): the place the mail had before this search's first move, and the
    /// return to it when the passage for this mail is withdrawn (an open of the same mail with no passage, or the search's end) while the person has
    /// not scrolled the mail since. A finger's scroll keeps the place the person chose. One return, no animation; a new move cuts it.
    private static var placeBefore: CGFloat?
    static var returnedTo: CGFloat = -1

    static func withdrawn() {
        defer { forget(); if lastMove == "waiting for the marks" { lastMove = "no passage" } }   // M2.3, F1.1: a withdrawn passage says so
        guard let before = placeBefore, !heldByPerson else { return }
        returnedTo = before
        ThreadPhoneState.shared.scrollAsk = nil
        DispatchQueue.main.async { ThreadPhoneState.shared.scrollAsk = before }
        pendingReturn = true
    }
    /// Set by `withdrawn` so the served outcome says "returned" after `forget` clears the rest.
    private static var pendingReturn = false

    /// The words of the last move, and what the last move did (served `found_move`).
    private static var lastWords: [String] = []
    static var lastMove = ""

    /// The one key of a hand-over: the mail, the TYPED WORDS and the passage's line. A longer word for the same mail ("q", "qu", … "quote" each hand
    /// a passage over) is a new key: its marks are found again and the page moves once more for it (the line alone could stay the same and
    /// keep the first letter's marks and move).
    static func key(_ p: ReaderPassage, _ t: ReaderThread) -> String {
        [t.messageId, p.letters.joined(separator: "\u{2}"), p.text].joined(separator: "\u{1}")
    }

    /// The person scrolled this mail (a finger, or the test copy's scroll door): no later passage moves it again until another mail shows.
    static var heldByPerson = false

    /// A mail opened another way (no passage), or another mail on the page: nothing to bring, and the next passage moves again.
    static func forget() {
        ThreadFoundWait.noteForget(); markTop = -1; movedFor = ""; heldByPerson = false; lastWords = []; placeBefore = nil   // F1.6: counted first
        lastMove = pendingReturn ? "returned" : ""; if lastMove.isEmpty { lastMove = "waiting for the marks" }   // F1.1: no '' left standing
        if !pendingReturn { returnedTo = -1; ThreadFoundWait.again() }   // F1.2: the passage that stands, its marks drawn, moves once more
        pendingReturn = false
    }
}

/// The written paragraphs' boxes of one page (global points), kept by reference: a report changes no state, so nothing is redrawn for it.
@MainActor
final class ThreadParagraphBoxes {
    /// Each paragraph's box as its view reports it; a report of the paragraph a move waits for runs that move once.
    var byIndex: [Int: CGRect] = [:] { didSet { tookBox() } }
    /// The found word's move waiting for its paragraph's first box (device runs 09eb2d10f and bed0025be: found_move '', mark_top -1, the
    /// page shown at rest): the body's task no longer gives up; the paragraph's own geometry report runs the move once. No timer, no
    /// polling: one lookup per paragraph report while a move waits, one nil test otherwise.
    var waiting: (index: Int, run: @MainActor (CGRect) -> Void)?

    private func tookBox() {
        guard let w = waiting, let box = byIndex[w.index], !box.isNull else { return }
        waiting = nil
        w.run(box)
    }
}
