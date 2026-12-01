#if os(iOS)
import Foundation
import UIKit

/// UNIT LM1 S3a (the lead's order of 29 Nov 2026, the memory rule WITHOUT the engine's index hold): one model in memory at a time on the phone.
/// - Before the language model loads (PhoneMlxBackend's `beforeLoad`), the search model leaves memory (MeaningSearch.unloadNow; an embed in flight
///   ends first, then it goes).
/// - At the system's memory warning, both leave memory: each now, or at the end of the use running now (an answer in flight is finished, never
///   cut). The next "Write a draft" or the next search loads its model again, as its first use did.
/// - The language model's own idle time is LM_PHONE_IDLE_UNLOAD_S (PhoneLanguageLocal).
/// - Step S3c: the idle language model leaves before the search model is used; a query's vector waits for an answer in flight (PhoneEmbedderTurn).
/// What it leaves to step S3b: the index steps the engine starts during an answer (the engine's hold for the answer's time).
final class PhoneModelTurn: @unchecked Sendable {
    static let shared = PhoneModelTurn()
    private let lock = NSLock()
    private var watching = false
    private var language: PhoneMlxBackend?
    /// S3c: the answers of the downloaded model in flight (PhoneMlxBackend.respond), and their end announced to a waiting search.
    private let answers = NSCondition()
    private var answering = 0

    /// The downloaded model's backend, the one the memory warning lets go (PhoneLanguageLocal sets it).
    func hold(_ backend: PhoneMlxBackend) { lock.withLock { language = backend } }

    /// The launch (PhoneLanguageModel.launch): the system's memory warning watched, once.
    func watch() {
        let first = lock.withLock { () -> Bool in defer { watching = true }; return !watching }
        guard first else { return }
        _ = NotificationCenter.default.addObserver(forName: UIApplication.didReceiveMemoryWarningNotification, object: nil, queue: nil) { [weak self] _ in
            guard let self else { return }
            Task.detached(priority: .userInitiated) { await self.unloadBoth() }
        }
    }

    /// Before the language model loads: the search model goes first.
    static func beforeLanguageLoad() async { _ = await MeaningSearch.unloadNow() }

    /// S3c: an answer of the downloaded model begins and ends (PhoneMlxBackend.respond brackets it).
    func answerBegan() { answers.lock(); answering += 1; answers.unlock() }
    func answerEnded() { answers.lock(); answering -= 1; answers.broadcast(); answers.unlock() }

    /// S3c, before the search model is used (PhoneEmbedderTurn, on the engine's threads): a query's vector first waits for the end of an answer in
    /// flight; then the idle language model leaves (nothing when none is loaded), so the search model loads alone.
    func beforeSearchUse(waitForAnswer: Bool) {
        if waitForAnswer {
            answers.lock()
            while answering > 0 { answers.wait() }
            answers.unlock()
        }
        guard let backend = lock.withLock({ language }) else { return }
        let done = DispatchSemaphore(value: 0)
        Task.detached { _ = await backend.unloadNow(); done.signal() }
        done.wait()
    }

    /// The memory warning: the search model and the language model both go.
    func unloadBoth() async {
        _ = await MeaningSearch.unloadNow()
        if let backend = lock.withLock({ language }) { _ = await backend.unloadNow() }
    }
}
#endif
