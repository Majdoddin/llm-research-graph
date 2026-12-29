# Research tracker

Every question, idea, attempt and result of this project is one item here; the links between them are in links.yaml.
The rules and the format are in RULES.md of the llm-research-graph clone.

EXAMPLE CONTENT. Items R1 to R6, the lines of the run log, and the same items in links.yaml are made up (why the
checkout of a small web shop is slow). They show the format. Replace them all with the items of your project, start
again at R1, and delete this paragraph.

## Items

- R1 (2026-02-02). Where do the seconds go between the click on "Pay" and the confirmation page? Status: OPEN.
  [Status update 2026-02-03: DONE. Of 6.2 seconds, 4.8 are spent on the server and 1.4 in the browser.]

- R2 (2026-02-03, from R1). Is the stock lookup the slow step on the server? Status: OPEN.
  [Status update 2026-02-04: OPEN, blocked on the log. The lookup takes 3.9 seconds for some orders and 0.1 for the
  others, and the log does not show what the slow orders have in common.]
  [Missing 2026-02-04: a property that separates the slow orders from the fast ones and can be read off after the
  fact, without a change to the running shop]
  [Checked 2026-02-05: against R4 and R5, the time of day may be that property; nothing changes here until R5 is done]

- R3 (2026-02-03, from R1). Which files does the checkout page load before the "Pay" button works? Status: OPEN.
  [Status update 2026-02-04: OPEN. Eleven files; the chat widget alone takes 0.9 seconds. Next: load it after the
  button.]

- R4 (2026-02-05). Insight: the nightly backup locks the order table and is often still running at ten in the morning;
  could serve R2. Status: OPEN, not used.
  [Missing 2026-02-05: a slow step that reads the order table and is slow only at some times of the day]

- R5 (2026-02-05, from R2 and R4). Are the slow orders the ones placed while the backup runs? Compare the order times
  with the backup's start and end. Status: OPEN, not started.

- R6 (2026-02-05, from R5). Move the backup to an hour without orders. Status: OPEN, waits for R5.

## Run log

One dated line for each result, and one LIST-READ line after each whole read of the open list, always added at the
end.

- 2026-02-05 R4: the server's schedule shows that the backup starts at six and runs for up to four hours.
- 2026-02-05 LIST-READ after R4: matches R2 (the slow orders may be the ones placed during the backup; raised R5).
