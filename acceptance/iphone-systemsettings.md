# Acceptance: iphone-system-settings (Whoosh's page in the iPhone's own Settings, screen 73)

Source: docs/SPEC.md A179 and docs/IPHONE-JOURNEYS.md "P9. Set up the phone itself", step 5. These are the owner's words for this surface, copied, not written by a seat.

## The owner's words (verbatim)

- "also a settings in ios settings for mail obviously" (2026-11-18; SPEC A179)
- "Ok now I need you to develop, remember the rules for duo" (2026-11-18; the accepted build plan)
- look: "S1 is fine" (2026-11-18; docs/DESIGN.md iphone-picked-style)
- "Same branding please" (the Mac's logos and colours)

## What the owner sees (P9.5, screen 73)

| step | screen | the owner does | the owner sees |
|---|---|---|---|
| P9.5a | the iPhone's Settings › Whoosh | opens Whoosh's page | the system's rows (Siri and Search, Notifications, Background App Refresh, Mobile Data, Calendars, Camera, Photos, Local Network, Default Mail App, Language), then the section "Whoosh": the switch "Reset the first start", the line "Version" with the app's number, and the footer "Everything else lives in the app’s own Settings." |
| P9.5b | Whoosh › Settings › General | taps "iPhone Settings" | the iPhone's Settings opens on Whoosh's page (the app calls the system's open-settings address once per tap) |

The system's rows come from the app's Info.plist and capabilities (the root part's files); the section "Whoosh" is the bundle this part owns (apps/ios/SettingsBundle/Settings.bundle, 14 languages).

## Driven check

Driven check: `checks/systemsettingsphone-check.py` (IP-systemsettings-1 to 9; line `systemsettings` of checks/iphone/systemsettings.check). Its `--selftest` prints the MUTANTS table and ends `selftest: every check seen red on its mutant`. This acceptance is met when the check, run under the hidden phone rig with the welcome left, ends `9 checks, 0 failed, 0 not judged`, and the lead has read the picture of each state named in docs/lanes/systemsettings.md.
