import Foundation

/// Every line the iPhone Settings says, through the app's catalogue (`Words.text`: the key is the English text, 14 languages).
/// A name already picked is reused (SettingsPane, AISetupWords, AccountsWords); a sentence that is new is marked `new` and
/// listed in docs/lanes/settingsphone.md with its English text. A title is a noun; a setting is one plain short line.
@MainActor
enum SettingsPhoneWords {
    static func t(_ english: String) -> String { Words.text(english) }

    // names that exist
    static var title: String { t("Settings") }
    static var done: String { t("Done") }
    static var back: String { t("Back") }
    static var mail: String { t("Mail") }
    static var sync: String { t("Sync") }
    static var ai: String { t("AI") }
    static var general: String { t("General") }
    static var accounts: String { t("Accounts") }
    static var language: String { t("Language") }
    static var appearance: String { t("Appearance") }
    static var system: String { t("System") }
    static var retry: String { t("Retry") }
    static var ready: String { t("Ready") }
    static var writingModel: String { t("Writing model") }
    static var decisionModel: String { t("Decision model") }
    static var notSyncedYet: String { t("Not synced yet") }
    static var syncOwn: String { t("Latest change wins. Nothing is sent to a Whoosh server.") }
    static var jev: String { t("Jev") }
    static var rules: String { t("Rules") }
    static func theme(_ id: String) -> String {
        switch id { case "light": return t("Light"); case "dark": return t("Dark"); default: return t("Auto") }
    }
    static func accountsLead(count: Int, failing: Int) -> String { AccountsWords.lead(count: count, failing: failing) }
    static var notifications: String { AccountsWords.notifications }
    static var addAccount: String { AccountsWords.addAccount }
    static var signInAgain: String { AccountsWords.signInAgain }
    static var banners: String { AccountsWords.bannersTitle }
    static var bannersLine: String { AccountsWords.bannersLine }
    static var pause: String { AccountsWords.pauseTitle }
    static var pauseLine: String { t("Keeps the account and its mail on this iPhone, stops fetching and sending.") }
    static var byKind: String { t("By kind") }
    static var perAccount: String { t("Per account") }
    static var sound: String { t("Sound") }
    static var serversTitle: String { t("Servers and sign-in") }
    static var details: String { t("Details") }
    static var colourHeader: String { AccountsWords.colourHeader }
    static var edit: String { t("Edit") }
    static var save: String { t("Save") }
    static var signature: String { AccountsWords.signatureTitle }
    static var signatureNone: String { AccountsWords.signaturePlaceholder }
    static var cancel: String { AccountsWords.cancel }
    static var removeAccount: String { AccountsWords.removeButton }
    static var removeTitle: String { AccountsWords.removeTitle }
    static var showEmblems: String { t("Show account emblems") }
    static var undoSend: String { t("Undo send") }
    static var quickStart: String { t("Quick start") }
    static var showAgain: String { t("Show again") }
    static var noMatch: String { t("No setting matches that.") }
    static func seconds(_ n: Int) -> String { Words.text("%lld seconds", n) }
    static func version(_ v: String) -> String { Words.text("Version %@", v) }
    static var unread: String { t("Unread") }
    static var needsReply: String { t("Needs Reply") }
    static var nothing: String { t("Nothing") }

    // new sentences (the English text is the key)
    static func inSync(_ mac: String) -> String { Words.text("In sync with %@", mac) }
    static func notInSync(_ mac: String) -> String { Words.text("Not in sync with %@", mac) }
    static func lastSync(_ when: String) -> String { Words.text("Last sync %@", when) }
    static var noMac: String { t("No Mac is paired yet") }
    static var syncLine: String { t("Your settings travel between your devices, encrypted, on your own iCloud.") }
    static var syncFailed: String { t("The last sync did not finish.") }
    static var noAccount: String { t("No mail account yet.") }
    static var laya: String { t("Laya") }
    static var devices: String { t("Devices") }
    static var swipes: String { t("Swipes") }
    static var about: String { t("About") }
    static var findSetting: String { t("Find a setting") }
    static var thisIphone: String { t("This iPhone") }
    static var syncNow: String { t("Sync now") }
    static var removeFromPhone: String { t("Remove from this iPhone") }
    static func removes(_ account: String) -> String { Words.text("Removes %@ from this iPhone, with its mail and its sign-in. Nothing is deleted on the server.", account) }
    static func unsent(_ n: UInt32) -> String { Words.text("%@ not yet sent will be lost.", "\(n)") }
    static var breaksThrough: String { t("Breaks through") }
    static var quietBanner: String { t("Quiet banner") }
    static var badgeOnly: String { t("Badge only") }
    static var iconOnNotice: String { t("Icon on a notice") }
    static var accountEmblem: String { t("Account emblem") }
    static var appIcon: String { t("App icon") }
    static var emblemLine: String { t("the mailbox the mail came to") }
    static var appIconLine: String { t("the same for every mail") }
    static var badgeCounts: String { t("The badge counts") }
    static var trySwipe: String { t("Try each swipe on this row.") }
    static var iphoneSettings: String { t("iPhone Settings") }

    /// A moment as words in the language the app speaks now ("2 min ago", "il y a 2 min"): the system's formatter, no key to translate.
    static func ago(_ seconds: Int) -> String {
        let f = RelativeDateTimeFormatter()
        f.locale = Locale(identifier: Words.current)
        f.unitsStyle = .short
        f.dateTimeStyle = .named
        return f.localizedString(fromTimeInterval: -Double(max(seconds, 0)))
    }
}
