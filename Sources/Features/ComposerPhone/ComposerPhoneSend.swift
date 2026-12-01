import Foundation
import Observation

/// Screen 43: send later. A long press on Send opens the sheet; its rows are Send now, two times, a date of the
/// owner's choice. The times are the Mac's own rules and words (`TimeInWords`): tomorrow morning and next week (the coming Monday, 08:00). A send or a schedule is recorded here with its time, so the socket can read what was picked.
@MainActor @Observable
public final class ComposerPhoneSend {
    public static let shared = ComposerPhoneSend()

    public struct Time: Identifiable, Equatable {
        public let id: Int
        let title: String
        let clock: String
        let date: Date
    }

    /// One send that left the composer: its outbox entry and the time it waits for (0: now).
    public struct Record: Equatable {
        let outboxId: String
        let atMs: Int64
    }

    public var open = false
    public private(set) var records: [Record] = []
    /// How many times the system, not this model, took the sheet away while the model held it open (read by the socket: a sheet that vanishes under a tap shows here).
    public private(set) var systemCloses = 0

    private init() {}

    func reset() { open = false }

    /// `fixture reset`: what a check read of the last session goes too (the records of what left, the count of closes the system made).
    func fixtureReset() { open = false; records = []; systemCloses = 0 }

    /// The presentation reported a dismissal the model did not ask for.
    func closedBySystem() { if open { systemCloses += 1 }; open = false }

    /// A time ahead as the frame says it (PhoneTime.ahead, one rule with the snooze sheet): today and tomorrow the time alone, then the weekday or the day with the time.
    static func ahead(_ date: Date, now: Date = Date()) -> String { PhoneTime.ahead(date, now: now, locale: Locale(identifier: Words.current)) }

    /// Tomorrow morning and next week, as the Mac computes them; index 0 and 1.
    static func times(now: Date = Date()) -> [Time] {
        let all = TimeInWords.options(now: now)
        let wanted: [(SnoozeOption.Kind, String)] = [(.tomorrowMorning, Words.text("Tomorrow morning")), (.nextWeek, Words.text("Next week"))]
        var out: [Time] = []
        for (i, w) in wanted.enumerated() {
            guard var date = all.first(where: { $0.kind == w.0 })?.when else { continue }
            // On a Sunday the Mac's "Next week" (the coming Monday) is tomorrow morning's own moment (TimeInWords.options, which ComposerSchedule.swift:14 lists as it is): the card
            // never offers one moment twice, so the later line takes the Monday after (8 days ahead it reads with its date, "30 Nov 08:00", by PhoneTime.ahead).
            if i == 1, let first = out.first, date <= first.date { date = Calendar.current.date(byAdding: .day, value: 7, to: date) ?? date }
            out.append(Time(id: i, title: w.1, clock: Self.ahead(date, now: now), date: date))
        }
        return out
    }

    /// The Mac's first line, "Later today" (ComposerSchedule.swift lists every option but the date): id 2, drawn first. Past the end of the day it is refused in a sentence, dimmed, as the Mac's.
    static func laterToday(now: Date = Date()) -> SnoozeOption? { TimeInWords.options(now: now).first { $0.kind == .laterToday } }
    static let laterTodayId = 2

    /// The long press on Send.
    @discardableResult
    func show() -> Bool {
        let cm = ComposerModel.shared
        guard cm.isOpen, !cm.isCounting else { return false }
        cm.datePicking = false; cm.dateRefusal = nil
        open = true
        return true
    }

    @discardableResult
    func now(_ m: AppModel) -> Bool {
        guard open else { return false }
        open = false
        let acted = ComposerPhoneState.shared.send(m)
        if let id = ComposerModel.shared.outboxId { records.append(Record(outboxId: id, atMs: 0)) }
        return acted
    }

    @discardableResult
    func later(_ i: Int, _ m: AppModel) -> Bool {
        if i == Self.laterTodayId {                                    // the Mac's scheduleOption: a refused line says why and keeps the sheet
            guard open, let o = Self.laterToday() else { return false }
            guard let d = o.when, o.refusal == nil else { ComposerModel.shared.dateRefusal = o.refusal; return o.refusal != nil }
            open = false; schedule(d, m); return true
        }
        guard open, let t = Self.times().first(where: { $0.id == i }) else { return false }
        open = false
        schedule(t.date, m)
        return true
    }

    /// "Pick a date…": the date line opens and closes.
    @discardableResult
    func pick() -> Bool { open ? ComposerModel.shared.toggleDatePicker() : false }

    /// The button under the date picker: a time that has passed is refused in a sentence, and the sheet stays.
    @discardableResult
    func confirmPick(_ m: AppModel) -> Bool {
        let cm = ComposerModel.shared
        guard open, cm.datePicking else { return false }
        if case .refused(let reason) = TimeInWords.validate(cm.dateChosen, now: Date()) { cm.dateRefusal = reason; return true }
        open = false
        schedule(cm.dateChosen, m)
        return true
    }

    private func schedule(_ date: Date, _ m: AppModel) {
        _ = ComposerModel.shared.schedule(date, m)
        guard case .scheduled = ComposerModel.shared.phase else { return }
        for e in m.core.outbox().reversed() {
            if case .scheduled(let at) = e.state { records.append(Record(outboxId: e.id, atMs: at)); return }
        }
    }
}
