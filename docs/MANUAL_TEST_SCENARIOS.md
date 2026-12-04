# Manual test scenarios (frontend V1)

Use this after `scripts/seed_demo.py` has filled the database. Tick each box as you go. A scenario passes when the **Expected** result happens and nothing looks broken (no sideways scroll, no raw error text, no blank page).

## 0. Setup

1. Start the app: `.venv/bin/uvicorn app.main:app --reload`, open http://127.0.0.1:8000.
2. The demo data is already loaded (semester `Spring2027`). To reload it, you need an empty semester: change `CURRENT_SEMESTER` in `.env` to a new name (for example `Test2`), restart the app and run `.venv/bin/python -m scripts.seed_demo` again. Nothing existing is changed or deleted.
3. Use a **separate private/incognito window per account** (or log out between accounts) so sessions do not mix.
4. Browser tip: press F12 and open the device toolbar to try phone (375px) and tablet (768px) widths.

### Accounts (all use password `demo-pass-1`)

| Email | Role | Notes |
|---|---|---|
| prof@demo.test | Professor | sees Team page, can delete anything |
| ta1@demo.test / ta2@demo.test | TA | manage modules and papers, see all summaries |
| asha@demo.test | Student | owns proposal 1 and term paper 1, wrote summaries |
| ravi@demo.test | Student | collaborator on term paper 1, owns proposal 2 (available) |
| neha@demo.test | Student | has a **pending** collaboration request on term paper 1, owns proposal 3 (available) |
| kiran@demo.test | Student | owns the **graded** term paper 2 (frozen) |
| divya@demo.test | Student | her request on term paper 1 was **rejected** |
| newbie@demo.test | Student | has done nothing: use for empty states |

### What the demo data contains

| Thing | Details |
|---|---|
| Modules | 1 Foundations (papers 1-3), 2 Consensus (4-6), 3 Storage (7-8), 4 Archived (paper 9), 5 Empty Module |
| Paper 1 | summaries open, deadline 2030; asha and ravi each have a summary; has a discussion with nested replies |
| Paper 2 | summary **deadline passed** (asha has a summary; nobody can edit) |
| Papers 3-9 | summaries open, no deadline |
| Discussions | 1 "Why are logical clocks enough?" (on paper 1, replies from ravi, asha, ta1, neha); 2 "Paxos vs Raft" (on paper 4) |
| Proposals | 1 asha (has term paper), 2 ravi (available), 3 neha (available), 4 kiran (has graded term paper) |
| Term papers | 1 asha: ravi accepted, neha pending, divya rejected; 2 kiran: graded 8/10 |

## 1. Login, logout, session

- [ ] **1.1 Wrong password.** On `/login` enter `asha@demo.test` with a wrong password. *Expected:* an error message, the email stays filled in, you are not logged in.
- [ ] **1.2 Good login.** Log in as asha. *Expected:* home page greets you, navbar shows Modules, Proposals, Term papers, and **no** Team link.
- [ ] **1.3 Logged-out access.** Log out, then open `/modules` directly. *Expected:* sent to the login page (or a 401 message), not the page.
- [ ] **1.4 Role navbar.** Log in as prof: navbar also shows **Team**. As ta1: no Team link.
- [ ] **1.5 Menu on phone.** At 375px width the menu collapses into a button and opens when tapped.

## 2. Profile

- [ ] **2.1 Save GitHub username** (asha, `/profile`): enter `octocat`, save. *Expected:* "Saved."
- [ ] **2.2 Invalid username:** enter `not valid!`. *Expected:* red inline message "Invalid GitHub username.", nothing saved.
- [ ] **2.3 Change password.** Wrong current password, a new password under 8 characters, two different new passwords, and a new password equal to the old one each show a red message. A correct change shows a green toast "Password changed."; log out and log in with the new password.

## 3. Team page (professor only)

- [ ] **3.1 Access.** prof opens `/users`: lists the professor and the two TAs, **no students**. ta1 or asha opening `/users` gets a "not allowed" page.
- [ ] **3.2 Add a TA.** Enter name and email, submit. *Expected:* a one-time password is shown with a **Copy** button; after reloading the page the password is gone. The new TA can log in with it.
- [ ] **3.3 Deactivate a TA.** Click Deactivate on ta2 and confirm. *Expected:* status changes, a green toast confirms it and the button becomes Activate. ta2 can no longer log in. Activate: ta2 can log in again (with a toast).
- [ ] **3.4 No professor button.** The professor's own row has no deactivate button.

## 4. Modules (TA / professor)

- [ ] **4.1 Student view.** As asha, `/modules` lists the five modules with papers; no Edit button and no add/delete/move controls.
- [ ] **4.2 View mode.** As ta1 the page opens with no controls except **Edit**.
- [ ] **4.3 Edit menu.** Click Edit. *Expected:* a bar with **Add, Reorder, Delete, Edit details** and Close. Nothing else changes yet. Close returns to the normal view.
- [ ] **4.4 Add mode.** Choose Add. *Expected:* an "Add module" button at the top and "Add paper" under each module; no arrows, delete or save buttons. Add module "Security": toast "Module added.", the form clears and closes, the page scrolls to it and highlights it. Add a paper (title and link only): toast, scroll and highlight. A blank name gives a red toast. **Done** goes back to the menu without changing anything.
- [ ] **4.5 Reorder mode.** Choose Reorder. *Expected:* arrows on modules and papers and a "Move to…" list on papers, with **Cancel** and **Save** (only here). Move things: numbers (1, 1.1 …) update at once. **Save**: toast "Order saved.", back to the menu, reload and the order is kept. Repeat and press **Cancel**: the original order returns, nothing saved.
- [ ] **4.6 Delete mode.** Choose Delete. *Expected:* a "Delete module" button on each module and a Delete button on each paper; nothing else. Delete "Empty Module": the styled confirm dialog appears; confirm: it is removed (toast) and you stay in Delete mode. Delete a module that has papers: red toast saying to remove its papers first. Delete a paper: confirm, it disappears, toast, you stay on this page. **Done** exits.
- [ ] **4.7 Edit details mode.** Choose Edit details. *Expected:* a name/description form on every module and nothing else. Save one: toast "Module saved." and the new name shows. **Done** exits.
- [ ] **4.8 No lock.** There is no lock option anywhere; "Archived Topics" behaves like the others.

## 5. Papers

- [ ] **5.1 Add paper** (ta1, module 3): title and link are required; only those two fields. *Expected:* toast "Paper added.", the page scrolls to it and highlights it. Abstract and year are edited on the paper page (5.4).
- [ ] **5.2 No DOI.** Neither the add form, the paper page nor the module list mentions a DOI.
- [ ] **5.3 Bad URL.** Use `ftp://x` or `not a url`. *Expected:* validation message.
- [ ] **5.3b Paper page icons.** As staff, the paper block has a pencil and a trash icon at the top right (no box around them; grey, cobalt on hover for the pencil, red for the trash). The pencil turns the block into the edit form in place with Save and Cancel. Students see no icons.
- [ ] **5.3c Professor colour.** The professor's role badge (navbar, Team page, discussion bylines) is purple; TA is amber and student grey.
- [ ] **5.4 Edit** a paper's title, abstract and year on its page (toast "Paper saved."). Moving and reordering are scenario 4.6.
- [ ] **5.5 Delete paper** (paper 8). *Expected:* the styled confirm dialog lists what will be lost; after confirming you land on the module list with a toast "Paper deleted."
- [ ] **5.6 Student view.** asha opens paper 1: sees title, abstract, links, discussions and her summary panel; no edit/delete controls.
- [ ] **5.7 Markdown.** Module 1's description shows "failure models" in bold.

## 6. Summaries (students)

- [ ] **6.1 Open summary page.** asha: paper 1, "Submit summary" opens a separate page with her existing text.
- [ ] **6.2 Edit and save.** Change the text, save. *Expected:* returns to the paper page, new text shown.
- [ ] **6.3 First summary.** ravi on paper 4: write and save. *Expected:* saved, shown on the paper page.
- [ ] **6.4 Closed deadline.** asha on paper 2. *Expected:* page says the deadline has passed; no way to save.
- [ ] **6.5 Staff cannot submit.** ta1 has no submit option; opening `/papers/1/submission` directly gives "not allowed".
- [ ] **6.6 Staff view of summaries.** ta1 on paper 1: "Submissions" list shows asha's and ravi's; open one to read it (rendered Markdown). A student other than the author (neha) cannot open `/submissions/1`.
- [ ] **6.7 Settings.** ta1 turns summaries off for paper 5, then asha tries to submit. *Expected:* refused. Set a deadline in the past: also refused. Set it back.
- [ ] **6.8 Empty state.** newbie sees "no summary yet" on any paper.

## 7. Discussions

- [ ] **7.0 Gap.** On a paper page there is clear space between the paper block and the "Discussions" heading.
- [ ] **7.1 Read thread.** Open thread 1: nested replies are indented and show author names and times.
- [ ] **7.2 New discussion** (neha, paper 1): title and body, post. *Expected:* appears in the list.
- [ ] **7.3 Reply and nested reply** (neha): reply to the thread, then reply to a comment. *Expected:* nesting is correct.
- [ ] **7.4a Main discussion icons.** On a thread page the author sees a pencil and a trash icon at the top right of the main block (staff see only the trash; others none; no big Edit/Delete boxes). The pencil turns the block into an edit form with Save and Cancel in place; Cancel returns without changes.
- [ ] **7.4 Edit own** post/comment (asha edits hers). *Expected:* updated. Other people's items show no Edit button, and a hand-made request gets "not allowed".
- [ ] **7.5 Delete own** comment: *Expected:* removed from the thread.
- [ ] **7.6 Staff moderation.** ta1 or prof deletes a student's comment or thread. *Expected:* allowed. After deleting a thread you land back on the paper page.
- [ ] **7.7 HTML safety.** Post `<b>bold</b><script>alert(1)</script>` as a comment. *Expected:* it shows as plain text, no alert.

## 8. Proposals

- [ ] **8.1 List and filter.** `/proposals` opens on **Available** (the taken proposal is not shown). The "Show" dropdown has Available, All proposals, Taken and My proposals (there is no separate Mine switch). Try each. The search box takes about 75% of the row with a magnifier icon button inside it (no separate Search button) and the dropdown about 25%. On a phone they stack, and the dropdown opens right under its field.
- [ ] **8.2 New proposal** (ravi): `/proposals/new` is its own page; fill in title and description, save. *Expected:* you land on the new proposal page.
- [ ] **8.2b Link papers.** On the new-proposal page tick one or two papers from the list. *Expected:* on the proposal page they appear under References with the paper titles as links to the paper pages. Edit the proposal: those papers are pre-ticked; untick one and save. External https links still go in the text box, **one per line**: put two links on one line (or add words after a link) and saving is refused with "Put one https link on each line."
- [ ] **8.3 Validation.** Empty title or description: message, nothing created.
- [ ] **8.4 Edit own** (ravi, proposal 2): there is no separate "Manage" box; the owner has a pencil and a trash icon on the main block. The pencil turns the same block into the edit form (title, description, papers, links) with **Save** and **Cancel**. Save: toast "Proposal saved." and the block shows the new text. Cancel: back with no change.
- [ ] **8.5 Others' proposals.** asha cannot edit or delete ravi's (no buttons; direct request refused).
- [ ] **8.6 Delete available proposal** (ravi, proposal 2) and confirm. *Expected:* back to the list, gone.
- [ ] **8.7 Taken proposal.** asha's proposal 1 can not be deleted while it has a term paper. kiran's proposal 4 cannot be edited or deleted (graded).
- [ ] **8.8 Professor delete.** prof can delete any proposal.

## 9. Term papers

- [ ] **9.1 Start term paper** (neha, proposal 3): "Start term paper" opens a form; title and an https GitHub link are required. *Expected:* you land on the new term paper; the proposal now shows "taken".
- [ ] **9.2 One per proposal.** Starting a second term paper on the same proposal is refused.
- [ ] **9.3 Bad repo link** (`http://bad`): validation message.
- [ ] **9.4 List and search.** `/term-papers` shows owner, source proposal and repository link for each. The search box (magnifier icon inside it, no dropdown) filters by title or description as you submit; a search with no match says "No term papers match your search."
- [ ] **9.5 Edit** own term paper: pencil and trash icons on the main block (no Manage box); the pencil edits in place with Save / Cancel (toast "Term paper saved."). Other students and TAs see no icons.
- [ ] **9.6 Delete own** term paper: back to the list; the proposal is available again.
- [ ] **9.7 Graded term paper** (kiran, term paper 2): shows "graded", cannot be edited or deleted, collaboration buttons are hidden.
- [ ] **9.8 Professor** can delete a term paper; cannot edit it.

## 10. Collaboration

- [ ] **10.1 Owner's view** (asha, term paper 1): ravi listed as collaborator with Remove; neha's pending request with Accept / Reject.
- [ ] **10.2 Accept** neha. *Expected:* she moves to collaborators. Accepting again (back button, resubmit) is refused as already decided.
- [ ] **10.3 Request** (new request: log in as newbie, term paper 1): "Request to collaborate" with a message, then "Send request". *Expected:* shows pending with a Cancel button, and no second Send button.
- [ ] **10.4 Cancel** own pending request. *Expected:* it disappears and you can request again.
- [ ] **10.5 Reject** the request (as asha). *Expected:* newbie no longer sees it as pending.
- [ ] **10.6 Privacy.** divya (rejected) and other students do not see other people's pending requests or messages.
- [ ] **10.7 Own paper.** asha cannot request on her own term paper.
- [ ] **10.8 Leave** (ravi, term paper 1): Leave removes him; he can ask again. Then log in as asha (owner): a "Left or removed" list on the term paper shows Ravi as "left the term paper". Members and other students do not see that list.
- [ ] **10.8b Own notice.** After ravi leaves, he sees "You left this term paper." on that page (and can request again). A student who was removed sees "You were removed from this term paper by the owner." Other students, the owner and current members see no such notice.
- [ ] **10.9 Remove** collaborator (asha removes someone). *Expected:* they show in "Left or removed" as "removed by you".
- [ ] **10.10 Outsiders.** A student who is not the owner cannot Accept/Reject/Remove (buttons absent, direct request gives "not allowed").

## 11. Errors, security and look

- [ ] **11.1 Failure toast.** Trigger any refusal (for example delete a module that has papers, or a comment with replies as its author). *Expected:* a **red toast at the top right** (full width on phones) that disappears after a few seconds; the page keeps working. If nothing appears, report it.
- [ ] **11.1b Success toast and no stale messages.** Do two actions in a row. *Expected:* each shows a green toast, and the previous toast is gone as soon as the next action starts.
- [ ] **11.1c Loading bar.** On a slow action (or throttle the network in the browser tools) a blue bar runs along the top of the page; also when clicking a link or submitting a normal form.
- [ ] **11.2 Not found.** Open `/papers/9999` and `/discussions/9999`: a styled page with an icon, the code (404), a message and Home / Browse buttons; the navbar still works.
- [ ] **11.3 Not allowed.** asha opens `/users`: styled "not allowed" page.
- [ ] **11.4 Double click.** Double-click Save on a form: buttons dim while the request runs; only one thing is created.
- [ ] **11.4d Log out button.** The Log out button in the navbar has no dark border (plain text with an icon, red on hover).
- [ ] **11.4c Focus box and spacing.** Press Tab through a page: the highlighted box around the focused button, link or field has a visible gap to its content. Cards, rows and sections have more space between them than before; check a list, a detail page and a form.
- [ ] **11.4b Phone text size.** At 375px the text is slightly smaller and cards are less cramped than before.
- [ ] **11.5 Keyboard.** Press Tab on any page: a "Skip to content" link appears first; focus rings are visible on all fields and buttons.
- [ ] **11.6 Widths.** Check `/modules` (as ta1), a paper page, a thread, `/proposals/new`, `/term-papers/1` at 375, 768 and 1280px. *Expected:* no sideways scroll, text readable, buttons reachable.
- [ ] **11.7 Browsers.** Repeat login → modules → paper → submit summary in Chrome, Firefox, Edge (Safari / iPhone if possible).
- [ ] **11.8 Time zone.** Times show in Asia/Kolkata (paper 1 deadline: 1 Jan 2030, 10:00).

## 12. Resetting

The seed adds data and the app can delete it, so after the destructive scenarios (4.6, 5.5, 8.6, 9.6) some data may be gone. Switch `CURRENT_SEMESTER` to a new name and re-run the seed to get a fresh copy. Old semesters stay untouched and are hidden from the new one.
