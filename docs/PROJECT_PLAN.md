# Project plan: CPM and PERT (as supplied)

These tables reproduce the supplied `CPM.drawio` and `PERT-diagram.drawio` (copies in `docs/diagrams/`). Activity letters, durations and dependencies are copied from the diagrams and are not changed here. The diagrams don't give the activities' names, so none are added. Durations are in the diagrams' time unit (days). The activity letters are planning identifiers, not application features or database entities.

## CPM (activity-on-node)

| Activity | Duration | Predecessors (arrows in CPM diagram) | ES | EF | LS | LF | Slack |
|---|---|---|---|---|---|---|---|
| A | 5 | Start | 0 | 5 | 0 | 5 | 0 |
| B | 5 | A | 5 | 10 | 5 | 10 | 0 |
| C | 5 | B | 10 | 15 | 32 | 37 | 22 |
| D | 4 | B | 10 | 14 | 10 | 14 | 0 |
| E | 5 | B | 10 | 15 | 15 | 20 | 5 |
| F | 3 | D | 14 | 17 | 14 | 17 | 0 |
| K | 3 | F | 17 | 20 | 17 | 20 | 0 |
| G | 3 | D, E, F, K | 20 | 23 | 20 | 23 | 0 |
| H | 4 | E, G, K | 23 | 27 | 23 | 27 | 0 |
| I | 3 | D, G | 23 | 26 | 24 | 27 | 1 |
| J | 3 | G | 23 | 26 | 24 | 27 | 1 |
| L | 4 | F, G | 23 | 27 | 23 | 27 | 0 |
| M | 7 | G | 23 | 30 | 30 | 37 | 7 |
| N | 5 | D | 14 | 19 | 32 | 37 | 18 |
| O | 7 | H, I, J, K, L | 27 | 34 | 27 | 34 | 0 |
| P | 3 | O | 34 | 37 | 34 | 37 | 0 |
| End | – | C, M, N, P | 37 | | | | |

**Project duration: 37 days.**
**Critical paths:** A → B → D → F → K → G → H → O → P and A → B → D → F → K → G → L → O → P (both 37 days; H and L each take 4).

## PERT (activity-on-arrow)

| Activity | From event | To event | Duration |
|---|---|---|---|
| A | 1 | 2 | 5 |
| B | 2 | 3 | 5 |
| C | 3 | 14 | 5 |
| D | 3 | 4 | 4 |
| E | 3 | 7 | 5 |
| F | 4 | 5 | 3 |
| K | 5 | 6 | 3 |
| dummy | 6 | 7 | 0 |
| G | 7 | 8 | 3 |
| H | 8 | 12 | 4 |
| I | 8 | 10 | 3 |
| J | 8 | 11 | 3 |
| L | 8 | 9 | 4 |
| M | 8 | 14 | 7 |
| N | 4 | 14 | 5 |
| dummy | 9, 10, 11 | 12 | 0 |
| O | 12 | 13 | 7 |
| P | 13 | 14 | 3 |

Event times written in the PERT diagram:

| Event | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Times shown | 0 / 0 | 5 / 5 | 10 / 10 | 14 / 14 | 17 / 17 | 20 / 20 | 20 / 20 | 23 / 23 | 27 / 27 | 27 / 26 | 27 / 26 | 27 / 27 | 34 / 34 | 37 / 37 |

For events 10 and 11 the diagram shows 27 in the top box and 26 in the bottom box. By the arrows, the earliest time is 26 (8 + I or J = 23 + 3) and the latest time is 27, matching activities I and J in the CPM, which have 1 day of slack.

Both diagrams give the same 37-day project duration and the same critical activities (A, B, D, F, K, G, H, L, O, P).

**Note on differences between the two diagrams (not changed):** some dependencies are drawn differently. In the CPM, G also depends directly on D, E and F; H on E and K; I on D; L on F; O on K. In the PERT these come only through events 3–8. The CPM dependencies are all implied by the PERT paths, so the schedule and critical path are the same.

## How development followed the plan

The code was built and tested in the order of the system's dependencies: data model (class diagram) → authentication and roles → user workflows (upload, review, statistics) → staff workflows (recheck, collect) → admin workflows (remove incorrect info, products, markets, users, issues, reports) → dashboards and notifications → testing and documentation. The schedule itself stays exactly as given above.
