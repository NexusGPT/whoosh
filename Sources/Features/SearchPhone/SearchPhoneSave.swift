import Foundation

/// Keep a search as a smart folder (JOURNEYS J2.5), and the meaning model's line and door (J2.1, J5.4).
/// The core saves the folder (`Command.saveSmartFolder`); its refusal is said in the name card in the core's own words.
@MainActor
extension SearchPhoneModel {
    /// Only a search with words, filters or both, and results on screen, can be kept (the drawing's no-match screen has no Save).
    var canSave: Bool { active && !results.isEmpty && !ruleWords.isEmpty && !showsNoMatch }      // as soon as rows for the words are listed (a newer answer on its way keeps them)

    /// Save: the sheet "Save as smart folder" opens over the list (screen 22).
    @discardableResult
    public func startSaving() -> Bool {
        settle()
        guard canSave else { return false }
        menu = nil
        naming = true; name = ""; fieldSays = ""; savedAs = nil
        return true
    }

    @discardableResult
    public func cancelNaming() -> Bool {
        guard naming else { return false }
        naming = false; name = ""; fieldSays = ""
        return true
    }

    /// Save in the name card. An empty name, a mailbox's name and a name already taken are refused in words; the card stays open.
    @discardableResult
    public func confirmName() -> Bool {
        guard naming else { return false }
        let n = name.trimmingCharacters(in: .whitespacesAndNewlines)
        if n.isEmpty { fieldSays = Words.text("Give the folder a name"); return true }
        if app.counts.mailboxes.keys.contains(where: { $0.caseInsensitiveCompare(n) == .orderedSame }) { fieldSays = Words.text("the name exists already"); return true }
        let rule = ruleWords
        do {
            _ = try app.core.run(command: .saveSmartFolder(name: n, ruleWords: rule))
        } catch CoreError.Invalid(_, let words) {
            fieldSays = words; return true
        } catch CoreError.Action(let failure) {
            fieldSays = failure.reasonWords; return true
        } catch {
            fieldSays = "\(error)"; return true
        }
        app.lastFailure = nil
        app.refresh()
        remember(rule)
        folders = app.core.smartFolders()
        naming = false; name = ""; fieldSays = ""; savedAs = n
        return true
    }

    /// A smart folder's count at the right of its line (frame 18): the core's own figure the Mac's sidebar and saved-search lines read
    /// (`smart_folder/<id>/count`); nil when the core serves none.
    func folderCount(_ id: String) -> String? {
        SearchPhoneJob.folderCounts[id].map { IndexProgress.number($0) }   // Q1.5: read by the open's job (folderCountRead), never in the idle list's body
    }

    nonisolated static func folderCountRead(_ core: WhooshCore, _ id: String) -> Int? { core.state(path: "smart_folder/\(id)/count").flatMap { Int($0) } }

    // MARK: the meaning model

    /// Where the meaning model stands: the AI setup's one read model, the same need the Mac's line reads.
    var meaning: AINeedStatus { AISetupStatus.shared.status(.meaning) }

    /// The line shows while the field holds words or filters and the model is not usable (missing, downloading or failed).
    var meaningLineVisible: Bool { active && !isIdleInput && !meaning.usable }

    /// The line, in words for the phone. A model that is simply missing says so for this phone; a download, a failure or a refusal
    /// speaks in the AI setup's own sentence.
    var meaningWords: String {
        let x = meaning
        if x.state == .missing && x.reason == "meaning-missing" { return Words.text("Search by meaning is off: the search model is not on this iPhone.") }
        return x.words
    }

    /// The one-line notice's sentence: while the model is simply missing, a short sentence (the long one is the accessibility hint); else the AI setup's own words.
    var meaningShortWords: String {
        let x = meaning
        if x.state == .missing && x.reason == "meaning-missing" { return Words.text("Search by meaning is off") }
        return x.words
    }
    var meaningOneLine: Bool { meaning.state == .missing && meaning.reason == "meaning-missing" }

    /// UNIT M1.5: nil when the meaning search ran (the model usable, the index whole); else what stands in its way, in words: the model not on this iPhone,
    /// its download's figures, the kept sentence of a stop, waiting for Wi-Fi, or the index still being built (the Mac's sentence). The door is the meaning
    /// line's (`pressDoor`), drawn while the model is not usable.
    var meaningNotRun: String? {
        let x = meaning
        if !x.usable {
            #if os(iOS)
            if MeaningModelPhone.shared.waitingForWifi { return Words.text("The search model waits for Wi-Fi") }
            #endif
            return x.state == .missing && x.reason == "meaning-missing" ? Words.text("Search by meaning is off") : x.words
        }
        return SearchResultsList.indexLine(MeaningSearch.status)
    }

    /// The door's label: "Download model", or "Retry" after a failure.
    var meaningButton: String { AISetupMarkText.button(.meaning, .consequence, meaning) }

    /// The door: the AI setup's own fix for the meaning need (`AISetupDoors.fix`), the call the Mac's line makes.
    @discardableResult
    public func pressDoor() -> Bool {
        guard meaningLineVisible, meaning.state != .working else { return false }
        doorTaps += 1
        AISetupDoors.fix(.meaning)
        return true
    }
}
