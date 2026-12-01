# Acceptance: iphone-reply (the reply, a full screen on the phone)

Source: the owner's own words for this surface, copied from docs/DESIGN.md (iphone-reply, iphone-picked-layout, iphone-picked-style) and the accepted build plan, not written by a seat. The surface is screens 33 to 39 of docs/lanes/iphone-plan.json screen_map; the drawing is docs/design/boards/iphone-screens-s1 (groups "Reply (a full screen)").

## The owner's words (verbatim)

- Reply: "For the reply i think better on phone to have a full screen and not a drawer" (18 Nov 2026).
- Layout: "we end up with a mix of mauil frame and one field. Isn't that the answer ?" (D, the mail frame with the one field; the field is the reply in an open mail).
- Look: "S1 is fine" (S1 Paper and Glass).
- Branding: "Same branding please" (the Mac's logos and colours).
- Build: "Ok now I need you to develop, remember the rules for duo".
- Standing rules that bind this screen: "nothing leaves this Mac except the relay"; "on all tests, EVER, i want you to stop the preview opening EVER. NEVER do it again"; "stop with the 700+ swift tests. You're overbloating the app"; "the UI work needs to be absolutely amazing please. I want award winning design".

## What the owner sees (the accepted finish lines, docs/lanes/iphone-plan.json todo ux-reply)

| screen | the owner does | the owner sees |
|---|---|---|
| 33 | taps the open mail's field | a FULL screen (no sheet detent), the reply to the sender, the mail answered as ONE folded line that opens |
| 34 | opens "Cc, From" | the header opened: From, To, Cc and Subject as rows |
| 35 | taps "Write a draft" | the draft the test engine writes, marked "AI draft", with a field to ask for a change and "Discard draft" |
| 36 | taps the microphone | the dictation state: "Listening", the wave, the words arriving, a stop control; the permission is asked by this first tap only |
| 37 | taps Send | back in the conversation: the sent card with its timer ("Sending in N s"), and the capsule "Sending to <name>" with Undo, its outline emptying |
| 38 | taps Undo, or Cancel | Undo brings the draft back with the same words (accents and curly apostrophe kept); Cancel keeps the words as ONE draft card, the newest, with Send, Continue draft, Discard draft; never a draft card beside the open reply (SPEC A165) |
| 39 | sends with the fixture's failure on | the card "Not sent" with a sentence in the app's language and the engine's words under Details (SPEC A144), and Send now, Continue draft, Discard draft; after Edit and a new send the mail shows once and no draft card (SPEC A169) |

## The driven check

`checks/replyphone-check.py` (line `reply` of `checks/iphone/reply.check`): drives the running phone over the control socket, reads the app's own rows and words, and carries a MUTANTS table seen red by its own `--selftest` before it is trusted (docs/TEST-PLAN.md rows IP-reply-1 to IP-reply-5, and IP-reply-6 for every control once). The lead reads the picture of each screen against the drawing (docs/lanes/reply.md lists the words each picture must show and the words it must not).
