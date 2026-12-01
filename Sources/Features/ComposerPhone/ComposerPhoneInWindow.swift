import SwiftUI
#if canImport(UIKit)
import UIKit

/// Calls `arrived` when its view is put in a window (UIKit's `didMoveToWindow`), one turn later: the page stands in the push and a field can take the focus.
struct ComposerPhoneInWindow: UIViewRepresentable {
    let arrived: () -> Void

    func makeUIView(context: Context) -> Anchor { Anchor() }
    func updateUIView(_ v: Anchor, context: Context) { v.arrived = arrived }

    final class Anchor: UIView {
        var arrived: () -> Void = {}
        override func didMoveToWindow() {
            super.didMoveToWindow()
            guard window != nil else { return }
            let go = arrived
            DispatchQueue.main.async { go() }
        }
    }
}
#else
struct ComposerPhoneInWindow: View {
    let arrived: () -> Void
    var body: some View { Color.clear.frame(width: 0, height: 0).onAppear(perform: arrived) }
}
#endif
