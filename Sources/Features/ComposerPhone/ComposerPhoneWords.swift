import Foundation

/// Words of the phone composer that differ from the Mac's. A phone string never names a Mac key (Fn, Command, Option, Escape, Return as a key).
/// The accepted drawing gives the body field no empty-state sentence of its own, so it is the plain one.
enum ComposerPhoneWords {
    static var bodyPlaceholder: String { Words.text("Write your message.") }
}
