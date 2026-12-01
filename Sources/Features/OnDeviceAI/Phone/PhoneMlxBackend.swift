#if os(iOS)
import Foundation
#if canImport(MLXLLM)
import MLX
import MLXHuggingFace
import MLXLLM
import MLXLMCommon
import Tokenizers
#endif

/// UNIT LM1 S3a and S4 (the lead's grant of 29 Nov 17:1x: the Mac's MlxBackend stays byte for byte as it is): the downloaded model as the
/// phone runs it, the Mac's MlxBackend's way (the verified files only, the damaged-weights check, MLX's failure guard) plus what the phone
/// needs: its own idle time (LM_PHONE_IDLE_UNLOAD_S), a hook before each load (the search model goes first: one model at a time), an unload
/// now (the memory warning), and the figures of each answer for its ui.log line, numbers only.
final class PhoneMlxBackend: TextBackend, @unchecked Sendable {
    let name = Words.text("Language model")
    let installer: ModelInstaller
    let figures = PhoneMlxFigures.Box()
    private let idleSeconds: Int
    private let beforeLoad: @Sendable () async -> Void
    #if canImport(MLXLLM)
    private struct Loaded: @unchecked Sendable { let container: ModelContainer }
    private let residency: ModelResidency<Loaded>
    #endif

    init(installer: ModelInstaller, idleSeconds: Int, beforeLoad: @escaping @Sendable () async -> Void) {
        self.installer = installer; self.idleSeconds = idleSeconds; self.beforeLoad = beforeLoad
        #if canImport(MLXLLM)
        residency = ModelResidency<Loaded>(idleSeconds: idleSeconds, onUnload: { MLX.Memory.clearCache() })
        #endif
    }

    func availability() -> LocalModelAvailability {
        switch installer.state {
        case .ready: return .ready
        default: return .unavailable(reason: SAIPhoneModelWords.getTheModel)   // the phone's own sentence, no Mac word
        }
    }

    /// The model leaves memory now (after an answer in flight); the next answer loads it again.
    @discardableResult func unloadNow() async -> Bool {
        #if canImport(MLXLLM)
        return await residency.holder.unloadNow()
        #else
        return false
        #endif
    }

    func respond(prompt: String, maxTokens: Int) async throws -> String {
        PhoneModelTurn.shared.answerBegan()   // S3c: a search's meaning part waits for this answer's end
        holdIndexForAnswer(on: true)          // S3b: the index holds for this answer's time (the engine's count); let go on every exit below
        defer { holdIndexForAnswer(on: false); PhoneModelTurn.shared.answerEnded() }
        let weights = installer.directory.appendingPathComponent("model.safetensors")
        if let problem = SafetensorsCheck.problem(in: weights) {
            let reason = Words.text("%@ Set up on-device AI again to download a fresh copy.", problem)
            installer.markCorrupt(reason)
            throw LocalModelError.unavailable(reason)
        }
        do { return try await generate(prompt: prompt, maxTokens: maxTokens) }
        catch let e as LocalModelError { throw e }
        catch { throw LocalModelError.failed(Words.text("The on-device model could not answer: %@", error.localizedDescription)) }
    }

    #if canImport(MLXLLM)
    private func generate(prompt: String, maxTokens: Int) async throws -> String {
        let directory = installer.directory, before = beforeLoad, box = figures
        let t0 = ProcessInfo.processInfo.systemUptime
        let loadMs = PhoneMlxFigures.Box()   // the load's own time, when this call loads the model
        let load: @Sendable () async throws -> Loaded = {
            await before()
            let l0 = ProcessInfo.processInfo.systemUptime
            let made = Loaded(container: try await LLMModelFactory.shared.loadContainer(from: directory, using: #huggingFaceTokenizerLoader()))
            loadMs.put(PhoneMlxFigures(loadMs: Int(((ProcessInfo.processInfo.systemUptime - l0) * 1000).rounded())))
            return made
        }
        MLXFailureGuard.install()   // hid-ai round 4 (hid-search F6): a GPU timeout is recorded, never fatal
        return try await residency.use(load: load) { loaded in
            let session = ChatSession(loaded.container, generateParameters: GenerateParameters(maxTokens: maxTokens, temperature: 0.3))
            let mark = MLXFailureGuard.failures
            var f = PhoneMlxFigures(loadMs: loadMs.take()?.loadMs ?? 0)
            var text = ""
            for try await part in session.streamDetails(to: prompt) {   // the first chunk's time and the library's own token counts
                switch part {
                case .chunk(let c):
                    if f.firstMs < 0 { f.firstMs = Int(((ProcessInfo.processInfo.systemUptime - t0) * 1000).rounded()) }
                    text += c
                case .info(let info): f.tokens = info.generationTokenCount; f.promptTokens = info.promptTokenCount
                default: break
                }
            }
            box.put(f)
            let answer = text.trimmingCharacters(in: .whitespacesAndNewlines)
            do { try MLXFailureGuard.check(since: mark) }   // the library failed while answering (a Metal command buffer, GPU timeout): this answer is not kept
            catch let failure as EmbedStepFailure { throw LocalModelError.failed(Words.text("The on-device model could not answer: %@", failure.detail)) }
            return answer
        }
    }
    #else
    private func generate(prompt: String, maxTokens: Int) async throws -> String {
        throw LocalModelError.unavailable(Words.text("This build of Whoosh does not include the on-device language runtime yet."))
    }
    #endif
}

/// What one answer of the downloaded model measured, numbers only: the load in ms (0 when it was loaded already), the first chunk in ms from the
/// call, the prompt's tokens and the tokens written (the library's own counts), -1 where nothing was measured.
struct PhoneMlxFigures: Sendable, Equatable {
    var loadMs = 0
    var firstMs = -1
    var promptTokens = -1
    var tokens = -1

    /// The last answer's figures, written by the answering task and taken by the caller once.
    final class Box: @unchecked Sendable {
        private let lock = NSLock()
        private var last: PhoneMlxFigures?
        func put(_ f: PhoneMlxFigures) { lock.withLock { last = f } }
        func take() -> PhoneMlxFigures? { lock.withLock { defer { last = nil }; return last } }
    }

    /// The app's memory footprint in MB as the system counts it (task_vm_info phys_footprint), -1 when the system gives none.
    static func footprintMB() -> Int {
        var info = task_vm_info_data_t()
        var count = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<integer_t>.size)
        let r = withUnsafeMutablePointer(to: &info) { $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) { task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count) } }
        return r == KERN_SUCCESS ? Int(info.phys_footprint / 1_048_576) : -1
    }
}
#endif
