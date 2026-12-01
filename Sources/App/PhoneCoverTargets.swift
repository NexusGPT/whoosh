import SwiftUI

extension PhoneCover {

    /// THE FIELD BECOMING THE CARD (the lead's design (c) and (d), 22 Nov): what the cover's page reports so the frame can move the field's
    /// words (and later its draft sign and microphone) to their places in the reply. The frame names no part's type: the page passes plain values.
    enum Target: String, Sendable { case words, spark, mic }
    struct TargetBox {
        let box: CGRect                   // global points, the target's own drawn box
        let style: TextStyleToken?        // `.words` only: the placeholder's text style (the reply: PhoneType.replyBody)
        let ink: ThemeColor?              // `.words` only: the placeholder's colour (the reply: WhooshPalette.tertiaryLabel)
    }
    @MainActor private(set) static var targets: [Target: TargetBox] = [:]

    /// The SETTER (call it from the target's own `onGeometryChange`, global box, every change; `nil` box when the view goes):
    /// `PhoneCover.setTarget(.words, box, style: PhoneType.replyBody, ink: WhooshPalette.tertiaryLabel)` for the body's placeholder;
    /// `PhoneCover.setTarget(.spark, box)` and `PhoneCover.setTarget(.mic, box)` for the tools row's draft sign and microphone (their glyph boxes).
    /// THE PLACEHOLDER'S RULE: the reply shows its own placeholder only while `PhoneCover.wordsArrived` is true (observable: read it in the body).
    /// Since the restore of 22 Nov it is always true: no words travel, nothing reads the targets (they are stored for the next design).
    @MainActor static func setTarget(_ target: Target, _ box: CGRect?, style: TextStyleToken? = nil, ink: ThemeColor? = nil) {
        if let box { targets[target] = TargetBox(box: box, style: style, ink: ink) } else { targets[target] = nil }
    }
    /// True when the reply may draw its own placeholder (see `setTarget`).
    /// THE RESTORE OF 22 Nov (the lead, film q24: the travelling words lay over the card's head): no words travel; the reply's placeholder
    /// always shows. The setter keeps its signature and stores, so the reply's code compiles unchanged.
    @MainActor static var wordsArrived: Bool { true }
}
