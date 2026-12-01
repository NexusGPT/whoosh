import SwiftUI

/// The drawn diagrams of steps 4 and 5 (g0.mjs frames 4 and 5; brand.css `.node`, `.pv`). Dotted rings in the aurora's second colour
/// (`--au2`, FirstStartLook.aurora), the sample's tint inside (`--sampletint`), every word from the catalogue.

/// Step 4's node: the sign inside a dotted ring, its caption on a small card under the ring (brand.css `.node`).
struct WelcomeNode: View {
    let id: String
    let symbol: String
    let title: String
    let under: String

    var body: some View {
        VStack(spacing: WhooshSpacing.s8) {
            Image(systemName: symbol).font(.system(size: WelcomeMetrics.nodeSign)).foregroundStyle(WhooshPalette.label)
                .frame(width: WelcomeMetrics.nodeRing, height: WelcomeMetrics.nodeRing)
                .background(Circle().fill(WhooshPalette.background))   // brand.css:95 `.node i{background:var(--ground)}`
                .overlay(Circle().strokeBorder(WelcomeRingStyle.ink, style: WelcomeRingStyle.line))
            VStack(spacing: 0) {
                Text(title).phoneText(WelcomeMetrics.nodeTitle, emphasized: true).foregroundStyle(WhooshPalette.label).sceneBox("word:" + id + " title")
                Text(under).phoneText(WelcomeMetrics.nodeUnder).foregroundStyle(WhooshPalette.secondaryLabel).sceneBox("word:" + id + " under")
            }
            .multilineTextAlignment(.center)
            .padding(.horizontal, WhooshSpacing.s10).padding(.vertical, WhooshSpacing.s4)
            // brand.css:95 `.node span{background:var(--ground)}`, :48 `box-shadow:0 0 0 .5px`: a white card with its hairline, seen on the stage
            .background(RoundedRectangle(cornerRadius: WelcomeMetrics.nodeCaptionRadius, style: .continuous).fill(WhooshPalette.background))
            .overlay(RoundedRectangle(cornerRadius: WelcomeMetrics.nodeCaptionRadius, style: .continuous).strokeBorder(WhooshPalette.separator, lineWidth: WelcomeMetrics.keyLine))
            .sceneBox("ground:" + id)
        }
        .frame(maxWidth: .infinity)
        .accessibilityElement(children: .combine).whooshAx(id)
    }
}

/// The diagrams' dotted line: round dots in the aurora's second colour.
enum WelcomeRingStyle {
    static var ink: ThemeColor { FirstStartLook.aurora[1] }
    static var link: ThemeColor { FirstStartLook.aurora[2] }
    static let line = StrokeStyle(lineWidth: WelcomeMetrics.dotLine, lineCap: .round, dash: [0, WelcomeMetrics.dotGap])
}

/// A straight line across its box's middle: the diagrams' dotted links and bases (stroked with WelcomeRingStyle.line).
struct WelcomeDotLine: Shape {
    func path(in r: CGRect) -> Path {
        var p = Path()
        p.move(to: CGPoint(x: r.minX, y: r.midY)); p.addLine(to: CGPoint(x: r.maxX, y: r.midY))
        return p
    }
}

/// Step 5's diagram (brand.css `.pv`): "This iPhone" as one dotted frame holding your mail and the index, its name under it; with a paired
/// Mac, a lock on a dotted link and the Mac's frame holding the model; under both, the two optional parts, each "off". Without a paired Mac
/// the diagram names no Mac.
struct WelcomePrivacyDiagram: View {
    let mac: Bool
    @Environment(\.welcomeSceneDrop) private var drop

    var body: some View {
        VStack(spacing: WelcomeMetrics.diagramGap) {
            HStack(alignment: .center, spacing: WhooshSpacing.s6) {
                device(WelcomePhoneWords.thisIPhone, phone: true, id: "iphone-welcome.privacy.iphone") {
                    item("envelope", FirstStartWords.artMail)
                    item("magnifyingglass", FirstStartWords.artIndex)
                }
                if mac {
                    // brand.css:143 `.plink{width:34px}`, `.plink::before{left:-6px;right:-6px;top:50%;border-top:2.5px dotted var(--au3)}`,
                    // `.plink svg{width:17px;background:var(--stage);padding:4px;border-radius:50%}`: the lock ON the dotted line joining the boxes
                    Image(systemName: "lock").font(.system(size: WelcomeMetrics.linkSign)).foregroundStyle(WhooshPalette.secondaryLabel).padding(WhooshSpacing.s4)
                        .background(Circle().fill(FirstStartLook.stage))
                        .frame(width: WelcomeMetrics.linkWidth, height: WelcomeMetrics.linkWidth)
                        .background {
                            WelcomeDotLine().stroke(WelcomeRingStyle.link, style: WelcomeRingStyle.line).frame(height: WelcomeMetrics.dotLine)
                                .padding(.horizontal, -WelcomeMetrics.linkOverhang)
                        }
                    device(WelcomePhoneWords.yourMac, phone: false, id: "iphone-welcome.privacy.mac") {
                        item("sparkles", FirstStartWords.artModel)
                    }
                }
            }
            // the device names hang under their boxes into the gap above the chips (`.pdev>b{position:absolute}`); with the chips gone for room
            // the layout keeps their room, so a name is never under the diagram's ground nor past the scene's foot (device run bed0025be)
            .padding(.bottom, drop >= 1 ? max(WelcomeMetrics.phoneNameBottom, WelcomeMetrics.macNameBottom) : 0)
            // the two chips side by side, or one under the other when the width cannot hold both WHOLE (lead, 23 Nov: "Relais push désact…")
            ViewThatFits(in: .horizontal) {
                HStack(spacing: WhooshSpacing.s10) { pill("key", FirstStartWords.jevKey, id: "key"); pill("iphone", FirstStartWords.pushRelay, id: "relay") }
                VStack(spacing: WhooshSpacing.s8) { pill("key", FirstStartWords.jevKey, id: "key"); pill("iphone", FirstStartWords.pushRelay, id: "relay") }
            }
            .accessibilityElement(children: .contain).whooshAx("iphone-welcome.privacy.off")
            // the chips leave first on a short room (the card's rows name both parts); the devices then leave whole (absentAllowed)
            .scenePart(1, "chips", extra: WelcomeMetrics.diagramGap - WelcomeMetrics.scenePartGap)
        }
        .frame(maxWidth: .infinity)
    }

    /// brand.css:137-141 `.pdev{border-radius:26px;padding:24px 10px 12px;width:152px}` with its notch (`.pdev .isl2{top:9px;width:38px;height:8px;
    /// background:var(--chip)}`); `.pdev.mac{border-radius:14px;padding:14px 10px;width:160px}` on its dotted base (`.pdev .base{left:-14px;
    /// right:-14px;bottom:-11px}`), its name lower (`.pdev.mac>b{bottom:-36px}` against `-27px`)
    private func device<C: View>(_ name: String, phone: Bool, id: String, @ViewBuilder _ content: () -> C) -> some View {
        let radius = phone ? WelcomeMetrics.deviceRadius : WelcomeMetrics.macRadius
        return VStack(spacing: WhooshSpacing.s8) {
            VStack(alignment: .leading, spacing: WhooshSpacing.s8) { content() }
                .padding(.horizontal, WhooshSpacing.s10).padding(.top, phone ? WhooshSpacing.s24 : WelcomeMetrics.macPadY)
                .padding(.bottom, phone ? WhooshSpacing.s12 : WelcomeMetrics.macPadY)
                .frame(width: phone ? WelcomeMetrics.deviceWidth : WelcomeMetrics.macWidth)
                .background(RoundedRectangle(cornerRadius: radius, style: .continuous).fill(WhooshPalette.background))
                .overlay(RoundedRectangle(cornerRadius: radius, style: .continuous).strokeBorder(WelcomeRingStyle.ink, style: WelcomeRingStyle.line))
                .overlay(alignment: .top) {
                    if phone { Capsule().fill(WhooshPalette.fill).frame(width: WelcomeMetrics.notchWidth, height: WelcomeMetrics.notchHeight).padding(.top, WelcomeMetrics.notchTop) }
                }
                .overlay(alignment: .bottom) {
                    if !phone {
                        WelcomeDotLine().stroke(WelcomeRingStyle.ink, style: WelcomeRingStyle.line).frame(height: WelcomeMetrics.dotLine)
                            .padding(.horizontal, -WelcomeMetrics.macBaseOverhang).offset(y: WelcomeMetrics.macBaseDrop)
                    }
                }
        }
        .overlay(alignment: .bottom) {
            Text(name).phoneText(PhoneType.subhead, emphasized: true).foregroundStyle(WhooshPalette.label).lineLimit(1).fixedSize().sceneBox("word:" + name)
                .alignmentGuide(.bottom) { d in d[.bottom] - (phone ? WelcomeMetrics.phoneNameBottom : WelcomeMetrics.macNameBottom) }
        }
        .accessibilityElement(children: .combine).whooshAx(id)
    }

    private func item(_ symbol: String, _ word: String) -> some View {
        HStack(spacing: WhooshSpacing.s8) {
            Image(systemName: symbol).font(.system(size: WelcomeMetrics.pitSign)).foregroundStyle(WhooshPalette.accent)   // `.pit svg{width:17px}`
            Text(word).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.label).lineLimit(1).minimumScaleFactor(WelcomeMetrics.labelMinScale).sceneBox("word:" + word)
            Spacer(minLength: 0)
        }
        .padding(.horizontal, WhooshSpacing.s8).padding(.vertical, WhooshSpacing.s8)
        .background(RoundedRectangle(cornerRadius: WelcomeMetrics.chipRadius, style: .continuous).fill(WhooshPalette.fill))
    }

    private func pill(_ symbol: String, _ word: String, id: String) -> some View {
        HStack(spacing: WhooshSpacing.s6) {
            Image(systemName: symbol).font(.system(size: WelcomeMetrics.offSign))   // `.poff svg{width:16px}`
            Text(word).phoneText(PhoneType.footnote).lineLimit(1).fixedSize().sceneBox("word:chip/" + id)   // whole, never "…"
            Text(FirstStartWords.off).phoneText(PhoneType.footnote, emphasized: true).lineLimit(1).fixedSize()
                .padding(.horizontal, WhooshSpacing.s8).padding(.vertical, WhooshSpacing.s2)
                .background(Capsule().fill(WhooshPalette.fill))
        }
        .foregroundStyle(WhooshPalette.secondaryLabel)
        .padding(.leading, WhooshSpacing.s12).padding(.trailing, WhooshSpacing.s6)
        .frame(height: WelcomeMetrics.pillHeight)
        .background(Capsule().fill(WhooshPalette.background))
        .overlay(Capsule().strokeBorder(WhooshPalette.tertiaryLabel, style: StrokeStyle(lineWidth: WelcomeMetrics.pillLine, dash: [WelcomeMetrics.pillDash])))
        .fixedSize()
        .whooshAx("iphone-welcome.privacy.chip." + id)   // measurable: the check reads that each chip stands whole inside the stage
    }
}
