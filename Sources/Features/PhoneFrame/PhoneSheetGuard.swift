import SwiftUI

/// THE ONE GUARD for a sheet's dismissal (lead, 20 Nov: the fault on four screens: the open mail's More after the Labels sheet, Labels'
/// "Add a rule" after a rule sheet's Done, the new message's Add after its Send sheet, and the root's composer asked again by the pencil
/// while the first still left, PhoneRouter.sheetDismissed). SwiftUI writes nil (or false) through a sheet's binding when a sheet FINISHES
/// leaving, after the screen may already have asked for the next one; when the next one is the SAME sheet, equality of the item cannot tell
/// the two apart. THE RULE: a dismissal is taken only when it belongs to the presentation on screen. Each ask (the binding turning to an item,
/// or to true) is counted; the presentation that appears records the ask it answers; a dismissal is taken only while that presentation
/// answers the latest ask. A person's swipe down (the sheet on screen) and the screen's own close (it writes its state directly) still clear
/// it; the late dismissal of a sheet already replaced, even by itself, is dropped. framelook FL85: no phone or Duo screen presents from a raw
/// binding; `.phoneSheet(item:)`, `.phoneSheet(isPresented:)`, `.phoneFullScreenCover(item:)` in their place.
@MainActor
final class PhonePresentation {
    private(set) var asked = 0
    private(set) var shown = 0
    private var held: AnyHashable?   // the item (or true) the screen held at the last view update
    /// THE ASK COUNTED AT THE VIEW UPDATE THAT CARRIES IT (the lead, 23 Nov, labels-7 on 9699fa3c7: a third opening closed by the leaving
    /// sheet's late nil, no press between): read in the guard's body, before any onChange runs and before the sheet is asked to present, so
    /// a nil that comes after the screen set its next item always finds that item's ask counted. An item after none, or another item, is
    /// an ask; the same item held again is not.
    func see(_ now: AnyHashable?) {
        if let now, now != held { asked += 1 }
        held = now
    }
    /// The presentation that appeared answers the latest ask.
    func show() { shown = asked }
    /// A dismissal belongs to the presentation on screen: the one shown answers the latest ask.
    var current: Bool { shown == asked }
}

extension View {
    func phoneSheet<Item: Identifiable, C: View>(item: Binding<Item?>, onDismiss: (() -> Void)? = nil,
                                                 @ViewBuilder content: @escaping (Item) -> C) -> some View {
        modifier(PhoneItemSheetGuard(item: item, cover: false, onDismiss: onDismiss, sheet: content))
    }

    /// The same guard for a full screen cover (the camera, the scanner). On the Mac, which has no cover, a sheet.
    func phoneFullScreenCover<Item: Identifiable, C: View>(item: Binding<Item?>, onDismiss: (() -> Void)? = nil,
                                                           @ViewBuilder content: @escaping (Item) -> C) -> some View {
        modifier(PhoneItemSheetGuard(item: item, cover: true, onDismiss: onDismiss, sheet: content))
    }

    /// The same guard for a sheet presented from a Bool (the root's composer, the palette).
    func phoneSheet<C: View>(isPresented: Binding<Bool>, onDismiss: (() -> Void)? = nil, @ViewBuilder content: @escaping () -> C) -> some View {
        modifier(PhoneBoolSheetGuard(isPresented: isPresented, onDismiss: onDismiss, sheet: content))
    }
}

struct PhoneItemSheetGuard<Item: Identifiable, C: View>: ViewModifier {
    @Binding var item: Item?
    let cover: Bool
    let onDismiss: (() -> Void)?
    let sheet: (Item) -> C
    @State private var presentation = PhonePresentation()

    private var guarded: Binding<Item?> {
        Binding(get: { item }, set: { new in
            if new == nil, item != nil, !presentation.current { return }   // the late nil of a presentation already replaced
            item = new
        })
    }

    func body(content: Content) -> some View {
        let _ = presentation.see(item.map { AnyHashable($0.id) })
        let shown = { (i: Item) in sheet(i).onAppear { presentation.show() } }
        #if os(iOS)
        Group {
            if cover { content.fullScreenCover(item: guarded, onDismiss: onDismiss) { shown($0) } }
            else { content.sheet(item: guarded, onDismiss: onDismiss) { shown($0) } }
        }
        #else
        content.sheet(item: guarded, onDismiss: onDismiss) { shown($0) }
        #endif
    }
}

struct PhoneBoolSheetGuard<C: View>: ViewModifier {
    @Binding var isPresented: Bool
    let onDismiss: (() -> Void)?
    let sheet: () -> C
    @State private var presentation = PhonePresentation()

    private var guarded: Binding<Bool> {
        Binding(get: { isPresented }, set: { now in
            if !now, isPresented, !presentation.current { return }   // the late false of a presentation already replaced, even by itself
            isPresented = now
        })
    }

    func body(content: Content) -> some View {
        let _ = presentation.see(isPresented ? AnyHashable(true) : nil)
        content.sheet(isPresented: guarded, onDismiss: onDismiss) { sheet().onAppear { presentation.show() } }
    }
}
