# n8n workflow JSON (for import)

Checked against n8n 2.50 (stable line, Dec 2026). If the user's instance is older, use the version they show in the node (open node → ⚙ Settings → bottom shows "Node version"), or lower `typeVersion`. When unsure about a parameter, leave it out: n8n fills the default.

## Skeleton

```json
{
  "name": "Daily sales summary",
  "nodes": [
    {
      "id": "6f1c2b9e-0000-4000-8000-000000000001",
      "name": "Every day at 8am",
      "type": "n8n-nodes-base.scheduleTrigger",
      "typeVersion": 1.2,
      "position": [0, 0],
      "parameters": { "rule": { "interval": [ { "field": "days", "triggerAtHour": 8 } ] } }
    }
  ],
  "connections": {},
  "settings": { "executionOrder": "v1", "timezone": "America/Sao_Paulo" },
  "pinData": {}
}
```

Rules:
- `id`: any unique UUID-like string per node. `name`: unique; **connections reference names, not ids**.
- `position`: `[x, y]`; space nodes ~220 px apart horizontally, branches ~200 px vertically. Branches run top-to-bottom.
- `settings.executionOrder` = `"v1"` always for new workflows. Set `timezone` to the user's.
- Omit `credentials` (user selects after import), `active`, `id` (workflow), `versionId`, `meta`, `tags` unless needed.
- Webhook nodes: add a `"webhookId"` (UUID) at node level so the URL stays stable.
- Expressions are strings that start with `=`: `"text": "=Hello {{ $json.name }}"`.

## Connections

```json
"connections": {
  "Every day at 8am": { "main": [ [ { "node": "Get rows", "type": "main", "index": 0 } ] ] },
  "Is it urgent?": { "main": [
      [ { "node": "Send alert", "type": "main", "index": 0 } ],
      [ { "node": "Log only", "type": "main", "index": 0 } ]
  ] }
}
```
- `main[0]` = first output (If: true; Switch: rule 1), `main[1]` = second output (If: false), etc. `index` = target input (Merge: 0 = input 1, 1 = input 2).
- **Error output:** set on the node `"onError": "continueErrorOutput"`; the node then gets one extra output, the **last** one. For a single-output node: `main[0]` success, `main[1]` error.
- Other node-level settings: `"retryOnFail": true, "maxTries": 3, "waitBetweenTries": 3000`, `"alwaysOutputData": true`, `"executeOnce": true`, `"notes": "..."`.
- **AI sub-nodes connect upward into the agent/chain**, keyed by the sub-node:
```json
"OpenAI Chat Model": { "ai_languageModel": [ [ { "node": "AI Agent", "type": "ai_languageModel", "index": 0 } ] ] },
"Simple Memory":     { "ai_memory":        [ [ { "node": "AI Agent", "type": "ai_memory", "index": 0 } ] ] },
"Get weather tool":  { "ai_tool":          [ [ { "node": "AI Agent", "type": "ai_tool", "index": 0 } ] ] },
"Output schema":     { "ai_outputParser":  [ [ { "node": "AI Agent", "type": "ai_outputParser", "index": 0 } ] ] }
```

## Current node types and versions (n8n 2.50)

| Node (UI name) | `type` | `typeVersion` |
|---|---|---|
| Manual Trigger | `n8n-nodes-base.manualTrigger` | 1 |
| Schedule Trigger | `n8n-nodes-base.scheduleTrigger` | 1.2 (up to 1.4) |
| Webhook | `n8n-nodes-base.webhook` | 2 (up to 2.3) |
| Respond to Webhook | `n8n-nodes-base.respondToWebhook` | 1.5 |
| n8n Form Trigger | `n8n-nodes-base.formTrigger` | 2.2 (up to 2.8) |
| Chat Trigger | `@n8n/n8n-nodes-langchain.chatTrigger` | 1.1 (up to 1.5) |
| Error Trigger | `n8n-nodes-base.errorTrigger` | 1 |
| Execute Workflow Trigger (sub-workflow start) | `n8n-nodes-base.executeWorkflowTrigger` | 1.1 |
| Execute Sub-workflow | `n8n-nodes-base.executeWorkflow` | 1.2 |
| HTTP Request | `n8n-nodes-base.httpRequest` | 4.2 (up to 4.5) |
| Edit Fields (Set) | `n8n-nodes-base.set` | 3.4 |
| If | `n8n-nodes-base.if` | 2.2 |
| Switch | `n8n-nodes-base.switch` | 3.2 |
| Filter | `n8n-nodes-base.filter` | 2.2 |
| Code | `n8n-nodes-base.code` | 2 |
| Merge | `n8n-nodes-base.merge` | 3 |
| Loop Over Items | `n8n-nodes-base.splitInBatches` | 3 |
| Split Out / Aggregate / Limit / Sort | `n8n-nodes-base.splitOut` / `aggregate` / `limit` / `sort` | 1 |
| Remove Duplicates | `n8n-nodes-base.removeDuplicates` | 2 |
| Wait | `n8n-nodes-base.wait` | 1.1 |
| Data table | `n8n-nodes-base.dataTable` | 1 |
| No Operation | `n8n-nodes-base.noOp` | 1 |
| Sticky Note | `n8n-nodes-base.stickyNote` | 1 |
| Gmail / Gmail Trigger | `n8n-nodes-base.gmail` / `gmailTrigger` | 2.1 / 1.3 |
| Google Sheets | `n8n-nodes-base.googleSheets` | 4.5 (up to 4.7) |
| Telegram / Telegram Trigger | `n8n-nodes-base.telegram` / `telegramTrigger` | 1.2 / 1.2 |
| Slack | `n8n-nodes-base.slack` | 2.3 |
| Send Email (SMTP) | `n8n-nodes-base.emailSend` | 2.1 |
| RSS Read | `n8n-nodes-base.rssFeedRead` | 1.1 |
| AI Agent | `@n8n/n8n-nodes-langchain.agent` | 2.2 (3.x on newest) |
| Basic LLM Chain | `@n8n/n8n-nodes-langchain.chainLlm` | 1.7 |
| Information Extractor / Text Classifier | `@n8n/n8n-nodes-langchain.informationExtractor` / `textClassifier` | 1.2 / 1.1 |
| OpenAI Chat Model | `@n8n/n8n-nodes-langchain.lmChatOpenAi` | 1.2 |
| Anthropic Chat Model | `@n8n/n8n-nodes-langchain.lmChatAnthropic` | 1.3 |
| Google Gemini Chat Model | `@n8n/n8n-nodes-langchain.lmChatGoogleGemini` | 1 |
| Simple Memory | `@n8n/n8n-nodes-langchain.memoryBufferWindow` | 1.3 |
| Structured Output Parser | `@n8n/n8n-nodes-langchain.outputParserStructured` | 1.2 |
| Call n8n Workflow Tool | `@n8n/n8n-nodes-langchain.toolWorkflow` | 2.2 |

Versions in the middle column import cleanly on most 2.x instances; newer versions exist where noted. Prefer the one the user's instance shows.

## Verified parameter shapes

**Schedule Trigger** — every day 08:00 / every 15 min / cron:
```json
{ "rule": { "interval": [ { "field": "days", "triggerAtHour": 8 } ] } }
{ "rule": { "interval": [ { "field": "minutes", "minutesInterval": 15 } ] } }
{ "rule": { "interval": [ { "field": "cronExpression", "expression": "0 8 * * 1-5" } ] } }
```

**Webhook** (respond later via Respond to Webhook):
```json
{ "httpMethod": "POST", "path": "new-lead", "responseMode": "responseNode", "options": {} }
```
Body arrives at `$json.body`, query at `$json.query`, headers at `$json.headers`.

**Respond to Webhook**:
```json
{ "respondWith": "json", "responseBody": "={{ { ok: true, id: $json.id } }}", "options": { "responseCode": 200 } }
```

**Edit Fields (Set) 3.4**:
```json
{ "assignments": { "assignments": [
    { "id": "a1", "name": "fullName", "value": "={{ $json.first }} {{ $json.last }}", "type": "string" },
    { "id": "a2", "name": "total", "value": "={{ $json.price * $json.qty }}", "type": "number" }
] }, "options": {} }
```
Types: `string`, `number`, `boolean`, `array`, `object`. Add `"includeOtherFields": true` to keep incoming fields.

**If 2.2** (Filter uses the same `conditions` block):
```json
{ "conditions": {
    "options": { "caseSensitive": true, "leftValue": "", "typeValidation": "strict", "version": 2 },
    "conditions": [ { "id": "c1", "leftValue": "={{ $json.total }}", "rightValue": 100,
                      "operator": { "type": "number", "operation": "gt" } } ],
    "combinator": "and" },
  "options": {} }
```
Operators: string `equals|notEquals|contains|notContains|startsWith|endsWith|regex|exists|notExists|empty|notEmpty`; number `equals|notEquals|gt|gte|lt|lte`; boolean `true|false` (add `"singleValue": true`); dateTime `after|before`. Use `"typeValidation": "loose"` when input types vary.

**HTTP Request 4.2**:
```json
{ "method": "POST", "url": "https://api.example.com/items",
  "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
  "sendBody": true, "specifyBody": "json", "jsonBody": "={{ JSON.stringify({ name: $json.name }) }}",
  "options": {} }
```
GET with query: `"sendQuery": true, "queryParameters": { "parameters": [ { "name": "q", "value": "={{ $json.term }}" } ] }`. For an app with a native credential: `"authentication": "predefinedCredentialType", "nodeCredentialType": "<credentialName>"`.

**Code 2** (default mode runs once for all items):
```json
{ "jsCode": "return $input.all().map(i => ({ json: { ...i.json, ok: true } }));" }
```
Per item: `"mode": "runOnceForEachItem"`, return `{ json: {...} }` for `$input.item`.

**Telegram — send message**:
```json
{ "chatId": "123456789", "text": "=New lead: {{ $json.name }}", "additionalFields": { "appendAttribution": false } }
```

**Error Trigger → alert text** (in the alert node):
`"=Workflow {{ $json.workflow.name }} failed at {{ $json.execution.lastNodeExecuted }}: {{ $json.execution.error.message }}\n{{ $json.execution.url }}"`

**AI Agent** (tools agent, prompt from previous node):
```json
{ "promptType": "define", "text": "={{ $json.message }}",
  "options": { "systemMessage": "You are ... Answer in Portuguese. Output: ..." } }
```
With a Chat Trigger in front, omit `promptType`/`text` (it reads `chatInput` automatically). Language model sub-node, e.g. OpenAI Chat Model: `{ "model": { "__rl": true, "mode": "list", "value": "gpt-4.1-mini" }, "options": {} }` — confirm the model name exists for the user's account.

**Simple Memory** keyed by chat/user: `{ "sessionIdType": "customKey", "sessionKey": "={{ $json.chatId }}", "contextWindowLength": 10 }`.

**Resource locators** (`__rl`): fields that pick a sheet/channel/list use `{ "__rl": true, "mode": "id" | "list" | "url", "value": "..." }`. When you don't know the ID, use `"mode": "list", "value": ""` and tell the user to pick it in the node.

## Sticky note
```json
{ "id": "...", "name": "Note: why dedupe", "type": "n8n-nodes-base.stickyNote", "typeVersion": 1,
  "position": [200, -200], "parameters": { "content": "## Why\nThe form can be submitted twice...", "height": 160, "width": 300 } }
```
