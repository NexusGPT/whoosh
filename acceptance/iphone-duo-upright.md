# Acceptance: duo-opened-upright (the iPhone Duo opened and turned upright, screen O4)

Surface: `duo-opened-upright` (docs/surfaces/duo-opened-upright.md), part `duo-upright` of the iPhone build (docs/lane-dag.json). Plan item `mobile-duo-upright`.
These are the owner's words for this surface, copied from the build plan and the design record, not written by a seat.

## The owner's words

- On the layout and the look: "we end up with a mix of mauil frame and one field. Isn't that the answer ?" (layout D) and "S1 is fine" (18 Nov 2026).
- On the Duo drawings: "ok good for design" (18 Nov 2026, the accepted page iphone-duo-s1, O4: "Opened and turned upright: read above the fold, touch below").
- On the Duo rules: "remember the rules for duo" and, 20 Nov 2026 08:2x, "go hard. Aim is to finish by 1pm".
- On branding: "Same branding please".

## What the owner sees

| step | screen | the owner does | the owner sees |
|---|---|---|---|
| P10.9 | O4 | holds the opened Duo upright | the open mail in the upper half, the list in the lower half, the bars across the top and the foot, no side column |
| P10.9 | O4 | taps another row of the list | that mail replaces the one above; both halves stay |
| P10.9 | O4 | turns the Duo to landscape and back | the mail he had selected is still the one open (written, not driven: needs two launches, RIG_SPACE=669x951 then 951x669) |

## Driven check

`checks/duoupright-check.py` (line `duoupright` of `checks/iphone/duoupright.check`), run with RIG_SPACE=669x951. Its cases and broken copies are the MUTANTS table `python3 checks/duoupright-check.py --selftest` prints.
Met when it ends `N checks, 0 failed, 0 not judged` on the hidden test phone and the lead has read the picture against the accepted drawing O4.
