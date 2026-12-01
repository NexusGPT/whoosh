import SwiftUI
#if os(iOS)
import QuickLook
#endif

/// The pages the open mail pushes on the root's one stack (screens 26 and 27). Each draws its own top line and Back (the root hides the
/// system bar); Back pops the page through the open mail's own path.
struct ThreadPhonePage: View {
    let page: ThreadPage

    var body: some View {
        switch page {
        case .files: ThreadFilesPage(state: ThreadPhoneState.shared)
        case .preview(let i): ThreadPreviewPage(state: ThreadPhoneState.shared, index: i)
        }
    }
}

/// Screen 26: the mail's files, pictures and videos first, then the other files, each saying whether it is on this iPhone.
struct ThreadFilesPage: View {
    let state: ThreadPhoneState
    private let m = AppModel.shared
    @Environment(\.phoneFrame) private var frame   // E2.12: the top row's drop on the Duo (PhoneHead.topKeyDrop)

    var body: some View {
        let files = ThreadFiles.of(state, m)
        VStack(alignment: .leading, spacing: 0) {
            HStack {
                PhoneTopBack(words: ThreadPhoneWords.theMail, id: "iphone-thread.files.back") { state.pages = [] }   // the frame's drawn back link
                Spacer()
                // Frame 26 `top(…, "<small>5 files</small>…")`: the count sits at the top line's right end, the title stands alone (`ttl("Files")`).
                Text(ThreadPhoneWords.fileCount(files.count)).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel).lineLimit(1)
                    .accessibilityIdentifier("iphone-thread.files.count")
            }
            .padding(.leading, PhoneMetrics.topLead).padding(.trailing, PhoneMetrics.topTrail)     // looks.css `.top{padding:0 14px 0 16px}`
            .offset(y: PhoneHead.topKeyDrop(frame))   // E2.12: on the Duo the row's words from DUO_TOP_KEY_INK_PT, as PhoneTopLine's; nothing under it moves
            PhoneTitleLine(title: ThreadPhoneWords.files).padding(.top, -PhoneHead.topAir(frame)).padding(.bottom, WhooshSpacing.s8)   // E2.14: on the Duo the row is the air (title from 44), as Settings
            ScrollView {
                VStack(alignment: .leading, spacing: 0) {
                    section(ThreadPhoneWords.picturesAndVideos, files.filter { ThreadFileKind.isPicture($0.name) })
                    section(ThreadPhoneWords.otherFiles, files.filter { !ThreadFileKind.isPicture($0.name) })
                }
            }
        }
        // Frame 26 is a plain `.scr`, not `.grp`: the page stands on the list's ground, its card outlined (`.scr:not(.grp) .gl`).
        .background(PhoneGround.list.ignoresSafeArea())
        .toolbar(.hidden)
        .accessibilityIdentifier("iphone-thread.files.page")
    }

    @ViewBuilder
    private func section(_ title: String, _ list: [ThreadFiles.Item]) -> some View {
        if !list.isEmpty {
            Text(title.uppercased()).phoneText(PhoneType.footnote, emphasized: true).foregroundStyle(WhooshPalette.secondaryLabel)
                .padding(.horizontal, PhoneMetrics.gutter + WhooshSpacing.s14).padding(.top, WhooshSpacing.s6).padding(.bottom, WhooshSpacing.s6)
            // `gl([gr(name, { icon: "doc" | "cloud", sub })])`: tile rows in one card, a hairline between them and around the card
            VStack(spacing: 0) {
                ForEach(Array(list.enumerated()), id: \.element.index) { i, f in
                    ThreadGroupRow(symbol: f.local ? "doc" : "cloud", word: f.name, tick: nil, first: i == 0, id: "iphone-thread.files.row.\(f.index)",
                                   sub: ThreadFiles.line(f)) { state.preview(f.index) }
                        .onAppear { ThreadFilesDrawn.names.insert(f.name) }
                        .onDisappear { ThreadFilesDrawn.names.remove(f.name) }
                }
            }
            .background(PhoneGround.card, in: RoundedRectangle(cornerRadius: ThreadMetrics.groupRadius, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: ThreadMetrics.groupRadius, style: .continuous).strokeBorder(WhooshPalette.separator, lineWidth: WhooshMetrics.separator))
            .padding(.horizontal, ThreadMetrics.groupSide).padding(.bottom, WhooshSpacing.s14)
        }
    }
}

/// The file rows the Files page has on screen now, for the socket (merge 20: the picture tool called the page blank; the state listed the file,
/// nothing said whether its row was drawn).
@MainActor
enum ThreadFilesDrawn {
    static var names: Set<String> = []
}

/// The open mail's files as the core lists them (its own path when the file is on this iPhone); the names alone when the core lists none.
@MainActor
enum ThreadFiles {
    typealias Item = ThreadFileItem

    /// The row's second line: the file's kind first, as the Mac's attachment card reads it from the name (Reader/ReaderAttachment.swift:7, 30:
    /// "PDF"), then where the file is (drawing 26: "PDF · on this iPhone"); the kind is left out when the name has no extension.
    static func line(_ f: Item) -> String {
        let kind = (f.name as NSString).pathExtension.uppercased()
        let place = f.local ? ThreadPhoneWords.onThisPhone : ThreadPhoneWords.notOnThisPhone
        return kind.isEmpty ? place : kind + " · " + place
    }

    /// Ruling A1.2: the list the part holds (ThreadFileShelf, read when the mail opened and when the stream said a file changed), never a
    /// store read here: a view's body calls this at every render (the files read waited 217 ms on the owner's phone, 24 Nov).
    static func of(_ state: ThreadPhoneState, _ m: AppModel) -> [Item] {
        guard let t = state.thread(m) else { return [] }
        let shelf = ThreadFileShelf.shared
        if shelf.messageId == t.messageId, let held = shelf.items, !held.isEmpty { return held }
        return t.attachmentNames.enumerated().map { Item(index: $0.offset, id: nil, name: $0.element, path: nil, onDisk: false) }
    }
}

/// Screen 27: one file (unit A1, the lead's design). The head stays (Done, "n of m", the name); under it ONE of three things: the system's
/// viewer (Quick Look) when the file is on this iPhone; while the engine fetches it, its kind sign, its name and "Downloading…" beside the
/// system's small activity mark; when the fetch failed, the sign, the name, one sentence and Try again. The landing swaps in the viewer with
/// the frame's own swap (none under Reduce Motion); nothing waits for a tap.
struct ThreadPreviewPage: View {
    let state: ThreadPhoneState
    let index: Int
    private let m = AppModel.shared
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        let files = ThreadFiles.of(state, m)
        let file = files.first { $0.index == index }
        let shown = ThreadFileShelf.shared.shown(file)
        VStack(spacing: 0) {
            HStack {
                Button { state.pages = [] } label: {
                    Text(ThreadPhoneWords.done).phoneText(PhoneType.callout, emphasized: true).foregroundStyle(WhooshPalette.accent)
                        .frame(minWidth: PhoneMetrics.roundButton, minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
                }
                .buttonStyle(PressStyle()).accessibilityIdentifier("iphone-thread.preview.done")
                Spacer()
                Text(ThreadPhoneWords.position(index + 1, max(files.count, 1))).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
            }
            .padding(.horizontal, PhoneMetrics.gutter)
            Text(file?.name ?? "").phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label).lineLimit(1)
                .padding(.horizontal, PhoneMetrics.gutter).accessibilityIdentifier("iphone-thread.preview.name")
                .modifier(ThreadPreviewNameDrawn(name: file?.name ?? ""))
            ZStack {
                switch shown {
                case .viewer(let path):
                    viewer(path).transition(.opacity)
                case .downloading:
                    ThreadFileWait(symbol: ThreadFileKind.symbol(file?.name ?? "")).transition(.opacity)
                case .failed:
                    ThreadFileFailed(symbol: ThreadFileKind.symbol(file?.name ?? "")) { _ = ThreadFileShelf.shared.retry(index, m) }
                        .accessibilityIdentifier("iphone-thread.preview.failed").transition(.opacity)
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .animation(reduceMotion ? nil : PhoneFrameMotion.swap, value: shown)
        }
        .background(PhoneGround.grouped.ignoresSafeArea())
        .toolbar(.hidden)
        .accessibilityIdentifier("iphone-thread.preview.page")
        .task(id: index) { ThreadFileShelf.shared.ask(index, m) }   // the page up by any road asks once; a tap asked already (ask is idempotent)
    }

    @ViewBuilder
    private func viewer(_ path: String) -> some View {
        #if os(iOS)
        ThreadQuickLook(url: URL(fileURLWithPath: path)).accessibilityIdentifier("iphone-thread.preview.viewer")
        #else
        Color.clear.accessibilityIdentifier("iphone-thread.preview.viewer")
        #endif
    }
}

/// The wait (design A1 state 2): the file's kind sign and "Downloading…" with the system's small activity mark beside it. The file's name
/// is the page's title alone (the lead's correction 1: drawn twice before). Nothing else moves.
struct ThreadFileWait: View {
    let symbol: String

    var body: some View {
        VStack(spacing: WhooshSpacing.s6) {
            Image(systemName: symbol).font(.system(size: PhoneMetrics.roundButton)).foregroundStyle(WhooshPalette.tertiaryLabel)
                .padding(.bottom, WhooshSpacing.s8).accessibilityHidden(true)
            HStack(spacing: WhooshSpacing.s6) {
                ProgressView().controlSize(.small)
                Text(ThreadPhoneWords.downloading).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)
            }
        }
        .padding(.horizontal, WhooshSpacing.s32)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("iphone-thread.preview.downloading")
    }
}

/// The failure (design A1 state 4): the kind sign, the one catalogue sentence and Try again, in the form of the phone's empty pages
/// (InboxPhone/InboxPhoneParts.swift PhoneEmpty, its sign, line and key) without a title: the file's name is the page's title alone.
struct ThreadFileFailed: View {
    let symbol: String
    let retry: () -> Void

    var body: some View {
        VStack(spacing: WhooshSpacing.s6) {
            Image(systemName: symbol).font(.system(size: PhoneMetrics.roundButton)).foregroundStyle(WhooshPalette.tertiaryLabel)
                .padding(.bottom, WhooshSpacing.s8).accessibilityHidden(true)
            Text(ThreadPhoneWords.downloadFailed).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel).multilineTextAlignment(.center)
            Button(action: retry) {
                Text(ThreadPhoneWords.tryAgain).phoneText(PhoneType.callout, emphasized: true).foregroundStyle(WhooshPalette.onAccent)
                    .padding(.horizontal, WhooshSpacing.s16).frame(minHeight: PhoneMetrics.roundButton)
                    .background(RoundedRectangle(cornerRadius: PhoneMetrics.cardRadius / 2, style: .continuous).fill(WhooshPalette.filledControl))
            }
            .buttonStyle(PressStyle()).padding(.top, WhooshSpacing.s12).whooshAx("iphone-thread.preview.retry")
        }
        .padding(.horizontal, WhooshSpacing.s32)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}

/// How many texts on the page of one file draw the file's name now (the socket's `name_drawn`, correction 1): every text of the page that
/// draws the name carries this modifier; the source case IP-openmail-src/file-name-drawn-once reads that no other text draws it.
@MainActor
enum ThreadPreviewDrawn {
    static var names: [String: Int] = [:]
}

struct ThreadPreviewNameDrawn: ViewModifier {
    let name: String
    func body(content: Content) -> some View {
        content
            .onAppear { ThreadPreviewDrawn.names[name, default: 0] += 1 }
            .onDisappear { ThreadPreviewDrawn.names[name, default: 1] -= 1 }
    }
}

#if os(iOS)
/// The system's Quick Look viewer for one local file, embedded in the page (no second presentation, no stack).
struct ThreadQuickLook: UIViewControllerRepresentable {
    let url: URL

    func makeCoordinator() -> Source { Source(url: url) }
    func makeUIViewController(context: Context) -> QLPreviewController {
        let c = QLPreviewController()
        c.dataSource = context.coordinator
        return c
    }
    func updateUIViewController(_ c: QLPreviewController, context: Context) {
        if context.coordinator.url != url { context.coordinator.url = url; c.reloadData() }
    }

    final class Source: NSObject, QLPreviewControllerDataSource {
        var url: URL
        init(url: URL) { self.url = url }
        func numberOfPreviewItems(in controller: QLPreviewController) -> Int { 1 }
        func previewController(_ controller: QLPreviewController, previewItemAt index: Int) -> any QLPreviewItem { url as NSURL }
    }
}
#endif
