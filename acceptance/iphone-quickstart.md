# Acceptance: iPhone quick start (surface iphone-quickstart)

## The owner's words
- 18 Nov 2026: "The quick syart is shit and not consistent with mac" (the drawing's group 1, boards/iphone-screens-s1/g0.mjs).
- 18 Nov 2026: "Ok now I need you to develop, remember the rules for duo"; layout "a mix of mauil frame and one field"; look "S1 is fine"; "Same branding please".
- 18 Nov 2026: "needs to be cleaner in some screen, don't hurt readability"; "this effect needs to be 10x better (with whole movement and all)".
- 19 Nov 2026 08:46: "Ok I need to start doing test on the actual phone, probably need it on testflight"; "of course you need to add email and password entry on the phone. A phone can be standalone and connected to mac".

## What passes
- A fresh test copy starts on step 1, "Step 1 of 10"; Continue walks 1 to 8, 8a with the Mac's words; step 3 names each swipe under its sign ("Done · swipe right").
- Screen 6 "Add your mail" works: Email, a secure Password field, "The password stays in this iPhone’s Keychain.", Continue, Manual setup, and "Scan the code from your Mac".
- A wrong password reads as 6b: one plain sentence, then Details; no account is added. The right password adds the account; the inbox lists that server's mail.
- Skip at 6 shows 8c, the empty inbox with "Add account"; Add account opens screen 6.
- 6a: the camera is asked only after the tap on "Scan the code from your Mac", with the words on screen first. No account arrives from a Mac: the engine has no transfer yet (SPEC A185).
- 8b: the veil lifts as one movement over the inbox: card 200 ms, circle 480 ms, wave 720 ms (docs/CONSTANTS.md), then the bar, last.
- No phone sentence says a Mac is needed. A password never reaches a log, a row, a check's output or a picture.

## The check
- `checks/welcomephone-check.py` (IP-quickstart-1, -2, -src), line `welcomephone` of `checks/iphone/quickstart.check`.
- `checks/welcomephone-check.py --add` (IP-quickstart-3), line `welcomephone-add` (kind `s`: the real engine on the rig's loopback mail server).
- Its MUTANTS table has 28 broken copies; `--selftest` shows each RED (_captures/welcomephone/selftest.txt).
