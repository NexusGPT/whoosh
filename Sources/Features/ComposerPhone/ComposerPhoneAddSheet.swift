import SwiftUI

/// Screen 42: the Add sheet. Four tiles; a tile for a door that needs a permission shows its card first (what the app uses it for, then
/// "Allow" and "Not now"), and only "Allow" asks (ComposerPhoneAdd). Paper ground, the system's grabber, tiles in the quiet fill.
struct ComposerPhoneAddSheet: View {
    let add: ComposerPhoneAdd

    var body: some View {
        VStack(spacing: 0) {
            Text(Words.text("Add")).phoneText(PhoneType.sheetTitle).foregroundStyle(WhooshPalette.label)
                .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, PhoneMetrics.gutter + WhooshSpacing.s4)
                .padding(.top, PhoneMetrics.cardTitleTop).padding(.bottom, WhooshSpacing.s8).accessibilityAddTraits(.isHeader).reportsSheetHeight()
            Group { if let door = add.cardDoor { ComposerPhonePermission(add: add, door: door) } else { tiles } }.reportsSheetHeight()
            Spacer(minLength: 0)
        }
        .background(Color.clear)
        .onAppear { add.cardDoor = add.door }                       // the card follows the door once the sheet is on screen
        .onChange(of: add.door) { _, d in add.cardDoor = d }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier(ComposerPhoneIds.add)
    }

    /// One tile: the door it opens, its sign, its word and its ax id (the same id as its act).
    private struct Tile: Identifiable {
        let door: ComposerPhoneAdd.Door
        let symbol: String
        let word: String
        let axId: String
        var id: String { axId }
    }

    private var tiles: some View {
        let doors = [
            Tile(door: .camera, symbol: "camera", word: Words.text("Take a photo"), axId: ComposerPhoneIds.addCamera),
            Tile(door: .library, symbol: "photo.on.rectangle", word: Words.text("Photo library"), axId: ComposerPhoneIds.addLibrary),
            Tile(door: .scan, symbol: "doc.viewfinder", word: Words.text("Scan a paper"), axId: ComposerPhoneIds.addScan),
            Tile(door: .files, symbol: "folder", word: Words.text("Files"), axId: ComposerPhoneIds.addFiles),
        ]
        let columns = [GridItem(.flexible(), spacing: WhooshSpacing.s10), GridItem(.flexible())]
        return LazyVGrid(columns: columns, spacing: WhooshSpacing.s10) {
            ForEach(doors) { tile in
                Button { _ = add.choose(tile.door) } label: {
                    VStack(alignment: .leading, spacing: WhooshSpacing.s10) {
                        Image(systemName: tile.symbol).font(.system(size: PhoneMetrics.composerTileGlyph, weight: PhoneMetrics.groupSignWeight)).foregroundStyle(WhooshPalette.accent)
                            .frame(height: PhoneMetrics.composerTileSignBox, alignment: .leading)      // kit.css `.tiles svg{width:26px;height:26px}`: the sign stands in a 26 box (the tile 83 tall, the word 60 under its top)
                        Text(tile.word).phoneText(PhoneType.tileWord).foregroundStyle(WhooshPalette.label)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading).padding(WhooshSpacing.s14)
                    .background(RoundedRectangle(cornerRadius: PhoneMetrics.tileRadius + WhooshSpacing.s2, style: .continuous).fill(PhoneGround.trackFill))
                    .contentShape(Rectangle())
                }
                .buttonStyle(PressStyle()).accessibilityIdentifier(tile.axId)
            }
        }
        .padding(.horizontal, PhoneMetrics.gutter + WhooshSpacing.s2)
    }
}

/// The card one door shows before it asks: its sign, its name, one sentence of what it is for, the one control that asks, and "Not now".
struct ComposerPhonePermission: View {
    let add: ComposerPhoneAdd
    let door: ComposerPhoneAdd.Door

    private var symbol: String { door == .scan ? "doc.viewfinder" : "camera" }
    private var title: String { door == .scan ? Words.text("Scan a paper") : Words.text("Take a photo") }
    private var why: String { Words.text("Whoosh uses the camera only to take a photo or scan a paper for this message.") }
    private var allow: String { Words.text("Allow the camera") }

    var body: some View {
        VStack(alignment: .leading, spacing: WhooshSpacing.s12) {
            Image(systemName: symbol).font(.system(size: PhoneMetrics.tileGlyph, weight: .regular)).foregroundStyle(WhooshPalette.accent)
            Text(title).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.label)
            Text(why).phoneText(PhoneType.subhead).foregroundStyle(WhooshPalette.secondaryLabel).fixedSize(horizontal: false, vertical: true)
            Button { _ = add.allow() } label: {
                Text(allow).phoneText(PhoneType.headline).foregroundStyle(WhooshPalette.onAccent)
                    .frame(maxWidth: .infinity, minHeight: PhoneMetrics.barButton)
                    .background(Capsule().fill(WhooshPalette.accent)).contentShape(Capsule())
            }
            .buttonStyle(PressStyle()).accessibilityIdentifier(ComposerPhoneIds.permissionAllow)
            Button { PhoneTouchRecord.acted(); _ = add.later() } label: {
                Text(Words.text("Not now")).phoneText(PhoneType.body).foregroundStyle(WhooshPalette.label)
                    .frame(maxWidth: .infinity, minHeight: PhoneMetrics.roundButton).contentShape(Rectangle())
            }
            .buttonStyle(.plain).accessibilityIdentifier(ComposerPhoneIds.permissionLater)
        }
        .padding(.horizontal, PhoneMetrics.gutter + WhooshSpacing.s4)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier(ComposerPhoneIds.permission)
    }
}
