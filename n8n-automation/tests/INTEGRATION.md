# Integration tests (real credentials, test accounts only)

These are NOT done yet. They need real credentials, so only the person who owns the accounts can run them. Use **test accounts**, never production ones. Never paste tokens into a chat; create them only inside n8n Credentials.

| # | What | Workflow | Test account | Pass criteria |
|---|---|---|---|---|
| I1 | Telegram send | `references/examples/error-alerts.json` | New bot from @BotFather (`/newbot`), your own private chat | Manual run of a workflow that fails on purpose (e.g. HTTP to `https://example.invalid`) with this as its Error workflow → alert arrives with workflow name, node, message and link |
| I2 | Telegram AI bot | `references/examples/telegram-ai-bot.json` | Same test bot + an AI key with a low spend limit | Publish → message from the allowed id gets a Portuguese answer ≤ 5 sentences; second message shows it remembers the first (memory); message from another account gets no answer |
| I3 | Gmail send | a 3-node workflow: Manual → Gmail (Send) → done | A Gmail test address, OAuth credential | Email arrives with correct subject/body; re-running the same execution with dedupe enabled does not send twice |
| I4 | AI structured output | Manual → Information Extractor (+ chat model) | Same AI key | Output has exactly the schema fields, correct types, on 3 different inputs |

How to run each:
1. Import the workflow, replace placeholders (`123456789` = your Telegram chat id; get it from @userinfobot).
2. Create the credential inside the node.
3. Run manually first; only then Publish (for triggers).
4. Record result, n8n version and date in `RESULTADOS.md`. Remove credentials before exporting anything.

Until these pass, Telegram, Gmail and AI nodes count as "import + schema validated", not "operationally tested".
