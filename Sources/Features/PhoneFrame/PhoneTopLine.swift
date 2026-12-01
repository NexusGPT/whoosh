import SwiftUI

/// The top line's drawn sizes (looks.css `.top{height:44px;padding:0 14px 0 16px}`, `.tl{gap:2px}`, `.ic{width:28px;height:28px}`,
/// `.ic svg{width:23px;height:23px}`, `.lk{font-size:16px}`), beside the frame's other metrics.
extension PhoneMetrics {
    static let topLine: CGFloat = 44
    static let topChevron: CGFloat = 23          // `.ic svg`: the drawn sign's box
    static let topSignBox: CGFloat = 28          // `.ic`: the box the sign is centred in (the word starts 16 + 28 + 2 = 46 from the edge)
    static let topLead: CGFloat = sideAir        // `.top{padding-left:16px}`: the first word or sign box from the screen's edge
    static let topTrail: CGFloat = sideAir       // `.top{padding-right:16px}` (E2.1, 28 Nov, was 14)
}

/// The screens' titles (frame recipe point 4; the registry the lead approved on 19 Nov): one entry per screen, filled once by the screen's part
/// in its own registration, giving the same word the screen's title draws, from the catalogue (read through Words.text when drawn). The top
/// line reads it for the PARENT'S name on a pushed screen. A second entry for one surface is kept out and named in PhoneRegistry.conflicts.
@MainActor
enum PhoneTitles {
    private static var titles: [String: @MainActor () -> String] = [:]

    /// `title` answers the catalogue key (or the data word, an account's name) the screen's title draws now.
    static func add(surface: String, title: @escaping @MainActor () -> String) {
        guard titles[surface] == nil else { PhoneRegistry.conflicts.append("title " + surface); return }
        titles[surface] = title
    }

    static func title(for surface: String) -> String? {
        PhoneRegistry.registerAll()
        return titles[surface]?()
    }

    static var surfaces: [String] { PhoneRegistry.registerAll(); return titles.keys.sorted() }

    /// The screen under THE SCREEN THE LINE IS DRAWN IN (its item's token, set by the stack's destination), by its surface word (a page stands for
    /// its owner screen). NIL when that screen is the first on the stack (it stands on the root, Mailboxes) or the line is not in a stack
    /// destination: a first-level screen (Labels, Contacts, Notes, Settings, frames 16, 17, 44, 49, 51, 52) draws no parent link; its Back is the
    /// foot's (recipe point 4, corrected by the lead on 20 Nov 01:3x). 20 Nov (the fifth run, contacts): the line used to read the TOP of the whole
    /// path, so the People list UNDER a person's page drew a parent link too, with the same id (`iphone-people.top.back`) as the page's own link;
    /// the socket's click then found the covered one ("nothing to click"). Each line now reads its own place.
    static func parentSurface(of token: Int?, in items: [PhoneStackItem]) -> String? {
        guard let token, let i = items.firstIndex(where: { $0.token == token }), i > 0 else { return nil }
        let below = PhoneStackPace.names([items[i - 1]])[0]
        return below.hasSuffix(".page") ? String(below.dropLast(".page".count)) : below
    }
}

/// The token of the stack item a view is drawn in (PhoneStackDestination sets it), so a screen's top line knows its own place on the path.
private struct PhoneStackTokenKey: EnvironmentKey {
    static let defaultValue: Int? = nil
}

extension EnvironmentValues {
    var phoneStackToken: Int? {
        get { self[PhoneStackTokenKey.self] }
        set { self[PhoneStackTokenKey.self] = newValue }
    }
    /// False for a screen the one stack keeps UNDER its top (the inbox under the open mail in two panes): such a screen draws no sheet or
    /// overlay of its own, so a sheet is drawn once, by the copy on top or the pane beside it (16:2x run: the label sheet drawn twice). True
    /// everywhere else (the default): a screen outside the stack (the list pane) and the stack's top.
    var phoneOnTop: Bool {
        get { self[PhoneOnTopKey.self] }
        set { self[PhoneOnTopKey.self] = newValue }
    }
}

private struct PhoneOnTopKey: EnvironmentKey {
    static let defaultValue = true
}

/// One act of the top line ("Edit", "Save", "Done", "Select", "VIPs only", "Versions" at the right; "Edit", "Cancel", "Done" at the left): a word in
/// the accent, pressable by its id.
struct PhoneTopAct: Identifiable {
    let id: String
    let word: String
    /// The screen's COMMITTING act ("Done" on drawing 52, "Save" on 60: g4.mjs:19 and :27, `<span class="lk" style="font-weight:600">`): its
    /// word semibold (the callout's emphasis). Every other act ("Edit", "Cancel") stays regular, the default.
    var emphasized = false
    let action: @MainActor () -> Void
}

/// The top line's quiet note at the right, in the second ink ("Sorted by ...", "Draft kept", "1 of 23", "5 files"), with its own id. `live`: the
/// note says a state that is happening now ("Listening" while dictating, drawn frame 36 in `--red`, weight 600): drawn in the Mac's danger red
/// (WhooshSystemHue.danger, the drawing's --red), emphasized. Default false: the quiet note.
struct PhoneTopNote {
    let id: String
    let words: String
    var live = false
}

/// A screen's top line, look S1 (`.top`, 44 tall; recipe point 4 as corrected on 20 Nov 01:3x). The LEFT holds one of: the screen's left act
/// as an accent word (`left`: "Edit", "Cancel", "Done"), which WINS whenever it is given (lead, 20 Nov: frames 27, 33 to 36); else a chevron (23,
/// the accent) and the PARENT'S NAME in the accent (`.tl .ic .lk`), only when the screen under it is not the stack's root, a tap being the same
/// act as the foot's Back key (the screen's way-out key); else nothing. `top_back` and `top_back_fault` follow the drawn link. The
/// RIGHT holds the screen's acts as accent words and its quiet note in the second ink (`note`). No glass capsule at the top of any screen. The
/// foot keeps its own Back key in every case: the two are one act (17 drawn frames show both).
/// A second-level screen whose key set gives no way-out (nil on a phone, or no way-out slot) still gets its top back: the router's own Back,
/// and the state row names the fault (`top_back_fault`), so the missing key is never silent (contacts helper's trap, 20 Nov).
struct PhoneTopLine: View {
    let surface: String
    var left: PhoneTopAct?
    var acts: [PhoneTopAct] = []
    var note: PhoneTopNote?
    @Environment(\.phoneStackToken) private var stackToken
    @Environment(\.phoneFrame) private var frame
    private let pace = PhoneStackPace.shared

    var body: some View {
        let _ = PhoneBodies.ran(.topline)   // unit R2.2: this body's runs in the turn
        HStack(spacing: WhooshSpacing.s2) {
            if let left {
                word(left)   // a given left act WINS: no parent link beside it (frames 27, 33 to 36: "Done", "Cancel" on a deeper screen)
            } else if let parent = PhoneTitles.parentSurface(of: stackToken, in: pace.path([])) {
                let way = Self.back(surface)
                PhoneTopBack(words: PhoneTitles.title(for: parent).map { Words.text($0) }, id: surface + ".top.back",
                             action: way ?? { PhoneRouter.shared.send(.back) })
                // no way-out key in the set is a fault the state row names
                .onAppear { PhoneFrameState.shared.setTopBack(surface, fault: way == nil) }
                .onDisappear { if PhoneFrameState.shared.topBack == surface { PhoneFrameState.shared.setTopBack(nil, fault: false) } }
            }
            Spacer(minLength: WhooshSpacing.s8)
            // the right group, drawn `.tr` (index.html:35 `.tr,.tl{display:flex;align-items:center;gap:10px}`, then `.tl{gap:2px}` for the left only):
            // the note and each act 10 apart (frame 36: "Listening" then "Done")
            HStack(spacing: WhooshSpacing.s10) {
                if let note {
                    Text(Words.text(note.words)).phoneText(PhoneType.subhead, emphasized: note.live)
                        .foregroundStyle(note.live ? AnyShapeStyle(WhooshSystemHue.danger) : AnyShapeStyle(WhooshPalette.secondaryLabel))
                        .lineLimit(1).whooshAx(note.id)
                }
                ForEach(acts) { act in word(act) }
            }
        }
        .padding(.leading, PhoneMetrics.topLead).padding(.trailing, PhoneMetrics.topTrail)   // `.top{padding:0 14px 0 16px}` (Edit was at 8.5)
        .frame(height: PhoneMetrics.topLine)
        .offset(y: PhoneHead.topKeyDrop(frame))   // E2.7: on the Duo, the word's box from DUO_TOP_KEY_INK_PT; nothing under it moves
    }

    /// An act as an accent word (left or right).
    private func word(_ act: PhoneTopAct) -> some View {
        Button(action: act.action) {
            Text(Words.text(act.word)).phoneText(PhoneType.callout, emphasized: act.emphasized).foregroundStyle(WhooshPalette.accent)
                .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
        }
        .buttonStyle(PressStyle())
        .whooshAx(act.id)
    }

    /// The foot's Back key of this screen (its way-out key), so the two backs are one act.
    static func back(_ surface: String) -> (@MainActor () -> Void)? {
        PhoneFrameKeys.keys(for: surface)?.keys(in: .wayOut).first?.action
    }
}

/// THE top back link, as k.mjs `backTop` draws it (`<span class="ic">${I.back}</span><span class="lk">${label}</span>`) under looks.css
/// `.top{padding:0 14px 0 16px}`, `.tl{gap:2px}`, `.ic{width:28px;height:28px;display:inline-grid;place-items:center;color:var(--accent)}`,
/// `.ic svg{width:23px;height:23px}`, `.lk{color:var(--accent);font-size:16px}`: the board's own thin chevron (k.mjs:9 `back`, stroke 1.7 of
/// 24), 23 in its 28 box, then the words 2 after it, in the accent. A screen with its own top line (the open mail's "‹ All inboxes" with its
/// place and arrows) draws THIS link at `PhoneMetrics.topLead` from its edge, so every back link has one place and one weight (pair 049,
/// 20 Nov: the open mail's link drawn 14 to the left with the system's heavier chevron). The line's leading padding is the caller's.
struct PhoneTopBack: View {
    let words: String?
    let id: String
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: WhooshSpacing.s2) {
                PhoneDrawnSign(name: PhoneSigns.back, size: PhoneMetrics.topChevron).frame(width: PhoneMetrics.topSignBox, height: PhoneMetrics.topSignBox)
                if let words { Text(words).phoneText(PhoneType.callout).lineLimit(1) }
            }
            .foregroundStyle(WhooshPalette.accent)
            .frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
        }
        .buttonStyle(PressStyle())
        .whooshAx(id)
    }
}
