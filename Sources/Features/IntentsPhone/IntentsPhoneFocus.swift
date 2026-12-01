#if os(iOS)
import AppIntents

/// One of the owner's accounts, as the Focus filter's picker shows it. The id is the core's account id, stable across launches.
struct FocusAccountEntity: AppEntity {
    static let typeDisplayRepresentation = TypeDisplayRepresentation(name: "Account")
    static let defaultQuery = FocusAccountQuery()

    var id: String
    var name: String
    var address: String

    var displayRepresentation: DisplayRepresentation {
        DisplayRepresentation(title: "\(name)", subtitle: "\(address)")
    }
}

/// The accounts the core holds, read through the one account directory (AccountBook) on the main actor.
struct FocusAccountQuery: EntityQuery {
    func entities(for identifiers: [String]) async throws -> [FocusAccountEntity] {
        await MainActor.run { IntentsPhoneAccounts.entities(for: identifiers) }
    }

    func suggestedEntities() async throws -> [FocusAccountEntity] {
        await MainActor.run { IntentsPhoneAccounts.all() }
    }
}

@MainActor
enum IntentsPhoneAccounts {
    static func all() -> [FocusAccountEntity] {
        AccountBook.shared.accounts().map { FocusAccountEntity(id: $0.id, name: $0.name, address: $0.address) }
    }

    static func entities(for ids: [String]) -> [FocusAccountEntity] {
        let wanted = Set(ids)
        return all().filter { wanted.contains($0.id) }
    }
}

/// The Focus filter (screen 72): while the Focus is on, only these accounts notify. The system calls `perform` when the Focus turns on with the owner's
/// choice and when it turns off with none, so an empty list clears the filter (IntentsFocusStore). The notice decision reads the store.
struct WhooshFocusFilter: SetFocusFilterIntent {
    static let title: LocalizedStringResource = "Accounts"
    static let description = IntentDescription("Only these accounts notify while this Focus is on.")

    @Parameter(title: "Accounts", default: [])
    var accounts: [FocusAccountEntity]

    var displayRepresentation: DisplayRepresentation {
        DisplayRepresentation(title: "Accounts", subtitle: "\(accounts.map(\.name).joined(separator: ", "))")
    }

    init() {}

    func perform() async throws -> some IntentResult {
        IntentsFocusStore.shared.set(accounts.map(\.id))
        return .result()
    }
}
#endif
