import Foundation

#if os(iOS) && DEBUG   // a Debug phone test copy only: the socket exists there and nowhere else on the phone
/// duo-panes (A4, M1): `layout space <w>x<h>` sets the space the phone app lays out in, live, as the Duo's opening and closing change it;
/// `layout space launch` gives back the launch's own (`--layout-space`, else the device's). The frame reads it (PhoneFrameState.liveSpace).
/// The size is the test's: no size is typed here, and anything but two positive numbers is refused (PhoneFrameInputs.size), never ignored.
@MainActor
enum PhoneLayoutVerb {
    static let all: [String: ControlVerbs.Handler] = [
        "layout": { _, a in
            switch a {
            case ["space", "launch"]:
                PhoneFrameState.shared.liveSpace = nil
                return ["space": "launch"]
            case let x where x.count == 2 && x[0] == "space":
                guard let size = PhoneFrameInputs.size(x[1]) else { throw ControlFailure("layout space takes <w>x<h> in points, both above 0") }
                PhoneFrameState.shared.liveSpace = size
                return ["space": x[1]]
            default:
                throw ControlFailure("usage: layout space <w>x<h>|launch")
            }
        },
    ]
}
#endif
