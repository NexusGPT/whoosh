# iphone-frame: design lines (iPhone build of 18 Nov 2026)
picked-layout: D, the mail frame with the one field — inherited from docs/DESIGN.md (iphone-picked-layout; owner, 18 Nov 2026)
picked-style: S1 Paper and Glass — inherited from docs/DESIGN.md (iphone-picked-style; owner, 18 Nov 2026)
state: picked-on-localhost; locked when the owner has seen it on the running build (wave 1 of the iPhone build)
build part: phoneframe (docs/lane-dag.json)
drawn on: http://127.0.0.1:8792/design/boards/iphone-screens-s1/

objective (from the build plan): One key-slot model each screen registers once (way out, act, tools, space, bar keys, field key), drawn as the foot bar on the phone and as the side column on a compact-width tall space; the arrangement (stack, two panes, upright split) chosen from the available space and content minimums (PANE_LIST_MIN_PT, PANE_MAIL_MIN_PT in docs/CONSTANTS.md), never from a screen size; the undo capsule; reads --layout-space, --fold
