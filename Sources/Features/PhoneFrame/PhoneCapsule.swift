import SwiftUI

/// The capsule above the bar, look S1 (frame recipe; drawn frame 15 "After an act", kit `.undo`): a DARK capsule in the label ink (`.s1 .undo`
/// background `--ink`; light in dark, as drawn), its words in the ground's ink on ONE line ("Marked done · Marie Lefèvre": the verb and the
/// whole sender, or the verb alone when the name does not fit; never a name cut with dots), "Undo" in the same ink, emphasized, and a RING at
/// the right end that empties over the undo window (UNDO_SEND_DEFAULT_S, no number shown on the phone, SPEC A112b); the capsule leaves when
/// the ring is empty. A refusal in words takes the same capsule. Opaque, with a shadow: the list under it never shows through, so no part
/// lays paper under it.
/// `sheet`: a part's sheet that draws the capsule itself (the new message keeps its sheet open over the undo window, as the Mac's composer
/// does; the lead, 20 Nov: one look, this capsule): the caller's id stem names it (`<sheet>`, `<sheet>.button`, `<sheet>.failure`); it names no
/// pane (PhonePanes is the frame host's), and it shows at once (the sheet is up: no stack push to wait for). Such a source is drawn by its
/// sheet OR registered with the frame (PhoneRegistry.setUndoSource), never both: both is a conflict, and framelook FL98 reads it. nil: the
/// frame's own host (PhoneUndoHost), `iphone-frame.undo`.
struct PhoneCapsule: View {
    let source: any PhoneUndoSource
    var sheet: String? = nil
    @Environment(\.colorScheme) private var scheme
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.phonePane) private var pane   // the half it stands in, on an arrangement of panes (PhonePanes)
    /// The capsule's ids: the frame's own (`iphone-frame.undo`, `.button`, `.ok`, `.failure`, `.done`), or the sheet's stem in their place.
    /// The frame registers the clicks of its own (PhoneFrameFeature, with the same acts: PhoneCapsule.undoAct / okAct); a sheet's part
    /// registers its stem's (lead, 20 Nov: the view that draws a control registers its click, running the button's own closure).
    private var stem: String { sheet ?? "iphone-frame.undo" }
    /// Shown only once the page under it has arrived (the film a5: the capsule stood at full size over a page still sliding).
    @State private var arrived = false

    var body: some View {
        Group {
            if let f = source.undoFailure {
                HStack(spacing: WhooshSpacing.s8) {
                    Circle().fill(WhooshPalette.warning).frame(width: WhooshMetrics.unreadDot, height: WhooshMetrics.unreadDot)
                    Text(f).lineLimit(1).truncationMode(.tail)
                    Spacer(minLength: 0)
                    Button(Words.text("OK"), action: Self.okAct(source)).buttonStyle(.plain).phoneText(PhoneType.subhead, emphasized: true)
                        .accessibilityIdentifier(stem + ".ok")
                }
                .accessibilityIdentifier(stem + ".failure")
            } else if let u = source.undoNote {
                HStack(spacing: WhooshSpacing.s10) {
                    // one line, never a cut name (lead, 20 Nov: "Either the whole name fits or the capsule says the act only"): the verb and
                    // the whole sender when they fit, else the verb alone; each form at its own whole width, so neither is cut with dots
                    if let sentence = u.sentence {   // the source's whole sentence (the Mac's words): one line, ended with dots only if it cannot fit
                        Text(sentence).lineLimit(1).truncationMode(.tail)
                    } else {
                    ViewThatFits(in: .horizontal) {
                        (Text(u.verb) + Text(" · \(u.sender)")).lineLimit(1).fixedSize()
                        Text(u.verb).lineLimit(1).fixedSize()
                    }
                    }
                    Spacer(minLength: 0)
                    Button(action: Self.undoAct(source)) {
                        Text(Words.text("Undo")).phoneText(PhoneType.subhead, emphasized: true).fixedSize()
                            .foregroundStyle(PhoneCapsule.undoInk)
                            .frame(minHeight: PhoneMetrics.undoHeight).contentShape(Rectangle())
                    }
                    .buttonStyle(PressStyle()).accessibilityIdentifier(stem + ".button")
                    PhoneUndoRing(at: u.at, seconds: u.seconds)
                }
                .task(id: u.at) {
                    let w = UndoCountdown(startedAt: u.at, seconds: u.seconds)
                    try? await Task.sleep(for: .seconds(w.remaining(at: Date())))
                    if source.undoNote == u { source.expireUndoNote() }
                }
            } else if let done = source.undoDone {
                // THE FINISHED FORM (lead, 20 Nov): the same capsule once the window has ended, so the eye sees one object change state:
                // the source's sentence, the Mac's own done sign where the ring stood (ComposerMac SentCapsule: checkmark.circle.fill), no
                // button; it leaves with the capsule (its host's leaving motion; none under Reduce Motion)
                HStack(spacing: WhooshSpacing.s10) {
                    Text(done).lineLimit(1).truncationMode(.tail)
                    Spacer(minLength: 0)
                    Image(systemName: "checkmark.circle.fill").font(.system(size: PhoneMetrics.undoRing)).foregroundStyle(Self.undoInk)
                        .frame(width: PhoneMetrics.undoRing, height: PhoneMetrics.undoRing)
                }
                .accessibilityIdentifier(stem + ".done")
            }
        }
        .phoneText(PhoneType.subhead)
        .foregroundStyle(WhooshPalette.background)
        // kit `.undo{left:64px;right:64px;height:46px;border-radius:23px;padding:0 10px 0 18px;box-shadow:0 10px 28px rgba(0,0,0,.28)}`, then the
        // later rule `.undo{left:44px;right:44px}` that wins: as wide as its place less 44 each side (314 on the phone, wider in the opened Duo's
        // list pane; the pair 115: built 273 at 64), 18 before the words, the shadow 10 down and 28 wide
        // in the window scrim's ink (30 %, the token nearest the drawn 28 %)
        .padding(.leading, PhoneMetrics.undoPadLeading).padding(.trailing, WhooshSpacing.s10)
        .frame(maxWidth: .infinity).frame(height: PhoneMetrics.undoHeight)
        .background(Capsule().fill(WhooshPalette.label))
        .shadow(color: WhooshPalette.windowScrim.color(scheme), radius: swiftUIShadowRadius(cssBlur: PhoneMetrics.undoShadowBlur), y: WhooshSpacing.s10)
        .accessibilityElement(children: .contain)
        .whooshAx(stem)
        .phoneUndoSides()
        // the lead's design of 17:5x: the capsule comes when the page has arrived (what is left of the stack's push since its last hand), then
        // rises UNDO_RISE_PX with a fade in MOTION_MAX_MS; it never stands over a page still moving. Reduce Motion: a fade, no rise.
        .opacity(arrived ? 1 : 0)
        .offset(y: arrived || reduceMotion ? 0 : WhooshMotion.undoRise)
        .allowsHitTesting(PhoneTouchRecord.open("undo-arriving", arrived))
        .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { if sheet == nil { PhoneCapsuleTrace.drawn($0) } }
        .onChange(of: arrived, initial: true) { _, a in if sheet == nil { PhoneCapsuleTrace.risen(a || reduceMotion ? 0 : WhooshMotion.undoRise) } }
        .onAppear {
            let wait = sheet != nil ? 0 : max(0, PhoneFrameMotion.pushSeconds - PhoneStackPace.shared.sinceHandMs / 1000)
            // M3 (the lead, footmotion on c9fd49eb4: the capsule stood at 0.950 s, the page settled at 1.155 s): the push's own time is the
            // floor; past it, the capsule waits for the stack's transition to END, however long a loaded machine makes it
            if sheet == nil { PhoneCapsuleTrace.reset(); PhoneCapsuleTrace.shown(true) }   // what let the capsule in, served on `rows iphone-frame.undo` (PhoneCapsuleTrace)
            DispatchQueue.main.asyncAfter(deadline: .now() + wait) {
                if sheet == nil { PhoneCapsuleTrace.step("settling") }
                PhoneStackSettle.after { how in withAnimation(PhoneFrameMotion.swap) { arrived = true }; if sheet == nil { PhoneCapsuleTrace.arrive(how) } }
            }
            if sheet == nil {
                PhonePanes.shared.setCapsule(pane)
            } else if PhoneRegistry.undoSources.contains(where: { $0 === source }) {
                PhoneRegistry.conflicts.append("undo source drawn by a sheet and the frame")
            }
        }
        .onDisappear { if sheet == nil { PhoneCapsuleTrace.shown(false) }; if sheet == nil, PhonePanes.shared.capsulePane == pane { PhonePanes.shared.setCapsule(nil) } }
    }
}

extension PhoneCapsule {
    /// "Undo": the capsule's ink in light (`.s1 .undo b`, white), the accent in dark (`.s1.dark .undo b`, on the light capsule). Composed from the
    /// two tokens' own values, no colour typed.
    static let undoInk = ThemeColor(light: WhooshPalette.background.light, dark: WhooshPalette.accent.dark)

    /// The capsule's two acts, ONE closure each for the finger (its buttons) and for the socket's click of the same id (the frame's
    /// PhoneFrameFeature for `iphone-frame.undo.button` / `.ok`; a sheet's part for its stem's): a driven click takes the finger's path.
    static func undoAct(_ source: any PhoneUndoSource) -> () -> Void { { source.undoLastAct() } }
    static func okAct(_ source: any PhoneUndoSource) -> () -> Void { { PhoneTouchRecord.acted(); source.clearUndoFailure() } }
}

/// The undo window's ring (drawn `.undo .ring`, 26): full when the undo starts, empty when its window closes, clockwise from the top like the
/// Mac's drain (Components/UndoBarView), on a faint track of the same ink. It runs only while the capsule is up (a TimelineView inside it),
/// so nothing ticks at rest.
struct PhoneUndoRing: View {
    /// When the undo window started and how long it is (the note's `at` and `seconds`).
    let at: Date
    var seconds: Int = WhooshConstants.UNDO_SEND_DEFAULT_S
    /// The window has closed: the timeline stops (the lead's stack read at rest, 23 Nov: two of the frame's timelines ticked 30 times a second
    /// with nothing moving). Set by the task below at the window's end; a drawn ring past its end is empty, so nothing is lost.
    @State private var ended = false

    var body: some View {
        TimelineView(.animation(minimumInterval: 1.0 / 30, paused: ended)) { ctx in
            let _ = PhoneTimelineTicks.tick()
            ZStack {
                // `.undo .ring`: the band from 8.5 to 13 (the mask's hole of 8.5 in the 26 disc), the part left drawn as a conic share with plain
                // ends; drawn INSIDE the 26 box (a stroke centred on the edge reached 15.25 and read as a thin outer ring, the pair 115)
                Circle().strokeBorder(WhooshPalette.background.opacity(PhoneMetrics.undoRingTrack), lineWidth: PhoneMetrics.undoRingLine)
                Circle().inset(by: PhoneMetrics.undoRingLine / 2).trim(from: 0, to: Self.fraction(startedAt: at, seconds: seconds, at: ctx.date)).rotation(.degrees(-90))
                    .stroke(WhooshPalette.background, style: StrokeStyle(lineWidth: PhoneMetrics.undoRingLine, lineCap: .butt))
            }
            .frame(width: PhoneMetrics.undoRing, height: PhoneMetrics.undoRing)
        }
        .task(id: at) {
            ended = false
            let left = at.addingTimeInterval(TimeInterval(seconds)).timeIntervalSinceNow
            if left > 0 { try? await Task.sleep(for: .seconds(left)) }
            if !Task.isCancelled { ended = true }
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }

    /// The share of the ring still drawn: 1 at the start, 0 when the window has closed. The socket reads this same function
    /// (`rows iphone-frame.undo`, PhoneFrameFeature), so the probe and the drawing cannot disagree.
    static func fraction(startedAt: Date, seconds: Int = WhooshConstants.UNDO_SEND_DEFAULT_S, at now: Date) -> Double {
        UndoCountdown(startedAt: startedAt, seconds: seconds).fraction(at: now)
    }
}

/// The capsule's drawn sizes (kit `.undo`: 46 tall; `.ring` 26, a ring of 26 - 2 x 8.5 = 9 / 2 wide, track at 18 %), beside the frame's metrics.
extension PhoneMetrics {
    static let undoHeight: CGFloat = 46
    static let undoSide: CGFloat = 44   // kit.css's later `.undo{left:44px;right:44px}`, which wins over the first rule's 64
    static let undoPadLeading: CGFloat = 18
    static let undoShadowBlur: CGFloat = 28
    static let undoRing: CGFloat = 26
    static let undoRingLine: CGFloat = 4.5
    static let undoRingTrack = 0.18
}

extension View {
    /// The sides of any `.undo` capsule (kit.css's later `.undo{left:44px;right:44px}`): the capsule as wide as the space it is given, less 44
    /// each side; never a typed width. Used AFTER the capsule's ground: `.frame(maxWidth: .infinity, ...)`, then the glass or fill, then this.
    /// The frame's capsule draws itself so; the other parts' capsules (the reply's, the composer's, the open mail's) call it in place of
    /// `.frame(width: PhoneMetrics.undoWidth ...)`.
    func phoneUndoSides() -> some View {
        padding(.horizontal, PhoneMetrics.undoSide)
    }
}
