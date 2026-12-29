# Rules for the agent

`<clone>` is the folder of this repo, `<data>` the data folder in the project. You write two files:
`<data>/tracker.md` (the items and the run log) and `<data>/links.yaml` (the links between items).
The script `<clone>/scripts/plan_index.py <data>` reads both and writes `<data>/plan-index-report.md`. That report
starts with the checklist and contains the open list, under "Open items and what each is missing".

## 1. Everything becomes an item, in the same turn

Keep track of every research possibility: every question, idea, attempt and result. Whenever a reply raises, starts
or settles one, update `tracker.md` in the same turn. Every named target gets its own R number, so that the open list
shows it. Prompts for sub-agents tell them to append new ones there too.

**Why:** ideas raised in passing in replies otherwise get lost across long sessions.

## 2. Format of an item, and its dated notes

```
- R7 (2026-02-09, from R3). Does the page get faster if the images load last? Status: OPEN.
  [Status update 2026-02-10: DONE. No: 0.1 seconds, within the noise.]
  [Checked 2026-02-14: against R3's new list of files, the answer stands]
```

- An entry starts with `- R<n>` in the first column; its other lines are indented by two spaces; a blank line ends it.
- Entries are never rewritten. When an item's state changes, append `[Status update YYYY-MM-DD: <text>.]` to its own
  entry, and in the same commit a dated line at the end of the run log: `- YYYY-MM-DD R<n>: <the result>.`
- The script reads the last update, and only if it ends with `.]` and has no clock time in its header.
- Every status update contains one status word in capitals. Open: OPEN, RUNNING, PAUSED. Finished: DONE, SETTLED,
  CLOSED, NEGATIVE, REFUTED. A finished item's status must not contain "awaiting", "queued" or "not started".
- A dated run-log line counts as a change of every item it names by number (see check D).

**Why:** the script extracts verbatim and never guesses; an update it cannot read leaves a stale status on the list.

## 3. A stuck item says what it is missing

Whenever an item stops for lack of something, append to its entry `[Missing YYYY-MM-DD: <the ingredient, by its
properties>]` (no "]" inside; the last one counts). Describe the unknown thing that would unblock the item, not the
obstacle: "a property that separates the slow orders from the fast ones and can be read off after the fact". If
nothing is missing, the note says so and why the item is paused. Keep OPEN or PAUSED in the status ("OPEN, blocked on
the log"); with STOPPED alone the item leaves the open list.

**Why:** the supplier is unknown at that time; the note is written so that a later result can be recognised as
matching it.

## 4. Read the whole open list at every new result

At every new result (agent report, measurement, reading, finding), at every idea or hint the human gives (it counts as
a new result) and at every broad question of the human, run the script and read the report's section "Running plans"
and then "Open items and what each is missing" WHOLE, never by search. "New result" includes your own arguments and
checks. Record any match in the tracker. Then append to the run log its own entry, exactly one of

```
- YYYY-MM-DD LIST-READ after <what prompted it>: no match.
- YYYY-MM-DD LIST-READ after <what prompted it>: matches R12, R34 (<what the match is>).
```

Write it only after the read was really done; name the matched items, since the line is the evidence.

**Why:** matching is by meaning, so a search finds the match only by a shared word, that is, by chance.

## 5. An insight is an item

An idea, hint or finding that does not finish its goal gets an R item of its own, written as the possibility of using
it, not only a log line or a note on the goal:

```
- R<n> (YYYY-MM-DD). Insight: <the insight in one or two sentences>; could serve R<m>. Status: OPEN, not used.
  [Missing YYYY-MM-DD: <what it would have to be combined with, by its properties>]
```

The open list shows the entry's first 220 characters, 120 of the status, and the whole missing note. So the insight
itself stands at the start of the entry, and the missing note describes the partner it waits for. It closes with DONE
when used (name where) or CLOSED when shown to be of no use (say why). Its link is normally `feeds: [R<m>]`.

**Why:** otherwise it stays in the run log, which is not read, and two facts meet only by luck.

## 6. Run the script before saying what is open

Run the script and read `plan-index-report.md` before telling the human which items are open, done or unchecked. The
index never paraphrases; resolve its flags by reading the quoted lines, and record the resolution in the tracker.

**Why:** status lines go stale, and an item listed as open from its first line may be recorded as done further down.

## 7. Write the links in the same turn

Whenever an item is added or its status changes, give it an entry in `links.yaml` under `items:` (its `lines`, and
`blocked_by` / `feeds` / `supersedes` / `from` / `related` as they apply). When a result is finished, ask what it takes
as input (a condition others could supply, an assumed value) and write that as a link to an item or a concept. Outside
values that the results rest on are concepts, and get a new `updated` date when they change.

**Why:** rules without a trace in the files lapse, the ones with a check hold; and only a written link can raise a flag.

## 8. The checklist: every line it prints is a task

The script prints the checklist at the end of its output, and at every commit of the tracker through the hook. Resolve
every line in the same turn, or write into the tracker why not. A clean run prints one line, `checklist: clean`.

- **A, "no line or links":** an open item has no entry in `links.yaml`. Write it (rule 7).
- **B, "no [Missing ...] note":** the status says PAUSED, STOPPED, BLOCKED, "blocked on" or "stalled". Write the note
  (rule 3).
- **C, "run-log entries ... list read":** a result has no whole read after it. Do the read, then write the LIST-READ
  line (rule 4).
- **D, "recheck", "unblocked?", "update the concept":** something an item or concept rests on changed after it was last
  looked at. Finished items too. Look at it again. If the item's result changes, append a status update; it raises
  flags on what rests on this item, rightly. If it does not, append `[Checked YYYY-MM-DD: <against what, with what
  outcome>]` to the entry (no "]" inside); this clears the flag and raises none. For a concept, set its `updated` date.
  Dates count in days: a change on the day of the last look raises no flag.

**Why:** rules that live only in your instructions get dropped when work is intense; the checklist reminds you.

## 9. A plan carries a state block

A plan with stages is a file `<data>/<name>.md` with a section `## Plan state`: the stages with their status, every
clause of the stop rule marked CHECKED or UNCHECKED, `- Next ...` lines phrased as actions, and `Updated YYYY-MM-DD`.
The script copies it to the top of the report. Update the block at every stage change. When a stage of a plan the human
approved ends, re-read the stages and the stop rule, check EVERY clause, and do the next step instead of offering it. A
branch or priority stated in a reply goes into the plan file in the same turn.

**Why:** a branch that is only in the chat is forgotten, and a stale status hides a running plan.
