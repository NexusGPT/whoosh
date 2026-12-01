import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

/// THE SYSTEM'S OWN BLOCK IN THE SIDE COLUMN, as the system reports it (the lead's ruling K1.1, 24 Nov; the owner on his real closed Duo with a
/// timer running: "when dynamic island has minutes, it has some overlap of the button"). Read and served here; the first key's top it decides is
/// the rule of PhoneColumnTop.swift (ruling K1.2 final: the block's end, the active occlusion region in the column's strip).
/// What is read (Apple's UIViewReservedRegion.h, iOS 27.1): every occlusion and division region of the frame's root view (the window's root
/// view controller's view), inactive ones included, each with its frame (global points, its margins included), its margins and whether it is
/// active; the window scene's status bar frame; the safe box's four sides, DERIVED from two boxes the frame already measures (the box the device
/// gives, PhoneGivenBox, against the whole screen): no inset is read (IP-phoneframe-src.no-inset-read).
/// When: in layout only, never on a timer. The frame's two geometry readers call `pass()` when the given box or the screen's box changes; the
/// column's strip view (PhoneBlockStrip, a plain UIView in the window, outside the app's content) calls it in its own layout and when its margins
/// follow the window's safe area; the row `iphone-frame.system-block` reads once more when it is served. A pass is two region queries and three reads; a line is written to the
/// frame log (PhoneFrameLog) only when a value changed.
@MainActor
enum PhoneSystemBlock {
    struct Region: Equatable, Sendable {
        let kind: String        // "occlusion" or "division"
        let frame: CGRect       // global points (the window's space), its margins included
        let margins: [Double]   // top, left, bottom, right
        let active: Bool
    }

    struct Reading: Equatable, Sendable {
        var read = false                       // false: no window yet, a system before 27.1, or the Mac
        var regions: [Region] = []
        var safe: [Double] = [0, 0, 0, 0]      // top, left, bottom, right (derived from the frame's boxes)
        var status: CGRect = .zero             // the window scene's status bar frame
        var keysTop: Double = 0                // the first key's top in force (the column's own points, as the state row's `keys_top`)
        var source = "constant"                // where `keysTop` comes from: "constant" (DUO_COLUMN_KEYS_TOP_PT) or "system"
        var blockEnd: Double = -1              // the column's block's end (global points); -1: no such region
        var closedLast: Double = -1            // the closed screen's top as last read in this run (global points); -1: none yet
        var injected = false                   // the block's end handed by the test door (PhoneColumnTop.doors), not the system
        var arrangement = ""
    }

    /// The last reading (a plain static: no view observes it, so a pass never asks for another layout).
    private(set) static var last = Reading()
    /// Reads since launch, and lines handed to the log.
    private(set) static var passes = 0
    private(set) static var lines = 0
    /// The log's own outcome, written back by its queue: lines written, writes that failed, the last failure's class word.
    private(set) static var written = 0
    private(set) static var failed = 0
    private(set) static var failure = ""

    /// One pass: read, and when a value changed and the system was read, hand one line to the log.
    /// RULING K1.4 (a) (the lead's device run on d9a126166: the opened Duo crashed, a pass inside a pass with no end): a read never runs inside
    /// a read. A pass asked while one runs does not start; it is folded into ONE more pass run right after the running one ends, so a change
    /// that came during the pass is not lost. At most `followUps` such passes in a row (a runaway is counted, served `asks_dropped`).
    private static var running = false
    private static var askedAgain = false
    private static let followUps = 2
    private(set) static var asksFolded = 0
    private(set) static var asksDropped = 0

    /// RULING K1.5 (the lead's probes of 24 Nov on 8932210e0 with 584169bfc: at rest nothing asked a pass after the launch's first ones, so
    /// the keys stood at the typed 161 while the block ended at 174, until a test served the row).
    /// (b) final: the system's own signal is UIKit's re-run of `updateConstraints()` when the regions read there change (Apple's page for
    /// UIViewReservedRegion); PhoneBlockStrip reads the regions there and runs a pass (PhoneColumnTop.swift): `constraints`.
    /// (a) reduced: only what that re-run cannot cover: the first read after the strip is placed, and the scene becoming active. An ask is ONE
    /// pass on the main actor's next turn (a task, never a timer); the asks of one turn fold into it. Served `events`: each one heard.
    enum Event: String, Sendable { case stripPlaced = "strip-placed", active, constraints }
    private(set) static var events: [String: Int] = [:]
    private static var askPending = false

    static func heard(_ e: Event) { events[e.rawValue, default: 0] += 1 }

    static func ask(_ e: Event) {
        heard(e)
        guard !askPending else { return }
        askPending = true
        Task { @MainActor in defer { askPending = false }; pass() }
    }

    static func pass() {
        if running { askedAgain = true; asksFolded += 1; return }
        running = true
        defer { running = false }
        passOnce()
        var again = 0
        while askedAgain {
            askedAgain = false
            guard again < followUps else { asksDropped += 1; break }
            again += 1
            passOnce()
        }
    }

    private static func passOnce() {
        var now = read()
        passes += 1
        PhoneColumnTop.decide(&now)   // the rule (K1.2): the top, its source, the closed top kept; the keys moved when it changed
        guard now != last else { return }
        last = now
        if now.read {
            lines += 1
            PhoneFrameLog.append(line(now, at: Date()))
        }
    }

    static func logged(ok: Bool, error: String) {
        if ok { written += 1 } else { failed += 1; failure = error }
    }

    static func read() -> Reading {
        var r = Reading()
        r.source = "constant"   // the top and its source are the rule's (PhoneColumnTop.decide), set on every pass
        r.arrangement = PhoneFrameState.shared.context.arrangement
        let given = PhoneGivenBox.box, screen = PhoneFrameState.shared.screen
        if given.width > 0, given.height > 0, screen.width > 0, screen.height > 0 {
            r.safe = [given.minY - screen.minY, given.minX - screen.minX, screen.maxY - given.maxY, screen.maxX - given.maxX].map { Double($0) }
        }
        #if os(iOS)
        guard let window = PhoneWindowAnchor.window else { return r }
        r.status = window.windowScene?.statusBarManager?.statusBarFrame ?? .zero
        if #available(iOS 27.1, *) {
            let root: UIView = window.rootViewController?.view ?? window
            let kinds: [(UIView.ReservedRegion.Kind, String)] = [(.occlusion, "occlusion"), (.division, "division")]
            for (kind, word) in kinds {
                for g in root.reservedRegions(kind: kind, options: .includeInactive) {
                    let m = g.margins
                    r.regions.append(Region(kind: word, frame: root.convert(g.frame, to: nil),
                                            margins: [m.top, m.left, m.bottom, m.right].map { Double($0) }, active: g.isActive))
                }
            }
            r.read = true
        }
        #endif
        return r
    }

    /// `<epoch ms> frame: regions=<n> occl=<x,y,w,h;...> div=<...> safe=<t,l,b,r> safe_source=boxes status=<x,y,w,h> keys_top=<n> source=<word>`:
    /// numbers and class words only (never a mail's text or an address). `safe_source=boxes`: the safe box is derived (the lead's answer of 13:2x).
    nonisolated static func line(_ r: Reading, at date: Date) -> String {
        let box = { (f: CGRect) in [f.minX, f.minY, f.width, f.height].map { num(Double($0)) }.joined(separator: ",") }
        let of = { (kind: String) in r.regions.filter { $0.kind == kind }.map { box($0.frame) }.joined(separator: ";") }
        return "\(Int64((date.timeIntervalSince1970 * 1000).rounded())) frame: regions=\(r.regions.count) occl=\(of("occlusion")) div=\(of("division"))"
            + " safe=\(r.safe.map(num).joined(separator: ",")) safe_source=boxes status=\(box(r.status)) keys_top=\(num(r.keysTop)) source=\(r.source)"
            + " block_end=\(r.blockEnd < 0 ? "none" : num(r.blockEnd))" + (r.injected ? " injected=1" : "")
    }

    /// A number with at most two decimals, no trailing zeros.
    nonisolated static func num(_ v: Double) -> String {
        let s = String(format: "%.2f", v)
        var t = s
        while t.contains("."), t.hasSuffix("0") { t.removeLast() }
        if t.hasSuffix(".") { t.removeLast() }
        return t == "-0" ? "0" : t
    }

    /// The row `iphone-frame.system-block` (read live once more when served).
    static func row() -> ControlRow {
        pass()
        let r = last
        let box = { (f: CGRect) in [Double(f.minX), Double(f.minY), Double(f.width), Double(f.height)] }
        var row: ControlRow = ["ax": "iphone-frame.system-block", "read": r.read, "regions": r.regions.count]
        row["region_kinds"] = r.regions.map(\.kind); row["region_frames"] = r.regions.map { box($0.frame) }
        row["region_margins"] = r.regions.map(\.margins); row["region_active"] = r.regions.map(\.active)
        row["safe"] = r.safe; row["safe_source"] = "boxes"; row["status"] = box(r.status)
        row["keys_top"] = r.keysTop; row["source"] = r.source; row["block_end"] = r.blockEnd; row["keys_top_closed_last"] = r.closedLast
        row["injected"] = r.injected; row["arrangement"] = r.arrangement; row["sources"] = PhoneColumnTop.sources; row["strip"] = PhoneColumnTop.stripBox
        row["passes"] = passes; row["log_lines"] = lines; row["log_written"] = written; row["log_failed"] = failed; row["log_failure"] = failure
        row["log_keep"] = PhoneFrameLog.keep; row["asks_folded"] = asksFolded; row["asks_dropped"] = asksDropped
        row["events"] = events   // K1.5: each event heard, by its word
        return row
    }
}

/// The frame's own log, beside the engine's (`Library/Application Support/Whoosh/Core/frame.log`; a test copy: its run folder's `core/`, as
/// CorePlace decides): one line per change of the system's block (PhoneSystemBlock), at most `keep` lines kept. Written on a utility queue, so a
/// layout pass never waits on the disk; the outcome goes back to the main actor.
enum PhoneFrameLog {
    static let keep = 200
    private static let queue = DispatchQueue(label: "whoosh.frame-log", qos: .utility)

    static func url() -> URL {
        CorePlace.current(env: ProcessInfo.processInfo.environment).dataDir.appendingPathComponent("frame.log", isDirectory: false)
    }

    static func append(_ line: String) {
        let target = url()
        queue.async {
            let outcome = write(line, to: target)
            Task { @MainActor in PhoneSystemBlock.logged(ok: outcome == nil, error: outcome ?? "") }
        }
    }

    /// Appends one line and keeps the last `lines` (frame.log: `keep`; ui.log: UI_LOG_KEEP); nil when written, else the error's class word.
    static func write(_ line: String, to url: URL, keeping lines: Int = PhoneFrameLog.keep) -> String? {
        do {
            try FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
            var kept: [Substring] = []
            if FileManager.default.fileExists(atPath: url.path) {
                kept = try String(contentsOf: url, encoding: .utf8).split(separator: "\n", omittingEmptySubsequences: true)
            }
            kept.append(Substring(line))
            if kept.count > lines { kept.removeFirst(kept.count - lines) }
            try (kept.joined(separator: "\n") + "\n").write(to: url, atomically: true, encoding: .utf8)
            return nil
        } catch {
            return String(describing: type(of: error))
        }
    }
}
