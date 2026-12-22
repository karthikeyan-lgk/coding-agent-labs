# Subagents lab: summary

Cost is Claude Code's own `cost_usd` per request (API prices; on a plan it is what the requests are worth against your limits). Medians over the runs.

## small

| arm | runs | cost total | main | subagent | tokens main | tokens subagent | correct |
|---|---|---|---|---|---|---|---|
| main | 3 | $0.099 | $0.099 | $0.000 | 37,861 | 0 | 1/1 1/1 1/1 |
| sub | 3 | $0.138 | $0.117 | $0.021 | 43,746 | 13,995 | 1/1 1/1 1/1 |
| haiku | 3 | $0.117 | $0.116 | $0.001 | 43,746 | 13,966 | 1/1 1/1 1/1 |

## chat

| arm | runs | cost total | main | subagent | tokens main | tokens subagent | correct |
|---|---|---|---|---|---|---|---|
| main | 3 | $1.471 | $1.471 | $0.000 | 1,888,236 | 0 | 12/12+10/10 12/12+10/10 12/12+10/10 |
| sub | 3 | $1.915 | $0.701 | $0.967 | 1,235,719 | 594,421 | 12/12+10/10 12/12+10/10 12/12+10/10 |
| haiku | 3 | $0.748 | $0.714 | $0.086 | 1,260,355 | 1,096,716 | 12/12+10/10 12/12+10/10 12/12+10/10 |

## chat: cumulative cost and main-chat size by turn (median over runs)

| turn | main cum $ | main main size | sub cum $ | sub main size | haiku cum $ | haiku main size |
|---|---|---|---|---|---|---|
| 1 | $1.142 | 133,372 | $0.888 | 26,619 | $0.262 | 25,650 |
| 2 | $1.179 | 134,322 | $0.948 | 29,357 | $0.314 | 29,544 |
| 3 | $1.212 | 134,517 | $1.074 | 31,401 | $0.358 | 31,800 |
| 4 | $1.244 | 134,778 | $1.188 | 33,207 | $0.404 | 33,953 |
| 5 | $1.276 | 134,986 | $1.303 | 34,965 | $0.451 | 35,745 |
| 6 | $1.310 | 135,201 | $1.422 | 36,782 | $0.496 | 37,302 |
| 7 | $1.342 | 135,472 | $1.524 | 38,647 | $0.543 | 38,867 |
| 8 | $1.375 | 135,689 | $1.622 | 40,467 | $0.593 | 40,493 |
| 9 | $1.407 | 135,901 | $1.716 | 42,280 | $0.644 | 42,197 |
| 10 | $1.439 | 136,103 | $1.812 | 44,110 | $0.697 | 43,833 |
| 11 | $1.471 | 136,313 | $1.915 | 45,911 | $0.748 | 45,536 |

## chat: per run

| arm | run | total | turn 1 | of which subagent | follow-ups | of which subagent | follow-ups handled by |
|---|---|---|---|---|---|---|---|
| main | 1 | $1.503 | $1.170 | $0.000 | $0.333 | $0.000 | - |
| main | 2 | $1.471 | $1.142 | $0.000 | $0.329 | $0.000 | - |
| main | 3 | $1.455 | $1.130 | $0.000 | $0.325 | $0.000 | - |
| sub | 1 | $1.173 | $0.888 | $0.698 | $0.285 | $0.000 | the main session itself |
| sub | 2 | $1.915 | $0.923 | $0.682 | $0.993 | $0.285 | the subagent again |
| sub | 3 | $2.040 | $0.810 | $0.645 | $1.229 | $0.693 | the subagent again |
| haiku | 1 | $1.063 | $0.262 | $0.094 | $0.801 | $0.160 | the subagent again |
| haiku | 2 | $0.589 | $0.279 | $0.086 | $0.310 | $0.000 | the main session itself |
| haiku | 3 | $0.748 | $0.245 | $0.019 | $0.503 | $0.014 | the subagent again |
