# iPhone Duo fold band and half fold: acceptance

Surface: duo-half-folded (docs/surfaces/duo-half-folded.md). Drawn in ~/work/smart-email/docs/design/boards/iphone-duo-s1/ (O5).
The owner, 18 Nov 2026 (the Duo boards). Build plan: [words not kept].
The owner, 24 Nov 2026 11:01 to 11:05, his real iPhone Duo: [words not kept]. Ruling D1 (the lead, 24 Nov): drawings M6 (the writing desk) and M7 (the desk deck) are removed.
Check: `checks/duofold-check.py` (lines `duofold` and `duofold-flat` in checks/iphone/duofold.check), test row IP-duo-fold-1.
Run: `WHOOSH_RIG_HIDDEN=1 RIG_LEAVE_WELCOME=1 RIG_SPACE=951x669 RIG_FOLD_BAND=<X,Y,WxH> RIG_POSE=half-open DUOFOLD_BOXES=<file> sh scripts/iphone-rig.sh <app> -- python3 checks/duofold-check.py`, then the same without RIG_POSE and with `--flat`.
- O5: no key's frame meets the band; the two panes stand around it.
- D1.1: half open (the pose or the hinge partly open) draws the opened layout of its space (two-panes or upright-split); no desk, no deck, no desk key; the mail's own box is the same half open as open.
- D1.2: the half that arrives (the list) is blurred and dimmed by the hinge's angle, full at the first partly open angle, zero fully open; the closed screen's half stays sharp; Reduce Motion: none.
