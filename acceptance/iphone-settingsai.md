# Acceptance: iphone-settings-ai (the AI settings of the iPhone, screens 56 to 62)

Source: the accepted build plan of 18 Nov 2026 (docs/lanes/iphone-plan.json, todo `ux-settings-ai`, "Screens 56-62") and docs/surfaces/iphone-settings-ai.md. These are the owner's words for this surface, copied, not written by a seat.

## The owner's words

- The build: "Ok now I need you to develop, remember the rules for duo" (18 Nov 2026, the accepted build plan).
- The layout: "we end up with a mix of mauil frame and one field. Isn't that the answer ?" (layout D).
- The look: "S1 is fine" (S1 Paper and Glass).
- The branding: "Same branding please" (the Mac's logos and colours: the providers' marks are the Mac's own files).
- The AI controls: "We should visually show things when not downloaded, or no decision model or LLM connected" (SPEC A127: the amber dot and one line).
- The model line: "btw clicked on download nothing happens" and "this doersn't work anymore in new version" (SPEC A134, A135: the line shows the store's true state).
- The agents: "impossible to change model" (SPEC A117: the model of an agent is chosen from a menu and the choice is read back).
- The engine, on the phone: "for the labelling if we cannot run local decision on mac we can offer a decision or have all the labelling done on mac" (docs/IPHONE-DESIGN.md 3.1).

## What the owner sees (the accepted drawings, docs/design/boards/iphone-screens-s1/g4.mjs, frames 56 to 62)

| screen | the owner does | the owner sees |
|---|---|---|
| 56 Decisions | opens Settings, AI, Decisions; taps a choice | "My Mac decides", "This iPhone decides" (marked "Coming soon", it says why when tapped), "Jev", "Off"; the check mark moves to the choice made; one sentence says where the rules run and who answers a question to the model; one row per decision page |
| 57 A decision page | taps "Which tab" | one ordered list (rule, rule, model, default last); a switch per entry; Edit shows the order keys; "Add a rule"; "Preview on my last 20 messages" with "Run it" |
| 58 AI and agents | opens it | the four providers with the Mac's marks, the agents each with its model in a menu, "New agent", Dictation with its engine; an amber dot and one line where a model is missing |
| 59 Replies | opens it | Sources, Search prompt, Excerpts, Filter after the search, Voice, The prompt, then Auto draft and On demand switches |
| 60 A prompt | taps the text | the variables as pills, Versions and Save at the top; Save keeps a version |
| 61 Sources | opens it | per account its folders with a switch, each saying "on this iPhone" or "from my Mac"; the calendars |
| 62 Search | opens it | the search model with its size and a Download button (or the figures of the download going on, or Ready), and "N of M mails ready" |

## Driven check

Driven check: `checks/settingsaiphone-check.py` (round lines `settingsai` and `settingsai-relaunch` in checks/iphone/settingsai.check; test rows IP-settingsai-1 to 3 of docs/TEST-PLAN.md). This acceptance is met when it ends `N checks, 0 failed, 0 not judged` on the hidden test phone, and the lead has read the pictures of screens 56 to 62 one by one against the drawings. The check carries its MUTANTS table and was seen red on each mutant on its stand-in (`python3 checks/settingsaiphone-check.py --selftest`).
