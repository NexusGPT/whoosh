import UIKit
import UniformTypeIdentifiers

/// Share to Whoosh (screen 71). It draws nothing: it copies each shared file into the app's hand-off folder (ShareHandoff), opens the app on
/// `whoosh://share/<id>`, and ends. The app answers with its own New message, with each file as a tile. Nothing leaves the phone.
final class ShareViewController: UIViewController {
    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .clear
        handOver()
    }

    private func handOver() {
        let providers = (extensionContext?.inputItems as? [NSExtensionItem] ?? []).flatMap { $0.attachments ?? [] }.prefix(ShareHandoff.maxFiles)
        guard !providers.isEmpty, let share = ShareHandoff.begin() else { finish(); return }
        let tally = Tally()
        let group = DispatchGroup()
        for (slot, provider) in providers.enumerated() {   // the slot is the place in the share, taken here, in order
            group.enter()
            let type = provider.registeredTypeIdentifiers.first(where: { UTType($0)?.conforms(to: .data) == true }) ?? UTType.item.identifier
            // the system's copy lives only until this block returns: the file is copied into the hand-off folder inside it
            provider.loadFileRepresentation(forTypeIdentifier: type) { url, _ in
                if let url, ShareHandoff.put(url, into: share.dir, slot: slot) { tally.add() }
                group.leave()
            }
        }
        group.notify(queue: .main) { [weak self] in
            // the queue is the main one; the compiler cannot see it from a @Sendable block
            MainActor.assumeIsolated {
                guard let self else { return }
                if tally.count > 0, let link = ShareHandoff.link(share.id) { self.open(link) }
                self.finish()
            }
        }
    }

    /// A share extension has no door to its app but the responder chain (NSExtensionContext.open serves widgets only).
    private func open(_ url: URL) {
        var responder: UIResponder? = self
        while let r = responder {
            if let app = r as? UIApplication { app.open(url, options: [:], completionHandler: nil); return }
            responder = r.next
        }
    }

    private func finish() { extensionContext?.completeRequest(returningItems: nil, completionHandler: nil) }
}

/// The count of files copied, written from the system's callback queue.
private final class Tally: @unchecked Sendable {
    private let lock = NSLock()
    private var n = 0
    func add() { lock.lock(); n += 1; lock.unlock() }
    var count: Int { lock.lock(); defer { lock.unlock() }; return n }
}
