# n8n-automation (v1.2)

A Claude skill that plans, builds, tests and hands off n8n automations designed to import cleanly and run reliably. Always test a workflow before relying on it. Generic: any user, any language (it answers in the user's language).

## What's inside

| Path | Purpose | Required? |
|---|---|---|
| `SKILL.md` | The skill itself. Self-sufficient: has the minimum JSON rules and safe node versions. | Yes |
| `references/workflow-json.md` | Full JSON format, node versions table, verified parameter shapes | Optional, improves accuracy |
| `references/expressions.md` | Expression cheat sheet (data access, Luxon dates, common mistakes) | Optional |
| `references/recipes.md` | 10 proven automation shapes + Zapier/Make mapping | Optional |
| `references/examples/*.json` | 4 importable workflows (no credentials, placeholder ids) | Optional |
| `scripts/check_workflow.py` | Static checker (Python 3, no dependencies): CRITICAL / ERROR / WARN | Optional |
| `tests/INTEGRATION.md` | Plan for tests with real credentials on test accounts (not done yet) | Optional |

## Install

- **claude.ai (web/desktop):** Settings > Capabilities > Skills > upload the `.zip` (keeps every file). Saving only `SKILL.md` also works; the skill falls back to its built-in rules.
- **Claude Code:** copy the folder to `~/.claude/skills/n8n-automation/` (all projects) or `.claude/skills/n8n-automation/` (one project).
- **Optional, Claude Code with the n8n MCP server:** n8n's official skills (`/plugin marketplace add n8n-io/skills`) complement this one for MCP-driven building.

## Use

Ask in plain words, e.g. "Create an n8n automation that sends me a Telegram summary of new Google Sheets rows every morning." The skill picks a mode:

1. **MCP** — if n8n MCP tools are connected, it builds directly in your instance as a draft.
2. **Import JSON** (default) — you get a `.json` file and a numbered setup guide. In n8n: new workflow > Ctrl/Cmd+V (or ⋯ > Import from File) > create credentials > test > **Publish**.
3. **REST API** — a script you run with your own API key (never paste keys into the chat).

Check a workflow file yourself:

```bash
python3 scripts/check_workflow.py my-workflow.json          # exit 2 = critical, 1 = error, 0 = ok
python3 scripts/check_workflow.py my-workflow.json --json   # machine-readable
# stricter, with node definitions from an installed n8n:
python3 scripts/check_workflow.py my-workflow.json --nodes-json \
  node_modules/n8n-nodes-base/dist/types/nodes.json \
  node_modules/@n8n/n8n-nodes-langchain/dist/types/nodes.json
```

Checker levels: **CRITICAL** = a secret is in the workflow (31 key/token formats, auth-like fields, auth headers, credentials in URLs or connection strings, in parameters, notes and pinned data). **ERROR** = will fail or misbehave (broken connections, unwired error outputs, removed nodes, `$env`, webhook paths that never reach a Respond to Webhook node). **WARN** = review (fallible nodes without error output on webhook paths, orphans, pinned data, unknown parameters).

## What was validated, and how

| Item | Static check | Import into n8n | Schema (node defs) | Real execution |
|---|---|---|---|---|
| Example: branch, merge and summarize | yes | yes | yes | yes (correct output) |
| Example: webhook API with errors | yes | yes | yes | yes (200 / 400 / 502) |
| Self-sufficiency workflow (built from SKILL.md only) | yes | yes | yes | yes |
| Example: Telegram AI bot (Telegram, AI Agent, OpenAI model, memory) | yes | yes | yes | **no** (needs credentials) |
| Example: error alerts (Error Trigger, Telegram) | yes | yes | yes | **no** (needs credentials) |
| Gmail node | — | — | version + params only | **no** |
| Checker: webhook paths / secrets / `$env` | 9 negative + 1 false-positive test | — | — | unanswered path confirmed live (n8n returns empty 200) |

All tests ran on n8n 2.50.16 (Dec 2026). The checker's negative test cases are kept outside this repository, because they contain fake secrets in real formats.

## Compatibility

- n8n 2.x: **confirmed** (tested on 2.50).
- n8n 1.x: most JSON imports; "Publish" is the "Active" toggle there. Not tested.
- n8n 3.0 (beta): **experimental**. Notes come from the official breaking-changes page; not tested.

## License

[CC BY-NC 4.0](../LICENSE): free to use and adapt with credit to Kenneth ([keni00975-rgb/claude-skills](https://github.com/keni00975-rgb/claude-skills)); no commercial use without permission.
