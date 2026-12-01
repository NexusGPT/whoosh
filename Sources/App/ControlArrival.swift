import Foundation
import QuartzCore
import Darwin

/// The wall-clock instant the control socket read the last request line (any thread). The probe takes it as the
/// arrival of an input event, so the wait for the main actor counts in the number, as it would for a real key.
public enum ControlArrival {
    private static let lock = NSLock()
    nonisolated(unsafe) private static var last: CFTimeInterval = 0
    nonisolated(unsafe) private static var lastMainCpu: Double = 0

    public static func stamp() { let cpu = MainThreadCPU.ms(); lock.lock(); last = CACurrentMediaTime(); lastMainCpu = cpu; lock.unlock() }
    static func take() -> CFTimeInterval { lock.lock(); defer { lock.unlock() }; return last > 0 ? last : CACurrentMediaTime() }
    /// The main thread's processor time (ms) when the last request line was read; 0 when it was not read.
    static func takeMainCpu() -> Double { lock.lock(); defer { lock.unlock() }; return lastMainCpu }
}

/// The main thread's own processor time, user plus system, readable from any thread (17 Nov 2026). A wall-clock wait says how long an
/// event waited; this says whether the main thread was working in that time or was not given a processor (a loaded Mac). Read only for
/// socket events, so only on a test copy. A read from another thread can lag by the time since the main thread last entered the kernel.
public enum MainThreadCPU {
    nonisolated(unsafe) private static var port: thread_act_t = 0
    /// Called once on the main thread (the control socket's start).
    public static func noteMainThread() { if port == 0 { port = mach_thread_self() } }
    /// Milliseconds of processor time the main thread has used so far; 0 when the thread is not known or the read fails.
    public static func ms() -> Double {
        guard port != 0 else { return 0 }
        var info = thread_basic_info()
        var count = mach_msg_type_number_t(MemoryLayout<thread_basic_info>.size / MemoryLayout<integer_t>.size)
        let kr = withUnsafeMutablePointer(to: &info) {
            $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) { thread_info(port, thread_flavor_t(THREAD_BASIC_INFO), $0, &count) }
        }
        guard kr == KERN_SUCCESS else { return 0 }
        return Double(info.user_time.seconds + info.system_time.seconds) * 1000 + Double(info.user_time.microseconds + info.system_time.microseconds) / 1000
    }
}
