import CoreGraphics

/// DuoPanesState's two layout setters of the list pane (DuoPanesView's listPane: its box and its clip), moved here from DuoPanesState.swift
/// for DL2 (3): on the phone each passes the frame's door under its own name (PhoneFrameLoop.pass: past its writes in one main turn the door
/// refuses and the trip is served, `frame_loop_trips`), so a layout that never ends shows; the Mac compiles them as they were.
extension DuoPanesState {
    #if os(iOS)
    func setList(_ r: CGRect) { if list != r, PhoneFrameLoop.pass("duo-list", r) { list = r } }
    func setListClip(_ r: CGRect) { if listClip != r, PhoneFrameLoop.pass("duo-list-clip", r) { listClip = r } }
    #else
    func setList(_ r: CGRect) { if list != r { list = r } }
    func setListClip(_ r: CGRect) { if listClip != r { listClip = r } }
    #endif
}
