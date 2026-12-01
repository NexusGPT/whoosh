# iphone-openmail: acceptance (screens 23 to 32)

Owner's words for this surface:
- "Ok now I need you to develop, remember the rules for duo" (the accepted build plan)
- layout: "we end up with a mix of mauil frame and one field. Isn't that the answer ?" (layout D)
- look: "S1 is fine"; "Same branding please" (the Mac's logos and colours)
- the mail itself (SPEC A129): "you need to do quite a bit of work on formatting and displaying of emails"; picks "Pick 1 : B3" (paper only when the mail is designed) and "Picke 2 : F2" (three dots)
- wide mails (SPEC A146): "some emails are not the correct form factor and cannot be seen and I cannot navigate in them"

Checked by `checks/threadphone-check.py` (line `threadphone` of `checks/iphone/openmail.check`), test rows IP-openmail-1 and IP-openmail-2, and the Back case of the brief (IP-openmail-back-light, IP-openmail-back-dark). Its MUTANTS table is in the file; `python3 checks/threadphone-check.py --selftest` shows each mutant red.

The pictures of screens 23 to 32, light and dark, are read by the lead against docs/design/boards/iphone-screens-s1 (g2.mjs, group "Open mail").
