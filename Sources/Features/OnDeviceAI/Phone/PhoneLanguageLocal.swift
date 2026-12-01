#if os(iOS)
import Foundation

/// UNIT LM1 S2 (the lead's design of 29 Nov 2026, S2a): the `LocalModel` the engine calls for the Writer's on-demand jobs on the iPhone
/// (engine on_device_writer.rs). Apple Intelligence first, as the Mac's engine (OnDeviceSetup.engine), when the phone has it and it is on: it costs
/// no download and no memory of ours; else the downloaded model (MlxBackend over the page's installer). `generate` is called on the engine's
/// reply thread and blocks there (OnDeviceTextEngine.respondBlocking), never on the main thread. A refusal comes back in its own words.
final class PhoneLanguageLocal: LocalModel, @unchecked Sendable {
    let engine: OnDeviceTextEngine
    private let model: PhoneMlxBackend
    private let apple: any TextBackend

    init(installer: ModelInstaller, apple: any TextBackend) {
        // S3a: the phone's idle time, and the search model let go before each load of this one (PhoneModelTurn)
        let model = PhoneMlxBackend(installer: installer, idleSeconds: WhooshConstants.LM_PHONE_IDLE_UNLOAD_S, beforeLoad: { await PhoneModelTurn.beforeLanguageLoad() })
        PhoneModelTurn.shared.hold(model)
        self.model = model
        self.apple = apple
        engine = OnDeviceTextEngine(backends: [apple, model])
    }

    /// One answer, and ONE ui.log line for it, numbers and codes only (never a word of the mail, the prompt or the draft): who answered (`by=model`
    /// the downloaded model, `by=apple` Apple Intelligence, `by=unknown` when neither can be told), the tokens asked (the answer's ceiling) and the prompt's and the written tokens, the
    /// load and the first chunk in ms, the whole call in ms, the app's memory footprint in MB as the system counts it, the outcome.
    func generate(prompt: String, maxTokens: UInt32) throws -> String {
        let t0 = ProcessInfo.processInfo.systemUptime
        let appleFirst = apple.availability().isReady   // the engine asks Apple Intelligence first when it is ready
        _ = model.figures.take()   // a figure left by an earlier call is not this answer's
        var outcome = "ok"
        defer {
            let ms = Int(((ProcessInfo.processInfo.systemUptime - t0) * 1000).rounded())
            let f = model.figures.take()
            // who answered: the downloaded model's figures say it; else Apple Intelligence when it was ready and the answer came; else unknown
            let by = f != nil ? "model" : (appleFirst && outcome == "ok" ? "apple" : "unknown")
            let (load, first, tokens) = (f?.loadMs ?? 0, f?.firstMs ?? -1, f?.tokens ?? -1)
            let (asked, inTokens, mem, end) = (Int(maxTokens), f?.promptTokens ?? -1, PhoneMlxFigures.footprintMB(), outcome)
            DispatchQueue.main.async { MainActor.assumeIsolated { PhoneActLog.searchRest("ui: lm by=\(by) asked=\(asked) prompt_tokens=\(inTokens) tokens=\(tokens) load_ms=\(load) first_ms=\(first) ms=\(ms) mem_mb=\(mem) outcome=\(end)") } }   // the log's one writer (unit Q1)
        }
        do { return try engine.respondBlocking(prompt: prompt, maxTokens: Int(maxTokens)) }
        catch let e as LocalModelError {
            if case .failed = e { outcome = "failed" } else { outcome = "refused" }
            throw CoreError.Unexpected(reasonWords: e.description)
        }
        catch { outcome = "failed"; throw error }
    }

    /// Apple Intelligence as this copy meets it: the rig's armed one on a test copy (RigFixture), else the system's.
    static func apple() -> any TextBackend { RigFixture.load()?.apple ?? AppleIntelligenceBackend() }
}
#endif
