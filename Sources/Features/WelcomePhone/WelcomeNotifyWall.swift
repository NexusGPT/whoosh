import SwiftUI

/// 8a's stage (g0.mjs `step9`, frame 8a): a phone's lock-screen wall in the send wave's four colours, EDGE TO EDGE over the whole stage
/// (brand.css `.s1 .wall{background:linear-gradient(165deg,var(--au1),var(--au2) 46%,var(--au3) 78%,var(--au4))}`, the Mac's tokens:
/// FirstStartLook.aurora), and on it, from 120 down (`top:120px`, 14 from each side, 9 apart), how each kind of mail arrives: a banner for one that
/// matters (the sample's quote), a quiet line for another, and a group of updates that lands in the list only. The mail is the Mac's sample
/// (FirstStartSample): data, not interface words.
struct WelcomeNotifyStage: View {
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let colours = FirstStartLook.aurora.map { $0.color(scheme) }
        // a notice is whole or absent, never cut by the scene's foot (lead, 24 Nov Q4): the first of these that fits the room stands. First the
        // drawn top goes (120 to the stage's 16), then the group, then the quiet line; the banner always stands
        ViewThatFits(in: .vertical) {
            notices(3).padding(.top, WelcomeMetrics.wallTop)
            notices(3).padding(.top, WhooshSpacing.s16)
            notices(2).padding(.top, WhooshSpacing.s16)
            notices(1).padding(.top, WhooshSpacing.s16)
        }
        .padding(.horizontal, WelcomeMetrics.wallSide)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
        .sceneBox("ground:wall")
        .background(LinearGradient(stops: zip(colours, WelcomeMetrics.wallStops).map { Gradient.Stop(color: $0, location: $1) },
                                   startPoint: WelcomeMetrics.wallFrom, endPoint: WelcomeMetrics.wallTo))
        .padding(.horizontal, -PhoneMetrics.gutter).padding(.top, -WhooshSpacing.s16)   // edge to edge: the stage's own margins taken back
        .accessibilityElement(children: .contain).accessibilityIdentifier("iphone-welcome.wall")
    }
}

extension WelcomeNotifyStage {
    @ViewBuilder func notices(_ n: Int) -> some View {
        VStack(spacing: WelcomeMetrics.wallGap) {
            if let l = FirstStartSample.line("m1") { WelcomeNotice(line: l, time: Words.text("now"), preview: WelcomeSamplePreview.quote, banner: true) }
            if n > 1, let l = FirstStartSample.line("m8") { WelcomeNotice(line: l, time: WelcomeSampleFacts.day(l), preview: nil, banner: false) }
            if n > 2 { WelcomeUpdatesGroup() }
        }
    }
}

/// The banner's preview line: the sample quote's first sentence, as the Mac's sample mail reads (sample data, not interface words).
enum WelcomeSamplePreview {
    static let quote = "Hi Assem, as discussed, the unit price at 12,000 is 0.84 EUR, delivery in week 4."
}

/// One notification as the phone shows it (brand.css `.ntf{border-radius:22px;padding:12px 14px;gap:11px;box-shadow:0 8px 24px rgba(0,0,0,.10)}`,
/// `.ntf.q{padding:10px 14px}`): the app's mark, the sender and the time (`.n1` 15 semibold, the time 13 grey), the subject on one line (`.n2` 15
/// semibold), and on a banner the preview on two lines (`.n3` 15, line-clamp 2). Opaque: nothing shows through it (the owner's rule; the drawn
/// card is 74 % white over the wall).
struct WelcomeNotice: View {
    let line: FirstStartLine
    let time: String
    let preview: String?
    let banner: Bool
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        HStack(alignment: .top, spacing: WelcomeMetrics.noticeGap) {
            WelcomeNoticePicture(sender: line.sender, banner: banner)
            VStack(alignment: .leading, spacing: 0) {
                HStack(alignment: .firstTextBaseline, spacing: WhooshSpacing.s6) {
                    Text(verbatim: line.sender).phoneText(WelcomeMetrics.sampleSender, emphasized: true).foregroundStyle(WhooshPalette.label).lineLimit(1)
                        .sceneBox("word:" + line.id + " sender")
                    Spacer(minLength: WhooshSpacing.s8)
                    Text(time).phoneText(PhoneType.footnote).foregroundStyle(WhooshPalette.secondaryLabel).sceneBox("word:" + line.id + " time")
                }
                Text(verbatim: line.subject).phoneText(WelcomeMetrics.sampleSender, emphasized: true).foregroundStyle(WhooshPalette.label).lineLimit(1)
                    .sceneBox("word:" + line.id + " subject")
                if let preview {
                    Text(verbatim: preview).phoneText(WelcomeMetrics.noticePreview).foregroundStyle(WhooshPalette.label).lineLimit(2)   // `.ntf .n3{line-height:1.3}`
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
        }
        .padding(.horizontal, WhooshSpacing.s14).padding(.vertical, banner ? WhooshSpacing.s12 : WhooshSpacing.s10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: WelcomeMetrics.coachRadius, style: .continuous).fill(WhooshPalette.background)
            .shadow(color: WhooshGlass.shadow.color(scheme), radius: WelcomeMetrics.noticeShadow, y: WelcomeMetrics.noticeShadowY))
        .sceneBox("ground:notice " + line.id)
    }
}

/// A sample notice's picture as "Icon on a notice" says (NoticeSettings.icon; its default is the account's emblem, NoticeSettings.swift:32):
/// the sample sender's account emblem with the app's icon small at its corner (drawing 8a, k.mjs:78 `nico(acc, 38 | 32)`, kit.css `.nico`,
/// brand.css:97 `.nico .aicon{right:-5px;bottom:-4px;border-radius:28%;box-shadow:0 0 0 1.5px}`, :125 the quiet line's 14), or the app's
/// mark alone. The emblem comes from the sample's own data (WelcomeSampleEmblems), never from an account the engine holds.
struct WelcomeNoticePicture: View {
    let sender: String
    let banner: Bool

    var body: some View {
        if NoticeSettings.icon == .accountEmblem, let mark = WelcomeSampleEmblems.bySender[sender] {
            EmblemMark(glyph: EmblemLibrary.resolve(mark.iconId), colourHex: mark.colourHex,
                       size: .points(banner ? WelcomeMetrics.noticeEmblem : WelcomeMetrics.noticeEmblemQuiet))
                .overlay(alignment: .bottomTrailing) { badge.offset(x: WelcomeMetrics.noticeBadgeRight, y: WelcomeMetrics.noticeBadgeBottom) }
                .accessibilityHidden(true).whooshAx("iphone-welcome.notice.emblem")
        } else {
            FirstStartMedallion(t: 0, size: banner ? WelcomeMetrics.noticeMark : WelcomeMetrics.noticeMarkQuiet, still: true)
                .accessibilityHidden(true).whooshAx("iphone-welcome.notice.app-mark")
        }
    }

    /// The app's icon on its white ring (the icon file, WelcomeAppIcon; without it, the first-start medallion)
    @ViewBuilder private var badge: some View {
        let z = banner ? WelcomeMetrics.noticeBadge : WelcomeMetrics.noticeBadgeQuiet
        let shape = RoundedRectangle(cornerRadius: z * WelcomeMetrics.noticeBadgeRadiusShare, style: .continuous)
        Group {
            if let icon = WelcomeAppIcon.image {
                icon.resizable().interpolation(.high).aspectRatio(contentMode: .fill).frame(width: z, height: z).clipShape(shape)
            } else {
                FirstStartMedallion(t: 0, size: z, still: true)
            }
        }
        .background(shape.fill(WhooshPalette.background).padding(-WelcomeMetrics.noticeBadgeRing))
        .whooshAx("iphone-welcome.notice.badge")
    }
}

/// The sample notices' emblems, from the sample the app bundles (docs/design/fixtures/mac-main-sample.json, copied by both projects): the
/// sample mail of the same sender names its account (`messages[].account`: Linea Supply acc-04, Sophie Chammah acc-10, as drawing 8a), the
/// account its emblem (`accounts[].icon_id`, `.colour`). Read once, the first time the wall is drawn (as WelcomeAppIcon reads its file); none
/// when the file is missing (the notice then shows the app's mark).
@MainActor
enum WelcomeSampleEmblems {
    struct Mark: Equatable { let iconId: String; let colourHex: String }
    static let bySender: [String: Mark] = read()

    private static func read() -> [String: Mark] {
        guard let url = Bundle.main.url(forResource: "mac-main-sample", withExtension: "json"), let data = try? Data(contentsOf: url),
              let root = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any],
              let accounts = root["accounts"] as? [[String: Any]], let messages = root["messages"] as? [[String: Any]] else { return [:] }
        var byAccount: [String: Mark] = [:]
        for a in accounts {
            if let id = a["id"] as? String, let icon = a["icon_id"] as? String, let colour = a["colour"] as? String { byAccount[id] = Mark(iconId: icon, colourHex: colour) }
        }
        var out: [String: Mark] = [:]
        for m in messages {
            if let sender = m["sender"] as? String, out[sender] == nil, let id = m["account"] as? String, let mark = byAccount[id] { out[sender] = mark }
        }
        return out
    }
}

/// "4 updates · list only, no banner" (brand.css `.ngrp{padding:9px 14px;border-radius:16px;border:1.5px dashed rgba(255,255,255,.75);color:#fff;
/// font-size:14px;font-weight:600}`, `.ngrp em{font-weight:400}`): no ground of its own, a dashed outline and the words in white on the wall.
struct WelcomeUpdatesGroup: View {
    var body: some View {
        let shape = RoundedRectangle(cornerRadius: WelcomeMetrics.groupRadius, style: .continuous)
        // one line when both fit whole, else the note under the count: its sentence takes the lines it needs, never "…" (lead, 24 Nov Q4)
        ViewThatFits(in: .horizontal) {
            HStack(spacing: WhooshSpacing.s8) {
                count
                Spacer(minLength: WhooshSpacing.s8)
                note.lineLimit(1).fixedSize()
            }
            VStack(alignment: .leading, spacing: WhooshSpacing.s2) {
                count
                note.fixedSize(horizontal: false, vertical: true)
            }
        }
        .foregroundStyle(WhooshPalette.onAccent)
        .padding(.horizontal, WhooshSpacing.s14).padding(.vertical, WelcomeMetrics.groupPadY)
        .overlay(shape.strokeBorder(WhooshPalette.onAccent.opacity(WelcomeMetrics.groupLine), style: StrokeStyle(lineWidth: WelcomeMetrics.pillLine, dash: [WelcomeMetrics.pillDash])))
        .accessibilityElement(children: .combine).accessibilityIdentifier("iphone-welcome.wall.updates")
    }

    private var count: some View {
        Text(Words.text("%lld updates", WelcomeMetrics.sampleUpdates)).phoneText(WelcomeMetrics.capName).sceneBox("word:updates")
    }
    private var note: some View { Text(WelcomePhoneWords.listOnly).phoneText(WelcomeMetrics.groupNote).sceneBox("word:list only") }
}
