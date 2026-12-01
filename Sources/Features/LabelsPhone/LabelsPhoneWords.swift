import Foundation

/// The labels part's own lines, every one through the catalogue (`Words.text`). A name the Mac already has keeps the Mac's key
/// (LabelsWords, the three cards, the rule kinds); only the phone's own lines are here. The catalogue's translations of the keys
/// below are the lead's merge (docs/lanes/labels.md, "Words to add").
enum LabelsPhoneWords {
    // the list (screen 44)
    static var edit: String { Words.text("Edit") }
    static var done: String { Words.text("Done") }
    static func sortedBy(_ engine: String) -> String { Words.text("Sorted by %@", engine) }
    static var tabs: String { Words.text("Tabs") }
    static var yours: String { Words.text("Yours") }
    static var findKey: String { Words.text("Find a label, or New label…") }
    static var findPlaceholder: String { Words.text("Find a label") }
    static var newLabel: String { Words.text("New label") }
    static var mailboxes: String { Words.text("Mailboxes") }
    static var back: String { Words.text("Back") }
    static var moveLabel: String { Words.text("Move label") }
    static var pin: String { Words.text("Pin") }
    static var unpin: String { Words.text("Unpin") }
    static var noMatch: String { Words.text("No match") }
    static func createNamed(_ name: String) -> String { Words.text("New label “%@”", name) }

    // a label (screen 45)
    static var meaning: String { Words.text("Meaning") }
    static var preview: String { Words.text("Preview") }
    static var seeThem: String { Words.text("See who joins and leaves") }
    static var nothingChanged: String { Words.text("Nothing is changed yet.") }
    static var joins: String { Words.text("Joins") }
    static var leaves: String { Words.text("Leaves") }
    static var stays: String { Words.text("Stays") }
    static var nobodyMoves: String { Words.text("Nobody joins or leaves.") }
    static var searchKey: String { Words.text("Search or type a command") }

    // the entry rules (screen 46) and a rule line (screen 47)
    static func chain(_ n: Int) -> String { Words.text("Chain %lld", n) }
    static var addRule: String { Words.text("Add a rule") }
    static var addChain: String { Words.text("Add a chain") }
    static var removeChain: String { Words.text("Remove this chain") }
    static var aboutTheMail: String { Words.text("About the mail") }
    static func factsSet(_ n: Int) -> String { Words.text("%lld set", n) }
    static var anyOne: String { Words.text("Any") }
    static var yes: String { Words.text("Yes") }
    static var no: String { Words.text("No") }
    static func mailsPicked(_ n: Int) -> String { Words.text("These rules pick %@.", PhoneWords.count(n)) }

    // the AI sorting (screen 48)
    static var theQuestion: String { Words.text("The question") }
    static var whoDecides: String { Words.text("Who decides") }
    static var apple: String { Words.text("Apple Intelligence") }
    static func rulings(_ n: Int) -> String { Words.text("The %lld, with each ruling", n) }
    static var couldNotSort: String { Words.text("Could not sort") }

    // the exit filter
    static var pickWhere: String { Words.text("Pick where they go") }

    // saving
    static var save: String { Words.text("Save") }
    static var notNow: String { Words.text("Not now") }
    static var rerun: String { Words.text("Re-run") }
    static var fixToApply: String { Words.text("Fix the rule to apply") }
    static var nameIt: String { Words.text("Name it to create") }

    /// The percent as the slider says it ("80 %").
    static func percent(_ n: Int) -> String { "\(n) %" }

    /// The decision engine in force, by its own name: the same setting and the same words as the AI settings (SettingsPhoneAIPage.name).
    static func provider(_ p: DecisionProviderKind?) -> String {
        switch p {
        case .jev?: return Words.text("Jev")
        case .rules?: return Words.text("Rules")
        case .apple?: return Words.text("Apple Intelligence")
        default: return Words.text("Laya")
        }
    }

    /// Who sorts on THIS phone now, in the engine's own word: the quick start's reading (`WelcomeSorting.now`, WelcomePhoneWords.swift: the AI settings'
    /// engine and whether a Mac is paired). A phone that works alone with its rules reads "Rules" (the quick start says "Your rules sort your mail on
    /// this iPhone now"); the Mac's model reads its own name, Jev its own. The decision setting of the core alone says "Laya" on a phone with no Mac.
    @MainActor static func engine(_ m: AppModel) -> String {
        switch WelcomeSorting.now {
        case .rulesOnly: return provider(.rules)
        case .jev: return provider(.jev)
        case .mac: return provider(m.core.decisionModel()?.provider == .apple ? .apple : .local)
        }
    }

    /// The level the engine files a mail from: the ledger's MODEL_TRUST_LABEL, read from the generated constant, never typed.
    static var trustLevel: Int { Int((WhooshConstants.MODEL_TRUST_LABEL * 100).rounded()) }

    /// The page's one line about the level in force.
    static var trustLine: String { Words.text("The AI files a mail from %@", percent(trustLevel)) }
}

/// Choices of this part that the owner can flip with one word.
enum LabelsPhoneChoices {
    /// Q3: the line "Rules are edited on the Mac." on a label's page. The owner ruled on 19 Nov 08:46: a phone that works alone must not say it (docs/DESIGN.md `labels-edit-on-mac: drop`).
    static let editOnMacLine = false
}
