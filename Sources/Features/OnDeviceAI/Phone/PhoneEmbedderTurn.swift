#if os(iOS)
import Foundation

/// UNIT LM1 S3c (the lead's rule of 29 Nov 18:1x): the search model as the engine is handed it on the phone (MeaningSearch.sharedEmbedder), the
/// same GemmaEmbedder behind one turn of PhoneModelTurn before each use: the idle language model leaves first, so outside an answer the phone
/// never holds both; a query's vector (a typed search's meaning part) waits for the end of an answer in flight, while the search shows the state
/// it shows while the model loads (stage "words"). Index steps during an answer stay step S3b's (the engine's hold): they do not wait here.
/// Every call runs on the engine's threads, never on the main thread.
final class PhoneEmbedderTurn: Embedder, ModelFolderNaming, @unchecked Sendable {
    let inner: any Embedder
    init(inner: any Embedder) { self.inner = inner }

    /// The folder the weights load from (the engine's piece counter reads it), the inner model's.
    var modelFolder: String { (inner as? ModelFolderNaming)?.modelFolder ?? "" }

    func dimension() -> UInt32 { inner.dimension() }

    func embed(texts: [String]) throws -> [[Float]] {
        PhoneModelTurn.shared.beforeSearchUse(waitForAnswer: false)
        return try inner.embed(texts: texts)
    }

    func embedQuery(text: String) throws -> [Float] {
        PhoneModelTurn.shared.beforeSearchUse(waitForAnswer: true)
        return try inner.embedQuery(text: text)
    }

    func embedTitled(title: String?, texts: [String]) throws -> [[Float]] {
        PhoneModelTurn.shared.beforeSearchUse(waitForAnswer: false)
        return try inner.embedTitled(title: title, texts: texts)
    }

    func embedMedia(kind: MediaKind, path: String) throws -> [Float] {
        PhoneModelTurn.shared.beforeSearchUse(waitForAnswer: false)
        return try inner.embedMedia(kind: kind, path: path)
    }
}
#endif
