import Observation
import SwiftUI
#if os(iOS)
import UIKit
#endif

/// THE SYSTEM'S HINGE (the lead, 22 Nov; ruling D1, 24 Nov: the opening is one motion, the half fold has no screen of its own). iOS 27.1
/// gives `UIHinge.Status` (unknown, closed, partially open, fully open) and `UIHinge.angle` in radians through a `UIHingeInteraction` added to a
/// view (UIKit.framework/Headers/UIHinge.h:15-29, :62-68; UIHingeInteraction.h:22, :63). The STATUS alone is what views observe: it changes a
/// few times per fold. The angle moves with the hinge and is kept out of observation (`@ObservationIgnored`): it only rides on the row
/// `duo-fold.hinge`, so a hinge moving frame by frame never redraws the panes.
@MainActor @Observable
final class DuoFoldHinge {
    static let shared = DuoFoldHinge()

    /// The hinge's status as the row serves it; `none` while no hinge is reported (no Duo, an older system, a hierarchy with none).
    enum Status: String, Sendable { case none, unknown, closed, partlyOpen = "partly-open", fullyOpen = "open" }

    /// Observed: written only when it changes.
    private(set) var status: Status = .none
    /// NOT observed: the last angle, in radians.
    @ObservationIgnored private(set) var angle: Double = 0

    private init() {}

    func take(_ now: Status, angle: Double) {
        self.angle = angle
        if status != now { status = now }
    }
}

#if os(iOS)
/// A view that carries the one `UIHingeInteraction` (placed behind the opened Duo's side pane, DuoPanesView). The handler is called with the
/// first state and on each change (UIHingeInteraction.h:59-63); `update.hinge` is nil outside a hierarchy that reports a hinge (:21-22). It
/// takes no touch. Before iOS 27.1 it adds nothing (the app's minimum is iOS 18).
struct DuoFoldHingeReader: UIViewRepresentable {
    func makeUIView(context: Context) -> UIView {
        let v = UIView()
        v.isUserInteractionEnabled = false
        v.backgroundColor = .clear
        if #available(iOS 27.1, *) {
            v.addInteraction(UIHingeInteraction { _, update in
                MainActor.assumeIsolated {
                    guard let hinge = update.hinge else { DuoFoldHinge.shared.take(.none, angle: 0); return }
                    DuoFoldHinge.shared.take(DuoFoldHinge.Status(hinge.status), angle: Double(hinge.angle))
                }
            })
        }
        return v
    }

    func updateUIView(_ uiView: UIView, context: Context) {}
}

@available(iOS 27.1, *)
extension DuoFoldHinge.Status {
    init(_ s: UIHinge.Status) {
        switch s {
        case .closed: self = .closed
        case .partiallyOpen: self = .partlyOpen
        case .fullyOpen: self = .fullyOpen
        case .unknown: self = .unknown
        @unknown default: self = .unknown
        }
    }
}
#endif

extension View {
    /// The system's hinge, read by ONE reader the fold's registration places among the root's ambient views (every arrangement); nothing on
    /// the Mac. The reader takes the view's size (the root's full size; UIHingeInteraction.h says nothing of a size, so none is forced to 0);
    /// it takes no touch and is hidden from accessibility.
    @ViewBuilder func duoFoldHinge() -> some View {
        #if os(iOS)
        background { DuoFoldHingeReader().accessibilityHidden(true) }
        #else
        self
        #endif
    }
}
