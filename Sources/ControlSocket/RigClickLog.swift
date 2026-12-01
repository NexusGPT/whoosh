import Foundation

/// A test copy only: every ax-id a check clicked, one per line, appended to the file WHOOSH_CLICK_LOG names. The lead's proof runs give one
/// file per build, so "every control clicked once" is a count: the ids the verb `targets` lists minus the ids in this file
/// (checks/control-coverage.py). Read only on a copy that has a run folder (WHOOSH_SOCKET_DIR); the owner's copy never opens the file.
/// Ids only: nothing of a mail's text.
enum RigClickLog {
    private static let path: String? = {
        #if os(macOS) || DEBUG   // root round 15e: a Release iPhone build reads no test name
        let env = ProcessInfo.processInfo.environment
        guard let run = env["WHOOSH_SOCKET_DIR"], !run.isEmpty, let p = env["WHOOSH_CLICK_LOG"], !p.isEmpty else { return nil }
        return p
        #else
        return nil
        #endif
    }()

    static func note(_ ax: String) {
        guard let path, let data = (ax + "\n").data(using: .utf8) else { return }
        if let h = FileHandle(forWritingAtPath: path) {
            h.seekToEndOfFile(); h.write(data); try? h.close()
        } else {
            FileManager.default.createFile(atPath: path, contents: data)
        }
    }
}
