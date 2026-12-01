# Whoosh beside another app on the iPhone Duo (M9)

Owner's picks for the surface, 18 Nov 2026: layout D and look S1; accepted drawing M9 (18 Nov 2026): "Two apps on the opened screen: Whoosh on the left, its keys on its outer side". Apple: "each one places controls along its outer edge, so the left app has controls on the left."

Check: `checks/duosplitapp-check.py` (line `duosplitapp` in checks/iphone/duosplitapp.check), run by the lead twice at a half's space, with RIG_OUTER_EDGE=leading then trailing.

Finish lines
- The closed arrangement (the one stack) shows in the half.
- The key column stands on the injected outer edge (leading: left side; trailing: right side) and the app's box stands on the other side of it.
- The first key, clicked once, opens its screen.
- Every broken copy in the check's MUTANTS table was seen red in `--selftest`.
