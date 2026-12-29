# llm-research-graph

A shared record for research done by LLM agents over weeks, so that nothing found is lost: every
question, idea, attempt and result is one item, stuck items say what they are missing, and whoever
brings something new checks it against the whole list of open items. Each item also records what it
depends on: which item it came from, which it feeds, which blocks it. So when an item changes, the
items resting on it are flagged for a second look. And the whole forms an interactive graph that you
can look at in a browser.

The record does not belong to one agent or one session. Any agent can pick the work up from it without
having seen what came before, and many agents can work from it at once, each on its own item: the state
of the research is in the record, not in anybody's context.

It is a set of rules for the agent, one script that checks the rules are kept, and two files the agent
writes. There is no database and no service.

Used in my research in mathematics (fine-grained complexity): ten weeks, 250 items, about 340 agent runs, three papers:

![A tracker after ten weeks: 248 items in eight lines of work](docs/picture.png)

## The problem

An agent that works even for a few hours forgets. Its context is compacted, and an earlier insight
survives only as a line in a summary, too compressed to change what the agent does next. Give it
insight A at midnight and insight B at noon, and it will not connect them. A memory it can search does
not help, because it does not know it should look. With several agents it gets worse.

## The idea

Three habits, each simple.

1. **Everything is an item.** Each research possibility is written down the moment it comes up, as one
   entry with a number and a status. Entries are never rewritten; what happens later is appended as a
   dated note. Finished items stay where they are.
2. **A stuck item says what it is missing.** Not "blocked", but a description of the thing that would
   unblock it, by its properties, written while the agent still understands the obstacle:
   `[Missing 2026-11-02: a bound on X that does not use Y]`. The supplier is unknown at that time; the
   note is written so that a later result can be recognised as matching it.
3. **New results are read against the whole open list.** At every new result, and at every idea or
   hint from the human, the agent reads the list of open items with their missing notes from top to
   bottom, and writes one line saying what matched. Reading whole, never searching: a search finds only
   what the agent already thinks is related.

Habit 3 is where A meets B. The insight from midnight is an open item with a missing note; at noon the
second one arrives, the list is read, and the two are on the same page.

The agent decides what to work on. The tracker does not choose directions; it only makes sure the
agent decides with everything open in front of it.

The item list grew out of our own work. The graph layer (lines, concepts, links, the map) was built
after Andrej Karpathy's post ["LLM Knowledge Bases"](https://x.com/karpathy/status/2039805659525644595), in which a model compiles sources into a wiki. The
difference: a knowledge base organises what is known, this organises what is open and what is missing.
Publishing was motivated by [a post](https://x.com/VictorTaelin/status/2132835817189941599) by Victor Taelin describing the A-and-B
experiment above.

## Setup

Needs Python 3 with PyYAML, and Graphviz for the pictures. Clone this repo, for instance into your project:

```
cd <your project>
git clone https://github.com/Majdoddin/llm-research-graph
```

Then tell your agent, once:

> Set up the research tracker per llm-research-graph/SETUP.md.

The agent makes a data folder in your project (`research/` unless you say otherwise), installs the commit hook, records
the open questions of your project as items, and tells you what the checklist says. It asks you where something is in
the way, for instance a commit hook you already have.

It also makes the rules permanent. An instruction given in the chat is gone at the first compaction, which
is the very problem this is for. So a short block goes where your agent's standing instructions live, the file
it loads at the start of every session (`CLAUDE.md`, `AGENTS.md`, or its memory); the reasons and the formats are in
`RULES.md`. The commit hook is the second reminder: it prints the checklist whether or not the agent
remembers the rules.

To look at the graph:

```
python3 llm-research-graph/scripts/plan_index.py research
python3 llm-research-graph/scripts/tracker_map_html.py research
```

and open `research/tracker-map.html`. To update, run `git pull` in the clone.

## What is in the repo

Only the machinery. Your items and links live in a folder of your own project and are recorded by your project's git;
this repo is never written to.

- `SETUP.md`: the setup, step by step, written for the agent.
- `RULES.md`: the rules in full, written for the agent, with the reason for each.
- `starter/tracker.md`: the item file to start from, with a few made-up items that show the format.
- `starter/links.yaml`: the graph to start from: lines of work, concepts, and for each item its links to other items
  (raised from, feeds, blocked by, supersedes, related).
- `scripts/plan_index.py`: reads both files; writes the open list with each item's missing note, and
  a checklist of rules not kept.
- `scripts/tracker_picture.py`, `scripts/tracker_map_html.py`: draw the graph as a picture and as a
  page with clickable items.
- `hooks/pre-commit`: runs the script at every commit of the item file or the links file and prints the checklist.

## What an item looks like

```
- R12 (2026-11-02). Try to get the bound for X from lemma L. Status: OPEN.
  [Status update 2026-11-03: OPEN, blocked on Y. Fails at step 2, L needs Y.]
  [Missing 2026-11-03: a version of L without Y, or a bound on X from elsewhere]
```

An insight that does not finish anything yet is also an item:

```
- R13 (2026-11-05). Insight: Z is monotone in the second argument; could serve R12. Status: OPEN, not used.
  [Missing 2026-11-05: a place where monotonicity of Z replaces Y]
```

After each whole read, one line in the run log:

```
- 2026-11-05 LIST-READ after R13: matches R12 (monotonicity may replace Y).
```

## What the script enforces

Rules that live only in the agent's instructions get dropped when work is intense. So the script
prints, at every commit, the points that are open:

- an open item without any links in the graph,
- a stuck item without a dated missing note,
- results in the run log with no whole read recorded after them,
- an item whose input changed after the item was last looked at (from the graph's edges), so that a
  finished result is rechecked when what it rests on moves.

Each point is resolved in the same turn, by doing the thing or by a dated note saying it was checked.

## Licence

The scripts are under the MIT licence (see `LICENSE`). The texts (this README, `RULES.md`, `SETUP.md`) are under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
