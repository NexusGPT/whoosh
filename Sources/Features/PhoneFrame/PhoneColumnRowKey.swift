import SwiftUI

/// UNIT K3.1, K3.2 (the owner, 27 Nov 10:36, his closed Duo; the lead's real finger, s360 on
/// 9b57cc53d: the foot's right key 0 of 10 on the inbox and on Mailboxes, every column key 3 of 3). The key stood in the BAR's overlay, drawn
/// past the bar's box into the column strip, and the bar's host takes touches on its laid box only: drawn, never touched. It is now drawn and
/// hosted by the COLUMN'S LAYER (this file, the column's own overlay), as the two panes' field key at the column's foot already is: the same
/// key (`PhoneFrameKeyButton`, its id, act, look and word), at the same place: the foot row's box (`duoFieldHeight`, its bottom the
/// arrangement's drop above the screen's bottom, `phoneDrawnBottom`), the key at its top, `columnKeyEdgePad` from the screen's edge.
/// K3.2: the box reaches the screen's bottom (`ignoresSafeArea(.container, edges: .bottom)`), so the key's whole tap area, the part under the
/// safe bottom edge included, stands in a host that takes touches. Only the key takes a touch: the boxes around it are clear.
/// Drawn while the closed Duo's own foot rests (PhoneFootBand.stands: the keyboard down, nothing raised, the field holding no focus), as the
/// two panes' foot key is drawn only with the keyboard down; hidden with the foot under the reply's moving card, as the row is.
extension PhoneOwnColumn {
    @ViewBuilder var rowKeyLayer: some View {
        if rowKey, !footKey, let key = keys.fieldKey, PhoneFootBand.stands(keys) {
            let hidden = PhoneFrameState.shared.coverClosing || (PhoneFrameState.shared.coverMoving && PhoneFrameState.shared.footHanded)
            Color.clear.frame(height: PhoneMetrics.duoFieldHeight)   // the foot row's own box: the key's top is the row's top, as the bar drew it
                .overlay(alignment: edge == .trailing ? .topTrailing : .topLeading) {
                    PhoneFrameKeyButton(key: key, showsWord: true)
                        .padding(edge.phoneEdgeSet, PhoneMetrics.columnKeyEdgePad)
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .bottom).padding(edge.phoneEdgeSet, -PhoneMetrics.standInColumn)   // SP1: the row reaches the stand-in's column (an overlay of the padded reader gets the app's box); 0 on a device
                .padding(.bottom, PhoneMetrics.duoFootDrop(for: PhoneFrameState.shared.context))
                .ignoresSafeArea(.container, edges: .bottom)   // K3.2: the key's whole tap area, the part under the safe bottom edge included
                .opacity(hidden ? 0 : 1).allowsHitTesting(PhoneTouchRecord.open("foot-key-hidden", !hidden))
        }
    }
}
