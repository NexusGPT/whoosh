import SwiftUI

/// Screen 43: what the long press on Send opens. Send now, tomorrow morning, next week, a time of the owner's choice. The note under them names the undo window (the ledger's UNDO_SEND_DEFAULT_S) and where to change it.
struct ComposerPhoneSendSheet: View {
    let send: ComposerPhoneSend
    @Bindable private var cm = ComposerModel.shared
    private let m = AppModel.shared
    /// The earliest time the date line takes, fixed when the sheet is drawn (a bound that moves with every redraw makes the picker write back).
    @State private var floor = Date()

    var body: some View {
        VStack(spacing: 0) {
            Text(Words.text("Send")).phoneText(PhoneType.sheetTitle).foregroundStyle(WhooshPalette.label)
                .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, PhoneMetrics.gutter + WhooshSpacing.s4)
                .padding(.top, PhoneMetrics.cardTitleTop).padding(.bottom, WhooshSpacing.s8).accessibilityAddTraits(.isHeader).reportsSheetHeight()
            ScrollView {
                VStack(spacing: 0) {
                    row("arrow.up", Words.text("Send now"), "", ComposerPhoneIds.sendNow, line: false) { _ = send.now(m) }
                    if let l = ComposerPhoneSend.laterToday() {                          // the Mac's first line
                        row("clock", Words.text(l.title), l.when.map { ComposerPhoneSend.ahead($0) } ?? "", ComposerPhoneIds.sendTime(ComposerPhoneSend.laterTodayId)) { _ = send.later(ComposerPhoneSend.laterTodayId, m) }
                            .opacity(l.refusal == nil ? 1 : 0.5)
                        if let why = cm.dateRefusal, !cm.datePicking {
                            Text(why).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.warning)
                                .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, PhoneMetrics.gutter + WhooshSpacing.s14)
                        }
                    }
                    ForEach(ComposerPhoneSend.times()) { t in
                        row(t.id == 0 ? "clock" : "calendar", t.title, t.clock, ComposerPhoneIds.sendTime(t.id)) { _ = send.later(t.id, m) }
                    }
                    row("calendar", ComposerWords.pickDate, "", ComposerPhoneIds.sendPick) { _ = send.pick() }
                    if cm.datePicking { pickLine }
                    Text(Words.text("The undo window is %@ seconds. Change it in Settings, General.", WhooshConstants.UNDO_SEND_DEFAULT_S))
                        .phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel)
                        .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, PhoneMetrics.gutter + WhooshSpacing.s14).padding(.top, WhooshSpacing.s8)
                }
                .reportsSheetHeight()
            }
        }
        .background(Color.clear)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier(ComposerPhoneIds.sendOptions)
    }

    private func row(_ symbol: String, _ word: String, _ detail: String, _ id: String, line: Bool = true, _ act: @escaping () -> Void) -> some View {
        Button(action: { PhoneTouchRecord.acted(); act() }) {
            HStack(spacing: WhooshSpacing.s14) {
                Image(systemName: symbol).font(.system(size: PhoneMetrics.composerSheetGlyph, weight: PhoneMetrics.groupSignWeight)).foregroundStyle(WhooshPalette.secondaryLabel)
                    .frame(width: WhooshSpacing.s24)
                Text(word).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label)
                Spacer(minLength: 0)
                if !detail.isEmpty { Text(detail).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel) }
            }
            .padding(.horizontal, PhoneMetrics.gutter + WhooshSpacing.s6).frame(minHeight: PhoneMetrics.composerSheetRow).contentShape(Rectangle())
        }
        .buttonStyle(.plain).accessibilityIdentifier(id)
        .overlay(alignment: .top) {      // the drawing's `.sr+.sr`: a line between the entries
            if line { Rectangle().fill(WhooshPalette.separator).frame(height: WhooshMetrics.separator) }      // `.sr+.sr` spans the sheet
        }
    }

    /// The date line under "Pick a date…": the system's picker, its button, and a refusal in a sentence.
    private var pickLine: some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s8) {
            HStack {
                DatePicker("", selection: $cm.dateChosen, in: floor..., displayedComponents: [.date, .hourAndMinute]).labelsHidden()
                Spacer(minLength: 0)
                Button { PhoneTouchRecord.acted(); _ = send.confirmPick(m) } label: {
                    Text(ComposerWords.schedule).phoneText(PhoneType.subhead, emphasized: true).foregroundStyle(WhooshPalette.accent)
                        .padding(.horizontal, WhooshSpacing.s14).frame(minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
                }
                .buttonStyle(.plain).accessibilityIdentifier(ComposerPhoneIds.sendPickConfirm)
            }
            if let refusal = cm.dateRefusal {
                Text(refusal).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.warning)
            }
        }
        .padding(.horizontal, PhoneMetrics.gutter + WhooshSpacing.s6)
    }
}
