import Observation
import SwiftUI

/// What the frame drew last, for the socket (`rows iphone-frame.state`, PhoneFrameFeature). Written by the frame when the space, the edge or the
/// screen's keys change; nothing reads it to lay anything out. The stored state stands here (an observed class keeps its stored variables in
/// its body); its keys' boxes are kept by PhoneFrameStateKeys.swift, its reply card and heads by PhoneFrameStateCover.swift, the only writers of
/// the storage those files name.
@MainActor @Observable
final class PhoneFrameState {
    static let shared = PhoneFrameState()
    var context = PhoneFrameContext()
    /// The space's place on the device, in global points (the rig crops its pictures to it), and the scale it is drawn at (below 1 only when a
    /// rig space is larger than the device it runs on: it is scaled to fit, never cropped).
    var origin: CGPoint = .zero
    var scale: CGFloat = 1
    var systemEdge: HorizontalEdge?
    /// The app's own box beside the column, in global points (red 1, F2: the check reads that it ends where the column starts).
    var content: CGRect = .zero

    private init() {}

    func update(_ context: PhoneFrameContext, origin: CGPoint, scale: CGFloat, systemEdge: HorizontalEdge?) {
        guard PhoneFrameLoop.pass("update", Double(context.space.width), Double(context.space.height), Double(scale), Double(origin.y)) else { return }   // N5: the frame's one door (PhoneFrameLoop)
        if self.context.arrangement != context.arrangement { PhoneFrameLoop.release() }   // N5: a change of arrangement frees a held writer
        var moved = false   // W1.1: one change told per call, whatever of the four moved
        if self.context != context { self.context = context; moved = true }
        if self.origin != origin { self.origin = origin; moved = true }
        if self.scale != scale { self.scale = scale; moved = true }
        if self.systemEdge != systemEdge { self.systemEdge = systemEdge; moved = true }
        if moved { PhoneFrameLoop.changed("update") }
    }

    func setContent(_ frame: CGRect) { guard PhoneFrameLoop.pass("setContent", frame) else { return }; if content != frame { content = frame; PhoneFrameLoop.changed("setContent") } }

    /// duo-panes (A4, M1): a space set live over a test copy's socket (`layout space <w>x<h>`, PhoneLayoutVerb), as the Duo's opening and
    /// closing change it; it replaces the launch's `--layout-space` until `layout space launch`. Never set in a build without the socket.
    var liveSpace: CGSize?

    /// The field's phrase: the width it is drawn at and the width it needs (red 2.1).
    var fieldTextDrawn: CGFloat = 0
    var fieldTextIdeal: CGFloat = 0
    func setFieldText(drawn: CGFloat) { guard PhoneFrameLoop.pass("setFieldText.drawn", drawn) else { return }; if fieldTextDrawn != drawn { fieldTextDrawn = drawn; PhoneFrameLoop.changed("setFieldText.drawn") } }
    /// `own`: the column layer's box in global points (it reaches the screen's edge), for the axis case.
    var column: CGRect = .zero
    func setColumn(_ frame: CGRect) { guard PhoneFrameLoop.pass("setColumn", frame) else { return }; if column != frame { column = frame; PhoneFrameLoop.changed("setColumn") } }
    /// The region the column's keys are laid in (its box less what the frame's foot bar keeps as safe area): the bottom the room under the
    /// keys is read from (the lead's pair hinge-x5: Snooze 10 higher opened, read from the layer's bottom).
    var columnInner: CGRect = .zero
    func setColumnInner(_ frame: CGRect) { guard PhoneFrameLoop.pass("setColumnInner", frame) else { return }; if columnInner != frame { columnInner = frame; PhoneFrameLoop.changed("setColumnInner") } }
    /// The paper ground under the foot, in global points (red 3.1: served by the state row, not by `measure`).
    var ground: CGRect = .zero
    func setGround(_ frame: CGRect) { guard PhoneFrameLoop.pass("setGround", frame) else { return }; if ground != frame { ground = frame; PhoneFrameLoop.changed("setGround") } }
    /// The SAFE box the frame's outermost clear layer reads (global points): on the device it ends on the safe lines and shrinks with the
    /// keyboard, whatever it ignores (dev-0fcaafead, the upright half fold). Served apart as `safe_*`; never the screen.
    var safeBox: CGRect = .zero
    func setSafeBox(_ frame: CGRect) { guard PhoneFrameLoop.pass("setSafeBox", frame) else { return }; if safeBox != frame { safeBox = frame; PhoneFrameLoop.changed("setSafeBox") } }
    /// THE SCREEN, one box: the app's window in global points (origin 0, the home area included, the keyboard never taken from it), else the
    /// safe box (the Mac). Served as `screen_x/y/w/h` and `screen_bottom`; the fold's axis and the column's top read it.
    var screen: CGRect { PhoneKeyboardWatch.window ?? safeBox }
    func setFieldText(ideal: CGFloat) { guard PhoneFrameLoop.pass("setFieldText.ideal", ideal) else { return }; if fieldTextIdeal != ideal { fieldTextIdeal = ideal; PhoneFrameLoop.changed("setFieldText.ideal") } }
    /// The ids of the top keys the inbox draws now (PhoneTopButtons), empty when they are not drawn (red 5: never twice on the closed Duo).
    var topKeys: [String] = []; @ObservationIgnored private var topKeysOwner = ""; func ownTopKeys(_ ids: [String], by owner: String) { topKeysOwner = owner; setTopKeys(ids) }; func dropTopKeys(by owner: String) { if topKeysOwner == owner, !topKeys.isEmpty { setTopKeys([]) } }   // SC2c: owned by the top that wrote them; a leaving top clears only its own, once
    func setTopKeys(_ ids: [String]) { guard PhoneFrameLoop.pass("setTopKeys", Double(ids.count), 0, 0, 0) else { return }; if topKeys != ids { topKeys = ids; PhoneFrameLoop.changed("setTopKeys") } }
    /// The surface whose top line draws its parent link now (PhoneTopLine; the foot keeps its own Back key); and the surface whose top line
    /// has a parent but no way-out key in its set (a fault, served as `top_back_fault`: the back is then the router's own Back, never missing).
    /// The typing foot field (PhoneFootFindField): its surface, whether it holds the keyboard (the FocusState) and the screen's "finding" flag at
    /// that moment, served as `find_focus` / `find_flag`, so a phone run says which of the two stayed true after a sheet.
    var findFocus: (surface: String, focus: Bool, flag: Bool)?
    func setFindFocus(_ surface: String, focus: Bool, flag: Bool) { guard PhoneFrameLoop.pass("setFindFocus", focus ? 1 : 0, flag ? 1 : 0, 0, 0) else { return }; if findFocus.map({ $0.surface != surface || $0.focus != focus || $0.flag != flag }) ?? true { findFocus = (surface, focus, flag); PhoneFrameLoop.changed("setFindFocus") } }   // W2.1: an equal report writes nothing
    /// The typing field's box in global points (20 Nov, the search `offers` picture: the field drawn under the keyboard), served as `find_field_*`.
    var findField: CGRect = .zero
    var columnCard: CGRect = .zero   // a part's column card as drawn (global), served `column_card` (M8's wheel card)
    /// The keyboard's top edge in global points, from its own notice (PhoneKeyboardWatch); 0 until a keyboard frame was seen.
    /// The foot bar's own box (global points), before the lift. 20 Nov (lead; K20 red 4 of 4, the keyboard pass did not cure): the page is not
    /// always offered the space above the keyboard, so the raised field lifts itself by what the bar's bottom stands below the keyboard's top. When
    /// the system HAS shortened the page, the bar's bottom is at the keyboard's top already and the lift is 0: the two never add up.
    @ObservationIgnored private var footBoxStore: CGRect = .zero
    var footBox: CGRect {
        get { access(keyPath: \.footBox); return footBoxStore }
        set { withMutation(keyPath: \.footBox) { footBoxStore = newValue } }
    }
    /// N3.2 (c): the foot's box as last laid; a move under half a point on every side is kept without telling a reader (no pass is asked again).
    static func halfMoved(_ a: CGRect, _ b: CGRect) -> Bool {
        abs(a.minX - b.minX) >= 0.5 || abs(a.minY - b.minY) >= 0.5 || abs(a.maxX - b.maxX) >= 0.5 || abs(a.maxY - b.maxY) >= 0.5
    }
    /// Each drawn frame key's own box (global points), by id, from the key itself (PhoneFrameKeyButton): a check reads the COLUMN's keys here,
    /// never by `measure` of an id another view may also carry (the reply's own tool row on the closed Duo, 20:38 run). Served as `key_frames`.
    /// Per drawn INSTANCE (the lead's pair hinge-x6: the closed column's Back read [10, 576, 56, 60], a phone foot bar's box for the same id
    /// drawn for one frame of the hinge's change and never cleared for the column's): an instance that goes takes only its own box away, and
    /// the box served is the last written of the instances still drawn.
    var keyFrames: [String: CGRect] = [:]
    var keyBoxes: [String: [(instance: Int, box: CGRect, arrangement: String)]] = [:]
    /// Each key's LAST DRAWN box (global points, as FrameProbe serves), kept after the key goes: the send wave starts at the Send key the page
    /// had when it sent, the page already gone at the outbox's change (the lead, films q2: every stack form's run started at the stage's
    /// corner). Served for the reply's Send as `kept_send_key`.
    /// Kept PER ARRANGEMENT, and never from a key the keyboard carries away (the lead, wave-w4 on 2da45e552: the closed Duo's wave started at the
    /// opened Duo's box; the phone's kept the box the key had while the keyboard carried the tools line down after the send, 60 below the press).
    /// A report made while the keyboard goes down (its notice's duration) is not kept; the box served is the present arrangement's, inside the
    /// present screen.
    /// W2.2 (unit W2): read only by functions (keptKey, keptKeyAt: the send wave's start at its capture, the state row), never by a view's body:
    /// a store that asks no reader, so its date is still refreshed at every report as before.
    @ObservationIgnored var keptBoxes: [String: [String: (box: CGRect, at: Date)]] = [:]
    /// Until when the keyboard goes down (its notice's duration, PhoneKeyboardWatch).
    /// W2.2: read only by `keep` (PhoneFrameStateKeys.swift), never by a view's body: a store that asks no reader.
    @ObservationIgnored var keyboardMovesUntil = Date.distantPast
    /// THE BOX AT THE PRESS (the lead, wave-w5 on 678b98069: no box on either Duo, the phone's 44 to 60 low): a frame key's press takes its
    /// drawn box as it stands (the column's on the closed Duo), and that box is the kept one for PRESS_HELD seconds, whatever moves after.
    var pressedBoxes: [String: (box: CGRect, at: Date, arrangement: String)] = [:]
    /// Each drawn sign's own box (PhoneSign.phoneSignBox), by its key's id. Served as `sign_frames` and `field_sign_frames`.
    var signFrames: [String: CGRect] = [:]
    /// Each drawing's own sign box by id (instance, box); `signFrames[id]` serves the last drawing still on screen.
    @ObservationIgnored var signBoxes: [String: [(instance: Int, box: CGRect)]] = [:]   // kept by keepSign (PhoneFrameStateKeys.swift)
    func setSignFrame(_ id: String, _ box: CGRect?, instance: Int) {
        guard PhoneFrameLoop.pass("setSignFrame", Double(box?.minX ?? -1), Double(box?.minY ?? -1), Double(box?.width ?? -1), Double(instance)), !(PhonePanes.holds(nil, nil) && PhonePanes.holds("sign|\(id)|\(instance)", { self.setSignFrame(id, box, instance: instance) })) else { return }   // N5: the frame's one door (PhoneFrameLoop); D1a: held while the drag moves a pane, replayed once at its rest
        if keepSign(id, box, instance: instance) { PhoneFrameLoop.changed("setSignFrame") }   // W1.1 (signBoxes is not observed); the rule: keepSign
    }
    /// The reply field the reader touched, in global points (the open mail's foot field, the opened Duo's reply card): where the reply's card
    /// starts and ends (PhoneStackCover). Served as `reply_source_*`.
    var replySource: CGRect = .zero
    func setReplySource(_ frame: CGRect) { guard PhoneFrameLoop.pass("setReplySource", frame) else { return }; if replySource != frame { replySource = frame; PhoneFrameLoop.changed("setReplySource") } }
    /// The reply's card is moving (opening from the field or closing back into it): the frame's foot is not drawn, the card stands in its place
    /// (PhoneStackCover). Served as `cover_closing` (the closing half) and `cover_moving`.
    var coverClosing = false
    func setCoverClosing(_ on: Bool) { guard PhoneFrameLoop.pass("setCoverClosing", on) else { return }; if coverClosing != on { coverClosing = on; PhoneFrameLoop.changed("setCoverClosing") } }
    var coverMoving = false
    /// TEST COPIES ONLY (PhoneSideStandIn's `iphone-root.test.cover-hold.<n>`): the reply's card held at this progress, so a check reads a
    /// moment of the opening; nil in every other launch.
    var coverHeld: CGFloat?
    func setCoverMoving(_ on: Bool) { guard PhoneFrameLoop.pass("setCoverMoving", on) else { return }; if coverMoving != on { coverMoving = on; PhoneFrameLoop.changed("setCoverMoving") } }
    /// The reply's card as drawn (global points): served `cover_card_y`, `cover_card_h`; at rest it reaches the keyboard's top.
    var coverCard: CGRect = .zero
    func setCoverCard(_ box: CGRect) {
        guard PhoneFrameLoop.pass("setCoverCard", box) else { return }   // N5: the frame's one door (PhoneFrameLoop)
        if coverCard != box { coverCard = box; PhoneFrameLoop.changed("setCoverCard") }
        handFoot()
    }
    /// The bar's keys pass to the cover's screen at the first frame where the card stands over the foot AND its content is drawn (the lead, film
    /// q14 of 4a234dd77: the card's shell stood at the field's place, empty, three pictures before its content): until then the mail's foot is
    /// drawn, over the shell, at its place. Latched; reset when a cover opens or closes.
    func handFoot() {
        guard !footHanded, coverCoversFoot, coverContentDrawn else { return }
        footHanded = true
        PhoneFootTrace.event("keys-handed")
    }
    /// The reply's card has stood over the foot with its content drawn since it opened (PhoneFrameKeys.footSurface; the foot hidden while it moves).
    var footHanded = false
    /// The card's content has had its first drawn frame (its opacity above 0, PhoneCoverMove) since the cover opened. Served `cover_content_drawn`.
    var coverContentDrawn = false
    func setCoverContentDrawn() {
        guard !coverContentDrawn else { return }
        coverContentDrawn = true
        PhoneFootTrace.event("content-drawn")
        handFoot()
    }
    /// The reply's cards drawn now (served `cover_cards`, 1 while a reply is open, never 2) and the time from the press to the card's first
    /// frame (served `cover_first_ms`; the lead, films q4: 170 to 200 ms).
    var coverCards = 0
    var coverFirstMs: Double = 0
    var coverOpenedAt: Date?
    /// The field's words where the field draws them, and the words (global points): the words the card carries to the page's first line.
    var replyWords: CGRect = .zero
    var replyWordsText = ""
    /// The reply page's first line of words (its placeholder), where the page draws it (global points; the reply part's `phoneReplyBodyWords`).
    var replyBodyWords: CGRect = .zero
    func setReplyBodyWords(_ frame: CGRect) { guard PhoneFrameLoop.pass("setReplyBodyWords", frame) else { return }; if replyBodyWords != frame { replyBodyWords = frame; PhoneFrameLoop.changed("setReplyBodyWords") } }
    /// The stack's top page as laid out: its own width (DU3: the stand-in's pushed page against the real Duo's). Served as `page_x`, `page_w`.
    var page: CGRect = .zero
    func setPage(_ frame: CGRect) { guard PhoneFrameLoop.pass("setPage", frame) else { return }; if page != frame { page = frame; PhoneFrameLoop.changed("setPage") } }
    /// The head that APPEARED last among those still drawn (PhoneTitleLine, per drawing: the reply's own head over the mail's under it; the
    /// lead, 21 Nov: a pane head read 19 for 22 from another drawing's write): its block, its title's box (global points), the title's size.
    /// Served as `head_*`.
    // one variable per line: this class is observed, and the observation macro refuses several variables in one declaration (the lead,
    // 21 Nov: the compile of a708a34c7 stopped here with 48 error lines)
    var headBlock: CGRect = .zero
    var headTitle: CGRect = .zero
    var headSize: CGFloat = 0
    var heads: [(instance: Int, block: CGRect, title: CGRect, size: CGFloat, surface: String?)] = []
    /// Each column key's line: the form drawn (PhoneColumnLine: one, two, tight-one, tight-two, wrap) and its width in points. Served as
    /// `word_forms` and `word_w`, in the order of `keys`.
    var wordForms: [String: String] = [:]
    var wordWidths: [String: CGFloat] = [:]
    func setWordForm(_ id: String, _ form: String) { guard PhoneFrameLoop.pass("setWordForm", 0, 0, 0, 0) else { return }; if wordForms[id] != form { wordForms[id] = form; PhoneFrameLoop.changed("setWordForm") } }
    func setWordWidth(_ id: String, _ w: CGFloat) { guard PhoneFrameLoop.pass("setWordWidth", w) else { return }; if wordWidths[id] != w { wordWidths[id] = w; PhoneFrameLoop.changed("setWordWidth") } }
    func setFootBox(_ frame: CGRect) {
        guard PhoneFrameLoop.pass("setFootBox", frame) else { return }   // N5: the frame's one door (PhoneFrameLoop)
        guard footBoxStore != frame else { return }
        guard Self.halfMoved(footBoxStore, frame) else { footBoxStore = frame; return }   // N3.2 (c): under half a point, no reader asked again
        footBox = frame; Self.footBoxWritten(frame); PhoneFrameLoop.changed("setFootBox")   // W1.1: the observed write (the store alone above is not)
    }
    /// N3.5: the bottom edge of the foot bar's host (global points), measured on a view of no height outside everything the lift pads or
    /// moves (PhoneOwnFoot); the lift's one measured input. Written on a move of half a point or more.
    var footHost: CGFloat = 0
    func setFootHost(_ y: CGFloat) { guard PhoneFrameLoop.pass("setFootHost", y) else { return }; if abs(footHost - y) >= 0.5 { footHost = y; PhoneFrameLoop.changed("setFootHost") } }
    /// N3.5: how often the lift's inputs changed (FootFacts.now() against the last, `foot_lift_inputs`) and how often the foot's body took new
    /// facts (`foot_seen_takes`), since launch; `footLiftLast` the inputs last seen.
    static var footLiftInputs = 0
    static var footSeenTakes = 0
    static var footLiftLast = FootFacts()
    /// N3.3 (unit N3): the foot's box writes since launch and the last two boxes written (global points), served as `foot_box_writes` and
    /// `foot_box_last`; `footHiddenFocused`: the foot's passes that hid a row whose field held the focus, served `foot_hidden_focused`.
    static var footBoxWrites = 0
    static var footBoxLast: [CGRect] = []
    static var footHiddenFocused = 0
    static func footBoxWritten(_ frame: CGRect) { footBoxWrites &+= 1; footBoxLast = Array((footBoxLast + [frame]).suffix(2)); footBoxMaxH = max(footBoxMaxH, frame.height) }
    /// N6.3 (unit N6): the highest foot box written since launch (`foot_box_max_h`, beside `device_h`); how many times the screen's bound cut the
    /// lift (`foot_lift_bounded`, one per new lift it cut) and the lift it last cut.
    static var footBoxMaxH: CGFloat = 0
    static var footLiftBounded = 0
    static var footLiftCutLast: CGFloat = 0
    /// The root's one stack (PhoneSideStack): its box (global points) and how many times a stack was BUILT (its first appearance). Served as
    /// `stack_x`, `stack_y`, `stack_w`, `stack_h` and `stack_builds`: a change of arrangement must move the box and never count a build.
    var stackBox: CGRect = .zero
    var stackBuilds = 0
    func setStackBox(_ frame: CGRect) { guard PhoneFrameLoop.pass("setStackBox", frame) else { return }; if stackBox != frame { stackBox = frame; PhoneFrameLoop.changed("setStackBox") } }
    func stackBuilt() { stackBuilds += 1 }
    /// The opening's veil over the stack's half is on (PhoneSideStack): served as `stack_veiled`, for the closed Duo's stale mail (Job 2).
    var stackVeiled = false
    func setStackVeiled(_ on: Bool) { guard PhoneFrameLoop.pass("setStackVeiled", on) else { return }; if stackVeiled != on { stackVeiled = on; PhoneFrameLoop.changed("setStackVeiled") } }
    /// The closed Duo's foot row where it is DRAWN (PhoneOwnFoot: the row stands in its holder's background, 30 from the screen's bottom, so the
    /// holder `footBox` is 4 above it on the device). Zero where no such row is drawn.
    var footDrawn: CGRect = .zero
    func setFootDrawn(_ frame: CGRect) { guard PhoneFrameLoop.pass("setFootDrawn", frame) else { return }; if footDrawn != frame { footDrawn = frame; PhoneFrameLoop.changed("setFootDrawn") } }
    /// THE FOOT'S TOP for what stands above it (the column's last key, the undo capsule): the drawn row where one is drawn, else the foot's box
    /// (the phone's bar, an opened Duo pane's foot, which draw where they stand). The lift keeps reading `footBox`, the box before any lift.
    var footTop: CGRect { footDrawn.height > 0 ? footDrawn : footBox }
    /// THE room an undo capsule keeps above the bottom of a screen ending at `screenBottom` (global points), on every arrangement (lead, 20 Nov:
    /// "after any act that can be undone, the capsule shows on every arrangement"): above the frame's foot box (the phone's foot bar, the closed
    /// Duo's field under its column, an opened Duo pane's foot) plus drawing 15's 12; 0 when no foot stands under the screen. The closed Duo's
    /// capsule was drawn under its field: the inbox kept no room when the column held the keys, though the field still stands at the foot.
    var footLift: CGFloat { keyboardHeight > 0 && footBox.maxY > keyboardTop ? footBox.maxY - keyboardTop : 0 }
    var keyboardTop: CGFloat = 0
    var keyboardHeight: CGFloat = 0
    /// The column draws its keys' words (false: the word-drop rule took them, PhoneColumnLine.swift). Served as `column_words`.
    var columnWords = true
    func setColumnWords(_ on: Bool) { guard PhoneFrameLoop.pass("setColumnWords", on) else { return }; if columnWords != on { columnWords = on; PhoneFrameLoop.changed("setColumnWords") } }
    /// The column's items that did not fit whole and are not drawn (PhoneColumnItem.fit), by id. Served as `column_overflow` and `column_fits`.
    var columnOverflow: [String] = []
    func setColumnOverflow(_ ids: [String]) { guard PhoneFrameLoop.pass("setColumnOverflow", Double(ids.count), 0, 0, 0) else { return }; if columnOverflow != ids { columnOverflow = ids; PhoneFrameLoop.changed("setColumnOverflow") } }
    var deviceHeight: CGFloat = 0
    func setFindField(_ frame: CGRect) { guard PhoneFrameLoop.pass("setFindField", frame) else { return }; if findField != frame { findField = frame; PhoneFrameLoop.changed("setFindField") } }
    var topBack: String?
    var topBackFault: String?
}
