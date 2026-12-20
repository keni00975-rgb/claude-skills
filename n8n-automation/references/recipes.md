# Automation recipes

Proven shapes. Adapt names, apps and fields; keep the reliability parts.

## 1. Form → spreadsheet → confirmation email (lead capture)
```
n8n Form Trigger → Remove Duplicates (email, across executions) → Google Sheets: Append row
                 → Gmail: Send (thank-you) → Telegram: notify owner
```
- Validate required fields in the form itself. Dedupe by email so double submits don't double-email.

## 2. Daily digest with AI summary
```
Schedule (08:00, user timezone) → RSS Read / HTTP Request (source) → Filter (last 24h)
  → Limit (10) → Aggregate (all items into one list)
  → Basic LLM Chain (summarize, structured bullets) → Telegram / Email
```
- Filter by date with Luxon: `{{ DateTime.fromISO($json.isoDate) > $now.minus({ hours: 24 }) }}`.
- Aggregate before the LLM: one call instead of one per item (cost).

## 3. Webhook API (another system calls n8n)
```
Webhook (POST, header auth, respond via node) → If (input valid?)
   ├ true  → work (HTTP / DB, retry on fail, error output) → Respond 200 {ok, data}
   │                                          └ error → Respond 502 {error, message}
   └ false → Respond 400 {error: "validation_error", message}
```
- Every path ends in Respond to Webhook. Test with the Test URL, then Publish and switch the caller to the Production URL.

## 4. AI chatbot (Telegram / WhatsApp / site chat) with memory
```
Telegram Trigger (message) → AI Agent ← OpenAI/Anthropic Chat Model
                                     ← Simple Memory (sessionKey = chat id)
                                     ← tools: Call n8n Workflow Tool / HTTP Request Tool / Sheets
                           → Telegram: Send message (chatId = trigger chat id, text = {{ $json.output }})
```
- System prompt: role, tone, language, what it may and may not do, when to hand off to a human, output length.
- Restrict who can use it (If on the sender id) to avoid strangers spending your AI credits.
- Long-term facts → Data Table or a vector store, not Simple Memory (it keeps only recent turns and is lost on restart in some setups).

## 5. Email triage with AI
```
Gmail Trigger (every minute, unread) → Text Classifier (urgent / sales / support / spam)
  ├ urgent  → Telegram alert
  ├ sales   → Information Extractor (name, company, need) → Sheets/CRM
  ├ support → Basic LLM Chain draft → Gmail: create draft (human reviews before sending)
  └ spam    → Gmail: add label
```
- Prefer creating drafts over auto-sending. Classifier categories need clear descriptions.

## 6. Sync between two apps with dedup (polling)
```
Schedule (every 15 min) → Source: get records updated since last run
  → Data table: get by external id → If exists? → update : insert → Destination app
```
- Store "last run" or processed IDs in a Data Table. Use HTTP Request Pagination for large lists.

## 7. Batch with rate limit
```
Trigger → Get items → Loop Over Items (batch 10) → HTTP Request → Wait (2 s) → back to Loop
                                    └ done → Aggregate → report
```

## 8. Human approval before an irreversible step
```
… → Slack/Telegram/Gmail: "Send and wait for response" (approve / reject) → If approved → action
```
- Set a timeout and a default (usually "reject").

## 9. Error workflow (create once, reuse for all workflows)
```
Error Trigger → Telegram/Email: "{{ $json.workflow.name }} failed at {{ $json.execution.lastNodeExecuted }}:
                {{ $json.execution.error.message }} — {{ $json.execution.url }}"
```
- Publish it, then select it in each workflow's Settings > Error workflow.

## 10. Scheduled report from a spreadsheet
```
Schedule (Mon 09:00) → Google Sheets: Get rows → Filter (this week) → Code/Aggregate (totals)
  → HTML/Markdown message → Email or Telegram
```
- Totals are a legitimate Code node use (multi-item aggregation) if Aggregate + expressions get unreadable.

## Zapier/Make → n8n mapping
Zap trigger → trigger node; Filter → Filter/If; Paths/Router → Switch; Formatter → expressions; Iterator → automatic per-item (or Split Out); Aggregator → Aggregate; Delay → Wait; Webhooks by Zapier → Webhook node; Storage/Data store → Data Tables.
