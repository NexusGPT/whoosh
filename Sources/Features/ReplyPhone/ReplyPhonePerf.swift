import QuartzCore

/// TEST COPIES ONLY (the test tool's socket variable is set): the milliseconds from the reply screen's init to each step of its first build, served on `rows iphone-reply.state` as
/// `marks_ms` ("init=0.0 body=3.1 ..."). A write-only store: nothing in a layout or a view reads it, and a real copy records nothing. The first mark of each name since the screen came is kept;
/// the screen's disappearance clears them, so the next reply (cold or warm) is measured alone.
@MainActor
enum ReplyPhoneMarks {
    private static var t0 = 0.0
    private static var ms: [String: Double] = [:]
    private static var order: [String] = []

    static func mark(_ name: String) {
        guard ReplyPhoneState.testCopy, ms[name] == nil else { return }
        let now = CACurrentMediaTime()
        if ms.isEmpty { t0 = now }
        ms[name] = ((now - t0) * 1000 * 10).rounded() / 10
        order.append(name)
    }

    static func clear() { ms = [:]; order = []; t0 = 0 }

    /// "init=0.0 body=3.1 editor=9.8 ...", in the order the steps happened.
    static var line: String { order.map { "\($0)=\(ms[$0] ?? 0)" }.joined(separator: " ") }
}
