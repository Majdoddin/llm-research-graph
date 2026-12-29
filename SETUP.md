# Setup, written for the agent

You set up a research tracker in the project you work in. This repo (the clone) stays as it is: it holds the rules and
the scripts. The items, the links and the generated reports go into a data folder of the project and are recorded by
the project's own git.

Run every command from the root of the project. Below, replace `<clone>` by the path of this repo (relative to the
project root if it lies inside the project, absolute otherwise) and `<data>` by the data folder, relative to the
project root. Do the steps in order; when a step says to ask the human, wait for the answer.

1. **Check what is needed.** `python3 -c "import yaml"` must print nothing (else PyYAML is missing: ask the human to
   install it), and `git rev-parse --show-toplevel` must print the project root. If the project is not a git
   repository, ask the human whether to make it one; the hook and the record of the items need it.

2. **Choose the data folder.** Default: `research`. If a folder of that name exists already, ask the human which name to
   use. Then copy the two starter files:

   ```
   mkdir <data>
   cp <clone>/starter/tracker.md <clone>/starter/links.yaml <data>/
   ```

3. **Install the commit hook.** `git rev-parse --git-path hooks` prints the hook folder (normally `.git/hooks`). If it
   holds a file `pre-commit` already, do not overwrite it: show it to the human and ask whether to add the lines of
   `<clone>/hooks/pre-commit` to it. Otherwise write it from the template, with both paths filled in:

   ```
   HOOK="$(git rev-parse --git-path hooks)/pre-commit"
   sed -e 's|@CLONE@|<clone>|' -e 's|@DATA@|<data>|' <clone>/hooks/pre-commit > "$HOOK"
   chmod +x "$HOOK"
   ```

4. **If the clone lies inside the project,** add the line `/<clone>/` to the project's `.gitignore` (create the file if
   there is none).

5. **Make the rules permanent.** Append this block, with the paths filled in, to the file you load at the start of every
   session. Prefer a file in the project root (`CLAUDE.md` or `AGENTS.md`; create it if there is none), so that the
   rules travel with the project; use your own memory only if you have no such file:

   ```
   ## Research tracker
   The research of this project is recorded in <data>/tracker.md (items) and <data>/links.yaml (links between items).
   The full rules are in <clone>/RULES.md: read it at the start of every session and after every compaction.
   - Every question, idea, attempt and result becomes an item in tracker.md in the same turn it comes up.
   - An item that is stuck gets a dated [Missing ...] note describing what would unblock it.
   - At every new result, and at every idea or hint from the human: read the open list in plan-index-report.md whole, never by search, and write a LIST-READ line with what matched.
   - Before saying what is open, run python3 <clone>/scripts/plan_index.py <data>. Resolve every point of its checklist in the same turn.
   - When you write or change an item, write its links in links.yaml in the same turn.
   ```

6. **Write the baseline and run the index,** while the example items are still in place:

   ```
   python3 <clone>/scripts/plan_index.py <data> --init-baseline
   ```

   This writes `<data>/checklist-baseline.json` with today's date (the checklist asks for list reads only from this date
   on), `plan-index.json` and `plan-index-report.md`. It must end with the line `checklist: clean`.

7. **Replace the examples by the project's open questions.** Read `<clone>/RULES.md` now. Then, in `<data>/tracker.md`,
   delete the paragraph "EXAMPLE CONTENT", the example items R1 to R6 and the two example lines of the run log; keep
   everything else, above all the headings `## Items` and `## Run log`. In `<data>/links.yaml`, delete the line "EXAMPLE
   CONTENT" and what stands under `lines:`, `concepts:` and `items:`; keep these three keys and the comments that
   explain them. Then record every open question of the project as an item, starting at R1, dated today, each with
   its entry in `links.yaml` (name at least one line of work there; `concepts:` may stay empty, and
   `<clone>/starter/links.yaml` remains the example of the format). A known fact goes into the text of the question it
   belongs to; an idea or guess that is not yet used becomes an insight item (rule 5). Take the questions
   from the project's notes and from what the human told you; if you find none, ask the human. The run log stays
   empty until the first result.

8. **Run the index again,** resolve what the checklist lists, and tell the human the number of items and the checklist
   line:

   ```
   python3 <clone>/scripts/plan_index.py <data>
   ```

9. **Commit** the data folder, together with the files you changed in steps 4 and 5 (leave out a file that lies outside
   the project):

   ```
   git add <data> <the files changed in steps 4 and 5>
   git commit -m "Add the research tracker"
   ```

**The setup worked if** the output of that commit contains the line `checklist: clean`, printed by the hook, and

```
git ls-files <data>
```

prints exactly these five files of the data folder: `checklist-baseline.json`, `links.yaml`, `plan-index-report.md`,
`plan-index.json`, `tracker.md`. Tell the human that it worked, or which of the two checks failed.

## Looking at the graph

Needs Graphviz (`neato`). Both read what the index wrote, so run the index first (step 8).

```
python3 <clone>/scripts/tracker_map_html.py <data>     # <data>/tracker-map.html, a page with clickable items
python3 <clone>/scripts/tracker_picture.py <data>      # <data>/tracker-picture.svg and .png
```

The page contains the full text of the tracker. The picture contains no item text, only numbers and the names of the
lines of work; with `TRACKER_PICTURE_NAMES=0` before the command it leaves out the names too. All these files can be
generated again at any time; commit them only if the human wants that.

## Updating

In a fresh checkout of the project on another machine, the clone and the hook are missing: clone again and repeat
step 3.

`git -C <clone> pull`. The hook and the block of step 5 are copies: if the pull changed `hooks/pre-commit` or this file,
compare them with the installed ones.
