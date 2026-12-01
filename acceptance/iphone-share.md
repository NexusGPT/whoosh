# Acceptance: iphone-share (screen 71, Share to Whoosh)

The owner's words for the surface
- "Ok now I need you to develop, remember the rules for duo" (the accepted build plan, 18 Nov 2026)
- look: "S1 is fine" (docs/surfaces/iphone-share.md picked-style S1)
- "Same branding please" (the Mac's logos and colours: the extension draws none by hand; the app's New message draws the tile from the design tokens)

What is accepted
- A file handed to the share extension opens New message (screen 40) with that file as a tile (screen 71). The name is exactly the file's name.
- The file never leaves this phone: the extension copies it into the app group's folder and opens `whoosh://share/<id>`.

The check: `checks/sharephone-check.py`, line `share` in `checks/iphone/share.check`, ids `IP-share-1` to `IP-share-8` (IP-share-8: one file handed decomposed and composed, each ends as one tile named in NFC).
- Test row IP-share-1 (docs/TEST-PLAN.md): "Devis Mérel d’octobre.pdf" opens 40 with that tile, name intact. Mutant: the name ASCII-folded, red.
- Its `--selftest` prints a MUTANTS table, each broken copy red (evidence `_captures/share/selftest.txt`).
- Driven on the hidden test phone by the lead: written, not driven (command in docs/lanes/share.md).
