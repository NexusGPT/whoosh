import Foundation

/// UNIT R2 (the lead's order of 28 Nov, a MEASURE ONLY; the owner; unit R1 on a device: a slow act is ONE long pass):
/// WHICH BODIES RAN IN A PASS, and how many times. Each named body's first line is `let _ = PhoneBodies.ran(.<name>)`: one Int added in a table
/// preallocated once, no string, no clock, no allocation, and nothing observed (a plain static no view reads). The turn's table is closed where
/// the frame's door closes the turn (PhoneFrameLoop.closeTurn, through PhoneFrameRounds.endTurn): the launch's first turn and the heaviest turn
/// (the most body runs) are kept, then the turn's table goes back to zero. Served on rows iphone-frame.loop (`bodies_first`, `bodies_heavy`)
/// and on the log (` bodies=<name>:<n>,...`, the five most run). Plain Swift: the phone parts that count compile for the Mac too, where the
/// turn is never closed (the counts only add; nothing reads them there).
enum PhoneBody: Int, CaseIterable {
    case root, foot, column, keycap, topline, inbox, list, row, thread, convo, message, mailbody, paper,
         search, results, idle, srow, sbar, mailboxes, mbrow, panes, listpane, reply, composer,
         field, findfield, title, summary, swipe, tabs,   // unit S9.5
         inboxline, mbmade,   // unit S13.2: an inbox line's body; a Mailboxes screen made (its appear)
         rootstack   // unit L2.2: PhoneRootStack's body

    /// The code word the log and the row say (the case's own name).
    var word: StaticString {
        switch self {
        case .root: return "root"
        case .foot: return "foot"
        case .column: return "column"
        case .keycap: return "keycap"
        case .topline: return "topline"
        case .inbox: return "inbox"
        case .list: return "list"
        case .row: return "row"
        case .thread: return "thread"
        case .convo: return "convo"
        case .message: return "message"
        case .mailbody: return "mailbody"
        case .paper: return "paper"
        case .search: return "search"
        case .results: return "results"
        case .idle: return "idle"
        case .srow: return "srow"
        case .sbar: return "sbar"
        case .mailboxes: return "mailboxes"
        case .mbrow: return "mbrow"
        case .panes: return "panes"
        case .listpane: return "listpane"
        case .reply: return "reply"
        case .composer: return "composer"
        case .field: return "field"
        case .findfield: return "findfield"
        case .title: return "title"
        case .summary: return "summary"
        case .swipe: return "swipe"
        case .tabs: return "tabs"
        case .inboxline: return "inboxline"
        case .mbmade: return "mbmade"
        case .rootstack: return "rootstack"
        }
    }
}

/// UNIT L2.2: the start's points that are a moment (the two counts are read where they are kept).
enum PhoneStartMark: Int, CaseIterable { case keptBegin, keptEnd, settle, land, list }

@MainActor
enum PhoneBodies {
    private static let names = PhoneBody.allCases.count
    private static var now = [Int](repeating: 0, count: names)
    private static var first = [Int](repeating: 0, count: names)
    private static var heavy = [Int](repeating: 0, count: names)
    private static var nowTotal = 0
    private static var heavyTotal = 0
    private(set) static var firstKept = false
    /// Unit S13.2: the turn's distinct frame contexts handed (PhoneFrame's `.onChange(of: ctx)`) and the side pane's appears, kept with the
    /// heaviest turn. Plain Ints, no clock, nothing observed.
    private static var frameValues = 0, sideAppears = 0, heavyFrameValues = 0, heavySideAppears = 0
    static func frameValue() { frameValues &+= 1 }
    static func sideAppeared() { sideAppears &+= 1 }

    /// A named body ran once more in this turn: one Int added (two with the turn's total).
    /// T6.1: the turn's last body, stamped only in a turn already armed by a mark: one Bool read otherwise, no clock, no allocation.
    static func ran(_ b: PhoneBody) { now[b.rawValue] &+= 1; nowTotal &+= 1; if PhoneActMarks.armed { PhoneActLog.mark(.lastBody) } }

    /// The turn closing is the launch's first turn (W1's own test, PhoneFrameLoop.closeTurn): its table kept.
    static func keepFirst() {
        for i in 0..<names { first[i] = now[i] }
        firstKept = true
    }

    /// The turn closed: the heaviest so far (most body runs) kept, then the turn's table back to zero.
    static func endTurn() {
        if nowTotal > heavyTotal {
            for i in 0..<names { heavy[i] = now[i] }
            heavyTotal = nowTotal; heavyFrameValues = frameValues; heavySideAppears = sideAppears
        }
        frameValues = 0; sideAppears = 0   // S13.2: each turn counts its own
        guard nowTotal > 0 else { return }
        for i in 0..<names where now[i] != 0 { now[i] = 0 }
        nowTotal = 0
    }

    /// The heaviest turn's table back to zero (test copies, at each read of the row, with W1's).
    static func resetHeavy() {
        for i in 0..<names where heavy[i] != 0 { heavy[i] = 0 }
        heavyTotal = 0; heavyFrameValues = 0; heavySideAppears = 0
    }

    /// The log's word for the stall line and the slow act line (the turn now, before it closes): the five names most run, ` bodies=a:n,b:n`;
    /// nothing when no named body ran. Strings are made here only, at a line's write.
    static var word: String { words(now) + turnWord }

    /// Unit S13.2: ` frame_values=N side_appeared=N`, numbers only; nothing in a turn that holds none.
    private static var turnWord: String { frameValues == 0 && sideAppears == 0 ? "" : " frame_values=\(frameValues) side_appeared=\(sideAppears)" }

    /// The start line's word: the launch's first turn's once kept, else the turn now (the line is written at that turn's end).
    static var startWord: String { words(firstKept ? first : now) + startMarks }

    // UNIT L2.2 (the lead's order of 29 Nov; the owner's phone: turn=869 with list=1027, 795 ms after the scene the code cannot split): the start's
    // marks, ms since the process's start by the start line's own clock (PhoneActLog.sinceStart, the one read; this file reads no clock), the
    // first only; -1 for a point that has not come. Plain statics, nothing observed.
    private static var startAt = [Int](repeating: -1, count: PhoneStartMark.allCases.count)
    private static var sceneCalls = 0

    /// A start point came (PhoneFirstRows.drawKept, RootView's settle, PhoneFirstRows.landRows; the list's with the line's own `ms`): the first time only.
    static func startMark(_ m: PhoneStartMark, ms: Int? = nil) {
        guard startAt[m.rawValue] < 0 else { return }
        startAt[m.rawValue] = ms ?? PhoneActLog.sinceStart()
    }

    /// The frame's scene phase handler ran (PhoneActLog.sceneMoved); its first call is the initial phase, so the changes are the calls less one.
    static func sceneMoved() { sceneCalls &+= 1 }

    /// The start line's tail, in T6.1's form: ` marks=kept_begin:N,kept_end:N,root_bodies:N,scene_changes:N,settle:N,land:N,list:N`; `list` is the
    /// line's own list mark (handed by markList), `root_bodies` this table's start figure of PhoneRootStack's body.
    private static var startMarks: String {
        " marks=kept_begin:\(startAt[PhoneStartMark.keptBegin.rawValue]),kept_end:\(startAt[PhoneStartMark.keptEnd.rawValue]),root_bodies:\((firstKept ? first : now)[PhoneBody.rootstack.rawValue])"
            + ",scene_changes:\(max(0, sceneCalls - 1)),settle:\(startAt[PhoneStartMark.settle.rawValue]),land:\(startAt[PhoneStartMark.land.rawValue]),list:\(startAt[PhoneStartMark.list.rawValue])"
    }

    private static func words(_ table: [Int]) -> String {
        let top = (0..<names).filter { table[$0] > 0 }.sorted { table[$0] > table[$1] }.prefix(5)
        guard !top.isEmpty else { return "" }
        return " bodies=" + top.map { "\(PhoneBody.allCases[$0].word):\(table[$0])" }.joined(separator: ",")
    }

    /// `rows iphone-frame.loop`: the first turn's and the heaviest turn's runs, [[name, runs]], every name with a run, most first.
    static var fields: [String: Any] { ["bodies_first": list(first), "bodies_heavy": list(heavy), "frame_values_heavy": heavyFrameValues, "side_appeared_heavy": heavySideAppears] }

    private static func list(_ table: [Int]) -> [[Any]] {
        (0..<names).filter { table[$0] > 0 }.sorted { table[$0] > table[$1] }.map { ["\(PhoneBody.allCases[$0].word)", table[$0]] }
    }
}
