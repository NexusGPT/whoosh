#if os(iOS)
import AppIntents

/// The package's App Intents, named for the app target: the phone app's `AppIntentsPackage` lists this type in `includedPackages`
/// (apps/ios/App/WhooshPhoneApp.swift, in _captures/intents/outside-owns.patch). Without it the build tools look for intents in the app target only.
public struct IntentsPhonePackage: AppIntentsPackage {}
#endif
