import Foundation
import Observation

/// Where the two halves stand, in global points, for the socket's state row (never a layout input).
@MainActor @Observable
final class DuoUprightFrames {
    static let shared = DuoUprightFrames()
    private(set) var mail: CGRect = .zero
    private(set) var list: CGRect = .zero
    private init() {}

    func setMail(_ r: CGRect) { if mail != r { mail = r } }
    func clear() { mail = .zero; list = .zero }
    func setList(_ r: CGRect) { if list != r { list = r } }
}
