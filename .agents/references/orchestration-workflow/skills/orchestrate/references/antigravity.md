# Antigravity CLI (agy) binding

- **Dispatch:** the `invoke_subagent` tool with `TypeName` set to `investigate`, `easy-worker`, `hard-worker`, or `review`, plus `Role` and `Prompt`. Worker definitions live in `~/.gemini/config/agents/*.md`, or per workspace in `.agents/agents/`.
- **Model rule:** pass `Model` explicitly on every `invoke_subagent` call: `flash` for `investigate` and `easy-worker`, and `inherit` for `hard-worker` and `review` (matching the tier pinned in each worker file). In Antigravity CLI, `hard-worker` and `review` intentionally inherit the session model (overriding the "never leave it on inherit" half of section 4), so the commander should start the session on a strong model such as Gemini 4 Neon. Never pass an exact model ID; `agy` accepts only tier names (`inherit`, `flash_lite`, `flash`, `pro`) and has no per-subagent effort setting.
- **Read-only workers:** `investigate` and `review` omit `edit_file` and `write_file` from their `tools` list, but keep `run_command` and MCP tools, so tell them in the brief not to modify files.
- **No nesting:** worker `tools` lists omit `invoke_subagent`.
- **Concurrency:** call `invoke_subagent` for every ready task in the wave in the same turn so they run concurrently.
- **Available agents:** read the available subagents listed in the system prompt or `invoke_subagent` tool description before dispatching. Do not rely on `agy agents`, which prints nothing. If the four workers are not listed, report blocked on worker availability.
