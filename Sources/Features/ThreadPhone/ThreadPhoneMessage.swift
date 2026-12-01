import SwiftUI

/// `.fold`: each earlier message as one line (who, its first words, the day), hairlines between. A tap unfolds it in place with its whole
/// text when the core holds it; a message the core does not hold says "Not downloaded yet".
struct ThreadFoldStrips: View {
    @Environment(\.threadPageBox) private var page
    let thread: ReaderThread
    let expanded: Set<Int>
    /// The message an open reply answers: its row carries the accent mark (ThreadAnsweredMark).
    var answered: String? = nil
    let toggle: (Int) -> Void

    /// The row's scroll id (a tap that opens a row scrolls it into view).
    static func rowId(_ index: Int) -> String { "iphone-thread.messages.\(index)" }

    var body: some View {
        VStack(spacing: 0) {
            ForEach(thread.entries(earlierOpen: false).filter { $0.index < thread.earlierCount }, id: \.index) { e in
                let open = expanded.contains(e.index)
                Button { toggle(e.index) } label: {
                    VStack(alignment: .leading, spacing: WhooshSpacing.s4) {
                        HStack(spacing: WhooshSpacing.s6) {
                            Text(e.from ?? Words.text("Message %@", e.index + 1)).whooshText(ThreadMetrics.strip, emphasized: true)
                                .foregroundStyle(WhooshPalette.label).lineLimit(1).layoutPriority(1)
                            // Frame 23 `.fold`: the name in bold, then the mail's first words in grey on the same line. The words are the Mac's folded
                            // earlier message's: its preview, else "Not downloaded yet" (Reader/ReaderEarlier.swift:39-41), never an empty gap.
                            if !open { Text(Self.firstWords(e.fact)).whooshText(ThreadMetrics.strip).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1) }
                            Spacer(minLength: WhooshSpacing.s8)
                            // The look is the mock-up's (lead's rule, 20 Nov 14:0x): the day word at the right, `<time>${m.time.split(" ")[0]}</time>`
                            // (iphone-screens-s1 g2.mjs:7; index.html `.fold time{margin-left:auto;color:var(--ink3)}`), not the Mac's full time.
                            Text(Self.day(e.time)).whooshText(ThreadMetrics.strip).foregroundStyle(WhooshPalette.tertiaryLabel).lineLimit(1)
                        }
                        if open {
                            Text(words(e)).whooshText(ThreadMetrics.reading).foregroundStyle(WhooshPalette.label)
                                .fixedSize(horizontal: false, vertical: true).multilineTextAlignment(.leading)
                        }
                    }
                    // index.html `.fold div{padding:9px 18px}`: the drawn line's own height (the 44 pt floor made each line taller than drawn)
                    .padding(.horizontal, ThreadMetrics.side).padding(.vertical, ThreadMetrics.foldPad)
                    .frame(maxWidth: .infinity, alignment: .leading).contentShape(Rectangle())
                }
                .buttonStyle(PressStyle())
                .overlay(alignment: .top) { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator) }
                .overlay(alignment: .leading) { if let a = answered, e.fact?.id == a { ThreadAnsweredMark() } }
                .id(Self.rowId(e.index))
                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { box in page?.rows[e.index] = box; page.onScreen { ThreadDrawn.rows[e.index] = box } }
                .accessibilityValue(open ? "expanded" : "folded")
                .accessibilityIdentifier("iphone-thread.messages.\(e.index)")
            }
        }
        .overlay(alignment: .bottom) { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator) }
        // `.sumc{margin:0 16px 4px}` then `.fold{border-top:1px}`: the card's own 4 is the only room above the first folded line (the C2 reading:
        // 8.5 built, 4.5 drawn; a 4 of the list's own was added on top). Measured for the socket.
        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { guard page.shown else { return }; ThreadDrawn.folds = $0 }
    }

    /// The day a folded line draws at its right: the Mac's time (ReaderWords.when) without its clock. A weekday or "Today" while the rule
    /// gives one ("Mon" of "Mon 14:02"); the WHOLE short date when the rule gives a date, both words in the rule's order ("Nov 16" of
    /// "Nov 16 14:02"). The lead's device run of 23 Nov 18:49: the first word alone drew the lone month "Nov" for a mail seven days old.
    static func day(_ time: String?) -> String {
        (time ?? "").split(separator: " ").filter { !isClock($0) }.joined(separator: " ")
    }

    /// "14:02": figures, one colon, figures (the rule's 24-hour clock).
    private static func isClock(_ w: Substring) -> Bool {
        let p = w.split(separator: ":", omittingEmptySubsequences: false)
        return p.count == 2 && p.allSatisfy { !$0.isEmpty && $0.allSatisfy(\.isNumber) }
    }

    /// A folded earlier message's first words, as the Mac's folded row: the preview, else "Not downloaded yet".
    static func firstWords(_ fact: ReaderFact?) -> String {
        let preview = fact?.preview ?? ""
        return preview.isEmpty ? ThreadPhoneWords.notDownloaded : preview
    }

    private func words(_ e: ReaderThread.Entry) -> String {
        guard let fact = e.fact else { return ThreadPhoneWords.notDownloaded }
        if let whole = ReaderFact.wholeText(fact.id), !whole.isEmpty { return whole }
        return fact.preview.isEmpty ? ThreadPhoneWords.notDownloaded : fact.preview
    }
}

/// `.msg`: the open message. The sender line (a tap opens the header), the code pill when it carries one, the body, its files and the
/// trackers line. The body reads at the drawing's reading size (ThreadPhoneBody).
struct ThreadOpenMessage: View {
    @Environment(\.threadPageBox) private var page
    let thread: ReaderThread
    let state: ThreadPhoneState
    var stage = 2   // unit S2.2: the page's stage; 1 draws the head alone (the head line, the header card, the code pill), 2 the rest
    @State private var bodies = ReaderBodies.shared  // local-ui: observed, a body that lands later redraws the message
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    private let m = AppModel.shared

    var body: some View {
        let _ = PhoneBodies.ran(.message)   // unit R2.2: this body's runs in the turn
        let _ = bodies.revision
        let account = PhoneAccounts.of(thread.accountId, in: m)
        let row = state.row(m)
        VStack(alignment: .leading, spacing: ThreadMetrics.blockGap) {
            ThreadSenderLine(thread: thread, account: account, unread: (row?.unread ?? false) && ThreadOpenRead.shared.asked != thread.threadId, open: state.headerOpen) {
                withAnimation(reduceMotion ? nil : WhooshMotion.unfold) { _ = state.toggleHeader(m) }
            }
            // the answered message, while a reply to it is open (the Mac's reader marks nothing; the lead's design: the accent on the leading edge)
            .overlay(alignment: .leading) {
                if QuickReplyModel.shared.isOpen, QuickReplyModel.shared.replyMessageId == thread.messageId { ThreadAnsweredMark().padding(.leading, -ThreadMetrics.side) }
            }
            // the open message's head in global points, for the socket
            .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).minY } action: { y in page.onScreen { ThreadDrawn.headY = y } }
            if state.headerOpen {
                ThreadHeaderCard(thread: thread, account: account, copied: state.copiedFor == "address:" + thread.messageId) { _ = state.copyAddress(m) }
                    .transition(.opacity)
            }
            if let code = thread.open.code {
                ThreadCodePill(code: code, copied: state.copiedFor == thread.messageId) { _ = state.copyCode(m) }
            }
            if stage >= 2 { ThreadPhoneBody(thread: thread, state: state) }
            if stage >= 2, !thread.attachmentNames.isEmpty { ThreadFileChips(names: thread.attachmentNames) { state.preview($0) } }
            Button { state.openFiles() } label: {
                Text(trailer).whooshText(ThreadMetrics.strip).foregroundStyle(WhooshPalette.secondaryLabel)
                    .frame(minHeight: PhoneMetrics.roundButton, alignment: .leading).contentShape(Rectangle())
            }
            .buttonStyle(PressStyle()).disabled(PhoneTouchRecord.shut("thread-no-files", thread.attachmentNames.isEmpty)).accessibilityIdentifier("iphone-thread.files").opacity(stage >= 2 ? 1 : 0)
        }
        .padding(.horizontal, ThreadMetrics.side).padding(.top, WhooshSpacing.s14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("iphone-thread.messages.\(thread.earlierCount)")
    }

    /// `.trk`: "No trackers · 1 file"; a tap opens the mail's files (screen 26).
    private var trailer: String {
        let trackers = ReaderWords.trackers(thread.open.trackers)
        return thread.attachmentNames.isEmpty ? trackers : trackers + " · " + ThreadPhoneWords.fileCount(thread.attachmentNames.count)
    }
}

/// `.files`: one chip per file (its kind tile, its name, its size when known). A tap previews the file (screen 27).
struct ThreadFileChips: View {
    let names: [String]
    let open: (Int) -> Void

    var body: some View {
        ScrollView(.horizontal) {
            HStack(spacing: WhooshSpacing.s10) {
                ForEach(Array(names.enumerated()), id: \.offset) { i, name in
                    Button { open(i) } label: {
                        HStack(spacing: WhooshSpacing.s8) {
                            ThreadFileTile(tag: ThreadFileKind.tag(name))
                                .background(PhoneGround.trackFill, in: RoundedRectangle(cornerRadius: ThreadMetrics.fileTileRadius, style: .continuous))
                            Text(name).whooshText(ThreadMetrics.strip, emphasized: true).foregroundStyle(WhooshPalette.label).lineLimit(1)
                        }
                        .padding(.leading, WhooshSpacing.s8).padding(.trailing, WhooshSpacing.s12).padding(.vertical, WhooshSpacing.s8)
                        .overlay { RoundedRectangle(cornerRadius: ThreadMetrics.fileChipRadius, style: .continuous).strokeBorder(WhooshPalette.separator, lineWidth: WhooshMetrics.separator) }
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(PressStyle()).accessibilityIdentifier("iphone-thread.attachments.\(i)")
                }
            }
        }
        .scrollIndicators(.hidden)
    }
}

/// The kind tile: the file's extension ("PDF", "SVG"), the same in every language; a file with none, or a longer one, shows the document sign
/// (catalogue round: a capitalised "FILE" was a word to translate that does not fit the 34 pt tile in most languages: FICHIER, DATEI, ARCHIVO).
struct ThreadFileTile: View {
    let tag: String?

    var body: some View {
        Group {
            if let tag { Text(tag).whooshText(ThreadMetrics.fileTag) } else { Image(systemName: "doc").font(.system(size: ThreadMetrics.fileTag.size)) }
        }
        .foregroundStyle(WhooshPalette.secondaryLabel)
        .frame(width: ThreadMetrics.fileTileW, height: ThreadMetrics.fileTileH)
    }
}

/// The answered message's mark: the accent on the row's leading edge, 3 wide, the row's height (the lead's design, 21 Nov; the Mac's thread
/// view has no mark for it: its reader never reads the quick reply's `replyMessageId`).
struct ThreadAnsweredMark: View {
    @Environment(\.threadPageBox) private var page
    var body: some View {
        Rectangle().fill(WhooshPalette.accent).frame(width: ThreadMetrics.answeredMark).accessibilityHidden(true)
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { guard page.shown else { return }; ThreadDrawn.bar = $0 }
            .onDisappear { page.onScreen { ThreadDrawn.bar = .null } }
    }
}
