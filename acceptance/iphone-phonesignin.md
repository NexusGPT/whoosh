# Acceptance: the phone signs in on the provider's own page (A208)

Part phonesignin. Owner, 19 Nov 2026: [words not kept].

| # | Line | Proof | State |
|---|---|---|---|
| 1 | A Microsoft address, found on screen 6, shows the Mac's sign-in block with the Mac's words | checks/phonesignin-check.py IP-phonesignin-1 | written, not driven |
| 2 | A plain address shows no block | IP-phonesignin-2 | written, not driven |
| 3 | Sign in starts a sign-in whose authorize URL returns to `whoosh:/oauth/callback`, with a state and an S256 challenge | IP-phonesignin-3; core/crates/oauth/tests/app_return.rs | written, not driven |
| 4 | The right answer adds the account and the screen hands back, as after a password add | IP-phonesignin-4; app_return.rs | written, not driven |
| 5 | A wrong state, a cancel and a provider refusal each show words on screen 6 and add nothing | IP-phonesignin-5, -6, -7; app_return.rs | written, not driven |
| 6 | The Mac's sign-in by loopback is unchanged | core/crates/oauth/tests/flow_d14.rs and core/crates/engine/tests/realcore_s2b.rs, unchanged | written, not driven |
| 7 | No client ID, code, state, verifier or token reaches a row, a log or a test output | PhoneSignInActs.rows (presence only); app_return.rs prints none | written, not driven |

Outside the code (the owner): the app's registration at Microsoft lists the return address `whoosh:/oauth/callback` (a mobile and desktop platform redirect).
