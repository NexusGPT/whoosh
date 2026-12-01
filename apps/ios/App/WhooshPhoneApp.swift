import AppIntents
import Foundation
import SwiftUI
import UserNotifications
import WhooshUI

/// The app delegate has one job: it is the notification centre's delegate from the first moment of the launch, so a tap on a mail notification that
/// starts the app reaches the phone router. Setting a delegate asks for nothing: the permission is asked on the Welcome notification step, never here.
final class WhooshPhoneAppDelegate: NSObject, UIApplicationDelegate {
    func application(_ application: UIApplication, didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]? = nil) -> Bool {
        UNUserNotificationCenter.current().delegate = NotificationTapDelegate.shared
        PhoneIndexTasks.register()   // unit IX1b: the index's two background tasks, registered before the launch ends (BGTaskScheduler.h)
        return true
    }
}

/// The package's App Intents (Siri, Shortcuts, the Focus filter: IntentsPhone in WhooshUI) are named here so the build tools find them
/// (intents part, round 6).
struct WhooshPhoneIntents: AppIntentsPackage {
    static var includedPackages: [any AppIntentsPackage.Type] { [IntentsPhonePackage.self] }
}

/// The iPhone shell: nothing but the scene. Everything else lives in the WhooshUI package.
@main
struct WhooshPhoneApp: App {
    @UIApplicationDelegateAdaptor(WhooshPhoneAppDelegate.self) private var delegate

    init() {
        #if DEBUG
        // Root round 16y: a test copy's output is written line by line. The rig sends it to a file (`--stdout=$APPLOG`, scripts/iphone-rig.sh), where it
        // is block-buffered, and ends the app by `terminate`: the stack's change print (PhoneRootStack.swift) never reached /tmp/wrig-app.log.
        setvbuf(stdout, nil, _IOLBF, 0)
        #endif
        PhoneActLog.markInit()   // unit U2: the end of the app's init, the start line's first mark (ui.log)
    }

    var body: some Scene { WhooshScene() }
}
