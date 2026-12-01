import SwiftUI

/// The Snooze sheet (screen 30), opened by a short left swipe (or whichever slot the owner gave Snooze): a title and one line per time,
/// then "Pick a date…", which opens a calendar in place (the Mac's two-step popover). A line runs the act at once: the row leaves, the
/// capsule says "Snoozed". Every line carries the id of its act (`iphone-swipe-row.snooze.<line>`).
/// The ids a use of the sheet gives its controls. The swipe row's are `.swipes`; the open mail passes its own, so its doors keep their ids.
struct SnoozeSheetIds: Sendable {
    let root: String         // the sheet
    let prefix: String       // before a line's id
    let later: String        // the id the first line takes after the prefix
    let pick: String         // "Pick a date…"
    let confirm: String      // the picker's Snooze

    static let swipes = SnoozeSheetIds(root: "iphone-swipe-row.snooze", prefix: "iphone-swipe-row.snooze.", later: "later-today",
                                       pick: "iphone-swipe-row.snooze.pick", confirm: "iphone-swipe-row.snooze.pick.confirm")

    func line(_ id: String) -> String { prefix + (id == "later-today" ? later : id) }
}

/// ONE Snooze sheet for the whole phone (the swipe's and the open mail's): the Mac's choices (TimeInWords), the times as 24-hour clocks.
/// `onPick` is what a chosen time does; nil means the swipe's own path (the inbox's act on the mail the sheet is open for).
struct SnoozeSheetPhone: View {
    private let request = SnoozeRequest.shared
    private let choices = SnoozeChoice.all(now: Date())
    var ids: SnoozeSheetIds = .swipes
    var onPick: ((SnoozeWhen) -> Void)?
    @Environment(\.displayScale) private var displayScale
    /// The parts' own heights, measured (never typed): the quick lines, everything else that scrolls (title, "Pick a date…", the calendar), the pinned foot (the main button and its room) and the room the
    /// sheet's visible box gives. The sheet is as tall as its parts, no taller, and when the room is short the calendar keeps its place and the quick lines fold away.
    @State private var linesH: CGFloat = 0
    @State private var titleH: CGFloat = 0
    @State private var pickH: CGFloat = 0
    private var restH: CGFloat { titleH + pickH }
    @State private var footH: CGFloat = 0
    @State private var room: CGFloat = 0
    private var folded: Bool { request.picking && room > 0 && linesH > 0 && linesH + restH + footH > room }
    private var height: CGFloat { restH > 0 ? (folded ? 0 : linesH) + restH + footH : 0 }

    private func run(_ when: SnoozeWhen) {
        if let onPick { onPick(when) } else { request.pick(when, in: AppModel.shared) }
    }

    /// The lines sit in a scroll view that starts at its top: the handle is outside it, the title is the first thing in it, and when the calendar opens
    /// the sheet grows to its content (a height detent) or, past the screen, scrolls: a line never moves under the handle.
    var body: some View {
        ScrollView {
            VStack(spacing: 0) {
                Text(Words.text("Snooze until")).phoneText(SwipeMetrics.sheetTitle).foregroundStyle(WhooshPalette.label)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.horizontal, SwipeMetrics.sheetSide).padding(.top, WhooshSpacing.s24).padding(.bottom, WhooshSpacing.s8)
                    .onGeometryChange(for: CGFloat.self, of: { $0.size.height }) { titleH = $0 }
                    .whooshAx(ids.root + ".title")
                if !folded {
                    VStack(spacing: 0) { ForEach(choices) { c in line(c); rule } }
                        .onGeometryChange(for: CGFloat.self, of: { $0.size.height }) { if $0 > 0 { linesH = $0 } }
                }
                VStack(spacing: 0) {
                    pickRow
                    if request.picking { calendar }
                }
                .onGeometryChange(for: CGFloat.self, of: { $0.size.height }) { pickH = $0 }
            }
            .frame(maxWidth: .infinity, alignment: .top)
        }
        .scrollBounceBehavior(.basedOnSize)
        // The main button is PINNED at the sheet's foot, above the home line (the safe area), outside the scroll: it is whole and visible whatever the room, and the part above it scrolls.
        .safeAreaInset(edge: .bottom, spacing: 0) { if request.picking { foot } }
        .onGeometryChange(for: CGFloat.self, of: { $0.size.height }) { room = $0 }
        .background(PhoneGround.grouped.ignoresSafeArea())      // the drawing's grouped grey inside (kit.css `--sheetbg`); the sheet's container stays the system's
        .whooshAx(ids.root)
        .onAppear { if onPick != nil { request.prepare() } }
        .presentationDetents(height > 0 ? [.height(height), .large] : [.medium, .large])
        .presentationDragIndicator(.visible)
    }

    /// The hairline under a line (drawing 30: one under each line), the Mac's separator token.
    private var rule: some View {
        Rectangle().fill(WhooshPalette.separator).frame(height: 1 / displayScale)      // across the sheet's full width
    }

    private func line(_ c: SnoozeChoice) -> some View {
        Button { guard PhoneLinePress.allowed() else { return }; run(c.when) } label: {
            HStack(spacing: WhooshSpacing.s14) {
                Image(systemName: c.symbol).font(.system(size: PhoneType.body.size, weight: PhoneMetrics.groupSignWeight)).foregroundStyle(WhooshPalette.secondaryLabel).frame(width: PhoneMetrics.tick)   // the frame's one sign weight (medium; compiles with root/frame PhoneGroupMetrics.swift)
                Text(c.title).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label)
                Spacer(minLength: WhooshSpacing.s8)
                Text(c.time).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel)      // `.sr em`: 15, grey
            }
            .padding(.horizontal, SwipeMetrics.sheetSide).frame(height: SwipeMetrics.sheetRow).contentShape(Rectangle())
        }
        .buttonStyle(PressStyle())
        .whooshAx(ids.line(c.id))
    }

    private var pickRow: some View {
        Button { request.picking.toggle() } label: {
            HStack(spacing: WhooshSpacing.s14) {
                Image(systemName: "calendar").font(.system(size: PhoneType.body.size, weight: PhoneMetrics.groupSignWeight)).foregroundStyle(WhooshPalette.secondaryLabel).frame(width: PhoneMetrics.tick)
                Text(Words.text("Pick a date…")).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label)
                Spacer(minLength: WhooshSpacing.s8)
            }
            .padding(.horizontal, SwipeMetrics.sheetSide).frame(height: SwipeMetrics.sheetRow).contentShape(Rectangle())
        }
        .buttonStyle(PressStyle())
        .whooshAx(ids.pick)
    }

    private var calendar: some View {
        @Bindable var model = request
        return DatePicker("", selection: $model.date, in: Date()..., displayedComponents: [.date, .hourAndMinute])
            .datePickerStyle(.graphical).labelsHidden()
            .environment(\.locale, PhoneTime.locale)      // 24-hour like every time here: the Mac's clock is en_GB HH:mm (TimeInWords.swift:51
            .padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s8)
    }

    /// The picker's main button, pinned (see body): its own room above and below, the grouped grey behind it so the scrolling part passes under it cleanly.
    private var foot: some View {
        Button { run(.at(atMs: SnoozeChoice.ms(request.date))) } label: {
            Text(Words.text("Snooze")).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.onAccent)
                .frame(maxWidth: .infinity).frame(height: PhoneMetrics.barButton)
                .background(WhooshPalette.selection, in: Capsule())
        }
        .buttonStyle(PressStyle()).padding(.horizontal, PhoneMetrics.gutter)
        .padding(.top, WhooshSpacing.s8).padding(.bottom, WhooshSpacing.s16)
        .frame(maxWidth: .infinity)
        .background(PhoneGround.grouped)
        .onGeometryChange(for: CGFloat.self, of: { $0.size.height }) { footH = $0 }
        .whooshAx(ids.confirm)
    }
}
