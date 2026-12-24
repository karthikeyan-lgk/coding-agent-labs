# MCP vs CLI: GitHub MCP server vs `gh` in Claude Code

27 sessions. Medians per task and arm; cost is Claude Code's cost_usd at API prices.

## lookup

| arm | runs | correct | first request | session tokens | cache write | cost | secs | tool calls | GitHub calls | ToolSearch | failures |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gh CLI | 3 | 3/3 | 21,192 | 43,248 | 12,174 | $0.111 | 7 | 1 | 1 | 0 | 0 |
| GitHub MCP, tool search on | 3 | 3/3 | 21,825 | 70,632 | 15,235 | $0.143 | 12 | 2 | 1 | 1 | 0 |
| GitHub MCP, tool search off | 3 | 3/3 | 57,379 | 116,147 | 12,547 | $0.130 | 10 | 1 | 1 | 0 | 0 |

## multi

| arm | runs | correct | first request | session tokens | cache write | cost | secs | tool calls | GitHub calls | ToolSearch | failures |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gh CLI | 3 | 3/3 | 21,191 | 65,064 | 12,373 | $0.121 | 11 | 2 | 2 | 0 | 0 |
| GitHub MCP, tool search on | 3 | 3/3 | 21,824 | 99,159 | 18,016 | $0.191 | 19 | 8 | 7 | 1 | 0 |
| GitHub MCP, tool search off | 3 | 3/3 | 57,378 | 177,121 | 14,920 | $0.179 | 17 | 7 | 7 | 0 | 0 |

## bulk

| arm | runs | correct | first request | session tokens | cache write | cost | secs | tool calls | GitHub calls | ToolSearch | failures |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gh CLI | 3 | 3/3 | 21,224 | 88,974 | 13,602 | $0.138 | 24 | 3 | 3 | 0 | 0 |
| GitHub MCP, tool search on | 3 | 3/3 | 21,857 | 133,260 | 19,765 | $0.223 | 31 | 10 | 9 | 1 | 0 |
| GitHub MCP, tool search off | 3 | 3/3 | 57,411 | 362,407 | 16,410 | $0.248 | 34 | 11 | 11 | 0 | 0 |

## All tasks

| arm | correct | total cost (all runs) | median first request |
|---|---|---|---|
| gh CLI | 9/9 | $1.03 | 21,192 |
| GitHub MCP, tool search on | 9/9 | $1.71 | 21,825 |
| GitHub MCP, tool search off | 9/9 | $2.01 | 57,379 |

## Every run

| run | correct | first req | session tokens | cost | calls | failures |
|---|---|---|---|---|---|---|
| bulk_cli_1 | yes | 21,224 | 67,271 | $0.136 | 2 | 0 |
| bulk_cli_2 | yes | 21,224 | 89,505 | $0.140 | 3 | 0 |
| bulk_cli_3 | yes | 21,224 | 88,974 | $0.138 | 3 | 0 |
| bulk_mcp_1 | yes | 21,857 | 192,251 | $0.250 | 12 | 0 |
| bulk_mcp_2 | yes | 21,857 | 133,224 | $0.223 | 10 | 0 |
| bulk_mcp_3 | yes | 21,857 | 133,260 | $0.223 | 10 | 0 |
| bulk_mcp_ts_off_1 | yes | 57,411 | 362,422 | $0.248 | 11 | 0 |
| bulk_mcp_ts_off_2 | yes | 57,411 | 362,407 | $0.248 | 11 | 0 |
| bulk_mcp_ts_off_3 | yes | 57,411 | 300,006 | $0.229 | 10 | 0 |
| lookup_cli_1 | yes | 21,192 | 65,758 | $0.034 | 2 | 0 |
| lookup_cli_2 | yes | 21,192 | 43,159 | $0.112 | 1 | 0 |
| lookup_cli_3 | yes | 21,192 | 43,248 | $0.111 | 1 | 0 |
| lookup_mcp_1 | yes | 21,825 | 143,675 | $0.158 | 4 | 0 |
| lookup_mcp_2 | yes | 21,825 | 70,632 | $0.143 | 2 | 0 |
| lookup_mcp_3 | yes | 21,825 | 70,607 | $0.143 | 2 | 0 |
| lookup_mcp_ts_off_1 | yes | 57,379 | 116,140 | $0.487 | 1 | 0 |
| lookup_mcp_ts_off_2 | yes | 57,379 | 116,147 | $0.130 | 1 | 0 |
| lookup_mcp_ts_off_3 | yes | 57,379 | 116,185 | $0.130 | 1 | 0 |
| multi_cli_1 | yes | 21,191 | 65,069 | $0.121 | 2 | 0 |
| multi_cli_2 | yes | 21,191 | 65,059 | $0.121 | 2 | 0 |
| multi_cli_3 | yes | 21,191 | 65,064 | $0.121 | 2 | 0 |
| multi_mcp_1 | yes | 21,824 | 99,134 | $0.190 | 8 | 0 |
| multi_mcp_2 | yes | 21,824 | 99,875 | $0.194 | 8 | 0 |
| multi_mcp_3 | yes | 21,824 | 99,159 | $0.191 | 8 | 0 |
| multi_mcp_ts_off_1 | yes | 57,378 | 177,141 | $0.180 | 7 | 0 |
| multi_mcp_ts_off_2 | yes | 57,378 | 177,085 | $0.178 | 7 | 0 |
| multi_mcp_ts_off_3 | yes | 57,378 | 177,121 | $0.179 | 7 | 0 |
