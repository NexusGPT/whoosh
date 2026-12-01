import Foundation
#if os(iOS)
import QuartzCore
import Darwin
#endif

/// UNIT S1 (the lead's order ST4 build, 29 Nov 2026; the owner's phone: `ui: start … frame=0 turn=0 writes=0 lastw=0 firstw=0`, a line the
/// background wrote before the first turn after the scene was observed; stalls of 399, 180 and 125 ms with acts=0 and writes=0 under a finger).
/// The words the start line and the stall line lack, kept here so PhoneActLog.swift (at its cap) takes no net new line:
/// - THE START LINE: ` w=` who wrote it (turn, list, fresh, bg), ` bg=` when the background wrote it (ms since the start, -1 otherwise),
///   ` phases=` LaunchClock's own marks (root_body, core_begin, core_end, model, appear, first_frame; -1 for one not recorded), ` first_px=`
///   the first Core Animation transaction's completion after the scene (-1 until it lands). The first turn's fields read -1, never a silent 0,
///   while that turn was not observed; a line written at the background is followed, at the first observed turn's end, by ONE
///   `ui: start-turn frame= turn= writes= lastw=` line.
/// - THE STALL LINE: ` cpu=` the main thread's recent CPU share in percent (the kernel's own decaying average, `thread_basic_info.cpu_usage`),
///   ` rd=` the list's synchronous store reads in the turn (PhoneFirstRows.readNow), ` mem=` the process's footprint in MB (`phys_footprint`),
///   ` idx=` `embed` when the meaning model embedded for the index inside the turn (or does now), else `none` (EmbedPace). Every read is made
///   when a stall line is WRITTEN, never per turn; the one per-turn act is `turnReads = 0; turnLands = 0` at the wake (two Int stores).
/// The Mac compiles this file and writes none of these words (every reading body is iOS only; the Mac's lines are unchanged).
@MainActor
enum PhoneStartMarks {
    /// Who wrote the start line, and when the background wrote it.
    private(set) static var why = "none"
    private(set) static var bgAt = -1
    /// The first transaction's completion after the scene (ms since the start), -1 until it lands.
    private(set) static var firstPx = -1
    /// A start line written at the background: the first observed turn's end writes the late line once.
    private static var lateOwed = false
    /// The list's synchronous store reads since the turn's wake (PhoneFirstRows.readNow adds, the wake clears).
    static var turnReads = 0, turnLands = 0   // ST5 PD1: and the job's landings in the turn (landRows, landCounts)

    /// PhoneActLog.writeStart (iOS): who wrote the line, by its caller's name (`#function`: turnEnded, markList, markFresh, startLeftForeground,
    /// the background's), and the moment for a background write.
    static func wrote(_ caller: String, at ms: Int) {
        let w = caller.hasPrefix("turnEnded") ? "turn" : caller.hasPrefix("markList") ? "list" : caller.hasPrefix("markFresh") ? "fresh"
            : caller.hasPrefix("startLeftForeground") ? "bg" : "other"
        why = w
        if w == "bg" { bgAt = ms; lateOwed = true }
    }

    /// A first-turn field as the line prints it: -1 while the first turn after the scene was not observed (`frame` 0), else its value.
    static func seen(_ frame: Int, _ value: Int? = nil) -> Int { frame > 0 ? (value ?? frame) : -1 }

    /// PhoneActLog.markScene: the first transaction's completion after the scene, one completion block, once.
    static func armFirstPixel(_ since: @escaping @MainActor () -> Int) {
        #if os(iOS)
        if cpuAtScene < 0 { cpuAtScene = threadCPUms() }   // ST1: the main thread's own CPU at the scene (cpu_turn=)
        guard firstPx < 0 else { return }
        let prior = CATransaction.completionBlock(); CATransaction.setCompletionBlock { prior?(); MainActor.assumeIsolated { if PhoneStartMarks.firstPx < 0 { PhoneStartMarks.firstPx = since() } } }   // ruling (b): a block already set is kept
        #endif
    }

    /// The start line's added words.
    static var startWord: String { " w=\(why) bg=\(bgAt) phases=\(phases) first_px=\(firstPx)" }

    /// LaunchClock's marks, read once when the line is written: ms since the process's start, -1 for a mark not recorded.
    static var phases: String {
        let p = LaunchClock.phases()
        func at(_ name: String) -> Int {
            guard let ms = p.first(where: { ($0["phase"] as? String) == name })?["ms"] as? Double else { return -1 }
            return Int(ms.rounded())
        }
        return [("root_body", "root-body"), ("core_begin", "corehost-begin"), ("core_end", "corehost-end"), ("model", "appmodel-init-end"),
                ("appear", "first-appear"), ("first_frame", "first-frame")].map { "\($0.0):\(at($0.1))" }.joined(separator: ",") + startMore(at)
    }

    /// PhoneActLog.turnEnded, the first observed turn's end: the late line when the background wrote the start line before it; once.
    static func lateTurn(frame: Int, turn: Int, writes: Int, lastw: Int) -> String? {
        #if os(iOS)
        if cpuAtTurn < 0 { cpuAtTurn = threadCPUms() }   // ST1: called once, at the first observed turn's end (cpu_turn=)
        #endif
        guard lateOwed else { return nil }
        lateOwed = false
        return "ui: start-turn frame=\(frame) turn=\(turn) writes=\(writes) lastw=\(lastw)"
    }

    /// PhoneActLog.woke: the turn's reads start at 0.
    static func turnBegan() { turnReads = 0; turnLands = 0 }

    /// The stall line's added words, read when the line is written: the main thread's recent CPU share, the turn's list reads, the
    /// footprint, the meaning model's work for the index inside the turn (since `wake`).
    static func stallWord(since wake: CFAbsoluteTime) -> String {
        #if os(iOS)
        return " cpu=\(mainCPU()) rd=\(turnReads) mem=\(footprintMB()) idx=\(EmbedPace.busy(since: wake) ? "embed" : "none") land=\(turnLands) pull=\(InboxPhoneState.shared.pulling ? 1 : 0)"
        #else
        return ""
        #endif
    }

    #if os(iOS)
    /// ST1 (the owner's phone: turn=776 from the scene to the first frame, the stall's cpu=17): the settle's two parts and the background
    /// work's end, LaunchClock's own marks (settled-refresh-end after PhoneFirstRows.start, settled-changes-end after CoreChanges.start,
    /// settled-background-end after BackgroundWork.start), then the main thread's own CPU ms from the scene to the first turn's end: a turn
    /// whose CPU is far below its length waited (a lock, a synchronous call), one near it worked.
    private static func startMore(_ at: (String) -> Int) -> String {
        ",settle_job:\(at("settled-refresh-end")),settle_changes:\(at("settled-changes-end")),bg_work:\(at("settled-background-end"))" + " cpu_turn=\(cpuTurnMs())"
    }
    private static var cpuAtScene: Double = -1, cpuAtTurn: Double = -1
    /// The first turn's CPU ms; read now when the line is written at that turn's end (writeStart runs before lateTurn there); -1 without the scene's.
    private static func cpuTurnMs() -> Int {
        guard cpuAtScene >= 0 else { return -1 }
        let end = cpuAtTurn >= 0 ? cpuAtTurn : threadCPUms()
        return end < 0 ? -1 : Int((end - cpuAtScene).rounded())
    }
    /// The calling (main) thread's own CPU time in ms (CLOCK_THREAD_CPUTIME_ID: user and system); -1 when the clock does not answer. Read twice
    /// per launch (the scene, the first turn's end), never per turn; the stall line's kernel reads stay where they are (FL705).
    private static func threadCPUms() -> Double {
        let ns = clock_gettime_nsec_np(CLOCK_THREAD_CPUTIME_ID)
        return ns == 0 ? -1 : Double(ns) / 1_000_000
    }

    /// The calling (main) thread's `cpu_usage` in percent (TH_USAGE_SCALE is 1000); -1 when the kernel does not answer.
    private static func mainCPU() -> Int {
        var info = thread_basic_info()
        var count = mach_msg_type_number_t(MemoryLayout<thread_basic_info_data_t>.size / MemoryLayout<integer_t>.size)
        let kr = withUnsafeMutablePointer(to: &info) {
            $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) { thread_info(pthread_mach_thread_np(pthread_self()), thread_flavor_t(THREAD_BASIC_INFO), $0, &count) }
        }
        return kr == KERN_SUCCESS ? Int(info.cpu_usage) * 100 / Int(TH_USAGE_SCALE) : -1
    }

    /// The process's footprint in MB (`task_vm_info.phys_footprint`, what the system's memory limit counts); -1 when the kernel does not answer.
    private static func footprintMB() -> Int {
        var info = task_vm_info_data_t()
        var count = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<integer_t>.size)
        let kr = withUnsafeMutablePointer(to: &info) {
            $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) { task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count) }
        }
        return kr == KERN_SUCCESS ? Int(info.phys_footprint / 1_048_576) : -1
    }
    #else
    private static func startMore(_ at: (String) -> Int) -> String { "" }
    #endif
}
