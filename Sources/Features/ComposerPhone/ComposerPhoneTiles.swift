import SwiftUI

/// The files on the draft, one tile each (screen 71): the file's own name, its size, a remove key. Drawn from the model's tiles, as the Mac's strip is.
struct ComposerPhoneTiles: View {
    @Bindable var model: ComposerModel

    var body: some View {
        if !model.attachments.isEmpty {
            VStack(spacing: WhooshSpacing.s8) {
                ForEach(Array(model.attachments.enumerated()), id: \.element.id) { i, a in tile(i, a) }
            }
            .padding(.horizontal, PhoneMetrics.gutter).padding(.top, WhooshSpacing.s8)
        }
    }

    /// The size the tile draws: the app's own words with digits ("2 kB", "0 KB" never "Zero KB", AttachmentSize), and nothing for a file of 0 bytes (a size the core does not know yet).
    static func sizeWords(_ a: ComposerModel.Attachment) -> String {
        guard a.sizeBytes > 0 else { return "" }
        let size = AttachmentSize.words(Int64(a.sizeBytes))
        guard let u = a.url, ComposerRichMail.isPicture(u) else { return size }
        return Words.text("Picture") + " · " + size      // the kind before the size (drawing 71)
    }

    private func tile(_ i: Int, _ a: ComposerModel.Attachment) -> some View {
        HStack(spacing: WhooshSpacing.s12) {
            ComposerPhoneTileLead(attachment: a)
            VStack(alignment: .leading, spacing: 0) {
                Text(a.name).phoneText(PhoneType.tileName).foregroundStyle(WhooshPalette.label).lineLimit(1)
                if !Self.sizeWords(a).isEmpty { Text(Self.sizeWords(a)).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel) }
            }
            Spacer(minLength: 0)
            Button { PhoneTouchRecord.acted(); model.removeAttachment(a) } label: {
                Image(systemName: "xmark").font(.system(size: PhoneType.footnote.size, weight: .semibold)).foregroundStyle(WhooshPalette.tertiaryLabel)
                    .frame(width: PhoneMetrics.roundButton, height: PhoneMetrics.roundButton).contentShape(Rectangle())
            }
            .buttonStyle(.plain).disabled(PhoneTouchRecord.shut("composer-sending", model.isCounting))
            .accessibilityLabel(Words.text("Remove %@", a.name)).accessibilityIdentifier(ComposerPhoneIds.tileRemove(i))
        }
        .padding(.leading, PhoneMetrics.gutter).padding(.vertical, WhooshSpacing.s4)
        .background(PhoneGround.trackFill, in: RoundedRectangle(cornerRadius: PhoneMetrics.tileRadius + WhooshSpacing.s2, style: .continuous))      // the drawn tile: the chip fill, radius 16 (`.tiles div`)
        .accessibilityElement(children: .contain).accessibilityIdentifier(ComposerPhoneIds.tile(i))
    }
}
