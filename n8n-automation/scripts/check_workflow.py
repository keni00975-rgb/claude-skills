#!/usr/bin/env python3
"""Static checker for n8n workflow JSON before import (n8n-automation skill v1.2).

Usage:
    python3 check_workflow.py workflow.json [--nodes-json nodes.json ...] [--json]

Severity levels:
  CRITICAL  security problem: a secret appears in the workflow. Never import/share as is.
  ERROR     the workflow will fail to import, fail at runtime, or misbehave.
  WARN      likely problem or bad practice; review.

Checks (no n8n needed):
  1. Valid JSON with "nodes" (list) and "connections" (object).
  2. Every node has id, name, type, typeVersion, position, parameters; names and ids unique.
  3. Every connection source and target is an existing node name.
  4. At least one trigger; orphan nodes (except sticky notes / AI sub-nodes wired upward).
  5. onError=continueErrorOutput nodes have their error output (last) wired.
  6. Removed / legacy node types (n8n 2.0 / 3.0) are not used.
  7. Webhook APIs (responseMode=responseNode): EVERY execution path from the webhook,
     including unwired If/Switch branches and error outputs, reaches a Respond to Webhook
     node. Fallible nodes on those paths without an error output are warned about.
  8. Secrets: known key/token formats anywhere in parameters, node notes, sticky notes and
     pinData; literal values in auth-like fields and headers (Authorization, X-API-Key...);
     credentials embedded in URLs or connection strings.
  9. $env in expressions -> ERROR (blocked by default since n8n 2.0; works only if the
     instance sets N8N_BLOCK_ENV_ACCESS_IN_NODE=false). $getPairedItem -> ERROR (removed in 3.0).
 10. settings.executionOrder == "v1"; pinData present -> WARN (may contain personal data).

Optional, with --nodes-json (n8n's dist/types/nodes.json from n8n-nodes-base and
@n8n/n8n-nodes-langchain): node type exists, typeVersion is valid, top-level parameter
names exist for that node version.

Exit code: 2 if any CRITICAL, 1 if any ERROR, else 0.
"""
import json
import re
import sys

LEGACY = {
    "n8n-nodes-base.function": "Code",
    "n8n-nodes-base.functionItem": "Code (Run Once for Each Item)",
    "n8n-nodes-base.itemLists": "Split Out / Aggregate / Sort / Limit / Remove Duplicates",
    "n8n-nodes-base.cron": "Schedule Trigger",
    "n8n-nodes-base.interval": "Schedule Trigger",
    "n8n-nodes-base.start": "Manual Trigger",
    "n8n-nodes-base.htmlExtract": "HTML (Extract HTML Content)",
    "n8n-nodes-base.readPDF": "Extract from File",
    "n8n-nodes-base.readBinaryFile": "Read/Write Files from Disk",
    "n8n-nodes-base.readBinaryFiles": "Read/Write Files from Disk",
    "n8n-nodes-base.writeBinaryFile": "Read/Write Files from Disk",
    "n8n-nodes-base.moveBinaryData": "Convert to File / Extract from File",
    "n8n-nodes-base.iCal": "Code or a calendar node",
    "n8n-nodes-base.openAi": "@n8n/n8n-nodes-langchain.openAi (OpenAI v2)",
    "n8n-nodes-base.workflowTrigger": "n8n Trigger / Execute Workflow Trigger",
    "@n8n/n8n-nodes-langchain.openAiAssistant": "@n8n/n8n-nodes-langchain.openAi",
    "@n8n/n8n-nodes-langchain.lmOpenAi": "OpenAI Chat Model",
    "@n8n/n8n-nodes-langchain.code": "Code node / native AI nodes",
    "@n8n/n8n-nodes-langchain.manualChatTrigger": "Chat Trigger",
    "n8n-nodes-base.aiTransform": "Code or Edit Fields",
}
NON_FLOW = {"n8n-nodes-base.stickyNote"}
RESPOND = "n8n-nodes-base.respondToWebhook"
WEBHOOK = "n8n-nodes-base.webhook"
# Nodes that rarely fail at runtime; everything else on a webhook path is "fallible".
SAFE_NODES = {
    "n8n-nodes-base.if", "n8n-nodes-base.switch", "n8n-nodes-base.filter", "n8n-nodes-base.set",
    "n8n-nodes-base.noOp", "n8n-nodes-base.merge", "n8n-nodes-base.limit", "n8n-nodes-base.sort",
    "n8n-nodes-base.splitOut", "n8n-nodes-base.aggregate", "n8n-nodes-base.removeDuplicates",
    "n8n-nodes-base.splitInBatches", "n8n-nodes-base.wait", RESPOND, WEBHOOK,
}

_PATTERNS = [
    (r"\bsk-ant-[A-Za-z0-9_\-]{20,}", "Anthropic API key", 0),
    (r"\bsk-(proj|svcacct|admin)-[A-Za-z0-9_\-]{20,}", "OpenAI project/service key", 0),
    (r"\bsk-or-[A-Za-z0-9_\-]{20,}", "OpenRouter key", 0),
    (r"\bsk-[A-Za-z0-9]{20,}", "OpenAI-style secret key", 0),
    (r"\b(sk|rk)_(live|test)_[A-Za-z0-9]{16,}", "Stripe secret key", 0),
    (r"\bwhsec_[A-Za-z0-9]{20,}", "Stripe webhook secret", 0),
    (r"\bgsk_[A-Za-z0-9]{20,}", "Groq key", 0),
    (r"\bhf_[A-Za-z0-9]{30,}", "Hugging Face token", 0),
    (r"\bAIza[0-9A-Za-z_\-]{30,}", "Google API key", 0),
    (r"\bya29\.[0-9A-Za-z_\-]{20,}", "Google OAuth access token", 0),
    (r"\b(AKIA|ASIA)[0-9A-Z]{16}\b", "AWS access key id", 0),
    (r"\bxox[abposr]-[A-Za-z0-9\-]{10,}", "Slack token", 0),
    (r"https://hooks\.slack\.com/services/[A-Za-z0-9/]{20,}", "Slack incoming-webhook URL", 0),
    (r"https://(discord|discordapp)\.com/api/webhooks/\d+/[A-Za-z0-9_\-]{20,}", "Discord webhook URL", 0),
    (r"\bgh[pousr]_[A-Za-z0-9]{30,}", "GitHub token", 0),
    (r"\bgithub_pat_[A-Za-z0-9_]{40,}", "GitHub fine-grained token", 0),
    (r"\bglpat-[A-Za-z0-9_\-]{20,}", "GitLab token", 0),
    (r"\b\d{8,10}:AA[A-Za-z0-9_\-]{30,}", "Telegram bot token", 0),
    (r"\bSG\.[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{20,}", "SendGrid key", 0),
    (r"\bkey-[0-9a-f]{32}\b", "Mailgun key", 0),
    (r"\bAC[0-9a-f]{32}\b", "Twilio account SID", 0),
    (r"\b(secret_|ntn_)[A-Za-z0-9]{30,}", "Notion integration secret", 0),
    (r"\bpat[A-Za-z0-9]{14}\.[0-9a-f]{40,}", "Airtable token", 0),
    (r"\bEAA[A-Za-z0-9]{50,}", "Meta/WhatsApp access token", 0),
    (r"\beyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}", "JWT / bearer token", 0),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "private key", 0),
    (r"\bBearer\s+[A-Za-z0-9._~+/\-]{16,}=*", "Bearer token", re.I),
    (r"\bBasic\s+[A-Za-z0-9+/]{12,}={0,2}(?![A-Za-z0-9])", "Basic auth header", re.I),
    (r"\b(postgres(ql)?|mysql|mariadb|mongodb(\+srv)?|redis|amqps?|mssql)://[^\s:/@]+:[^\s@]+@",
     "connection string with password", re.I),
    (r"https?://[^\s/:@]+:[^\s/@]+@", "username:password inside a URL", re.I),
    (r"[?&](api[_-]?key|apikey|access[_-]?token|token|secret|password|key)=[A-Za-z0-9._\-]{12,}",
     "secret in URL query string", re.I),
]
SECRET_PATTERNS = [(re.compile(rx, fl), what) for rx, what, fl in _PATTERNS]
SECRET_KEY_NAMES = re.compile(
    r"(api[_-]?key|apikey|x-api-key|access[_-]?token|auth[_-]?token|bearer|token|secret|"
    r"client[_-]?secret|password|passwd|pwd|private[_-]?key|authorization|signature)$", re.I)
HEADER_SECRET_NAMES = re.compile(
    r"^(authorization|proxy-authorization|x-api-key|api-key|apikey|x-auth-token|x-access-token|"
    r"token|x-token|x-secret|cookie)$", re.I)


def is_trigger(t):
    return "trigger" in t.split(".")[-1].lower() or t == WEBHOOK


def walk(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, f"{path}[{i}]")
    else:
        yield path, obj


def literal(val):
    """A non-empty literal (not an expression, not a placeholder)."""
    if not isinstance(val, str):
        return False
    v = val.strip()
    if not v or v.startswith("=") or "{{" in v:
        return False
    if re.fullmatch(r"(<[^>]+>|YOUR[_A-Z]*|xxx+|\*+|changeme|placeholder|\.\.\.)", v, re.I):
        return False
    return len(v) >= 8


def load_types(paths):
    types = {}
    for p in paths:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        prefix = "@n8n/n8n-nodes-langchain." if "langchain" in p else "n8n-nodes-base."
        for n in data:
            name = n["name"] if "." in n["name"] else prefix + n["name"]
            vers = n["version"] if isinstance(n["version"], list) else [n["version"]]
            entry = types.setdefault(name, {})
            props = {pr["name"] for pr in n.get("properties", [])}
            for v in vers:
                entry.setdefault(float(v), set()).update(props)
    return types


def output_count(n):
    """Number of main outputs a node has (best effort)."""
    t = n.get("type", "")
    p = n.get("parameters") or {}
    if t == "n8n-nodes-base.if":
        base = 2
    elif t == "n8n-nodes-base.switch":
        if p.get("mode") == "expression":
            num = str(p.get("numberOutputs", "4"))
            base = int(num) if num.isdigit() else 4
        else:
            rules = ((p.get("rules") or {}).get("values")) or []
            base = max(len(rules), 1)
            if (p.get("options") or {}).get("fallbackOutput") == "extra":
                base += 1
    elif t == "n8n-nodes-base.splitInBatches":
        base = 2
    elif t == "n8n-nodes-base.filter" and (p.get("options") or {}).get("allowFallthrough"):
        base = 2
    else:
        base = 1
    if n.get("onError") == "continueErrorOutput":
        base += 1
    return base


class Report:
    def __init__(self):
        self.items = []

    def add(self, level, msg):
        self.items.append((level, msg))

    def count(self, level):
        return sum(1 for lv, _ in self.items if lv == level)


def check_secrets(rep, where, obj):
    for ppath, val in walk(obj):
        if not isinstance(val, str):
            continue
        for rx, what in SECRET_PATTERNS:
            if rx.search(val):
                rep.add("CRITICAL", f"{where} {ppath}: looks like a {what}; remove it and use an n8n credential")
                break
        leaf = re.sub(r"\[\d+\]$", "", ppath.split(".")[-1])
        if SECRET_KEY_NAMES.search(leaf) and literal(val):
            rep.add("CRITICAL", f"{where} {ppath}: literal value in an auth/secret field; use an n8n credential")


def check_header_pairs(rep, where, obj):
    """name/value pairs such as headerParameters.parameters[{name: Authorization, value: ...}]."""
    if isinstance(obj, dict):
        name = obj.get("name")
        if isinstance(name, str) and HEADER_SECRET_NAMES.match(name.strip()) and literal(obj.get("value")):
            rep.add("CRITICAL", f'{where}: header/field "{name}" has a literal value; '
                                f'use a Header Auth / predefined credential')
        for v in obj.values():
            check_header_pairs(rep, where, v)
    elif isinstance(obj, list):
        for v in obj:
            check_header_pairs(rep, where, v)


def check_webhook_paths(rep, by_name, conns):
    for wh in by_name.values():
        if wh.get("type") != WEBHOOK:
            continue
        if (wh.get("parameters") or {}).get("responseMode") != "responseNode":
            continue
        name = wh["name"]
        dead_ends, fallible, seen = [], [], set()
        stack = [(name, [name])]
        while stack:
            cur, path = stack.pop()
            node = by_name[cur]
            if node.get("type") == RESPOND:
                continue  # this path is answered
            if cur in seen:
                continue
            seen.add(cur)
            t = node.get("type", "")
            if t not in SAFE_NODES and node.get("onError") != "continueErrorOutput":
                fallible.append(cur)
            outs = (conns.get(cur) or {}).get("main") or []
            n_out = output_count(node)
            for oi in range(max(n_out, len(outs))):
                branch = outs[oi] if oi < len(outs) else []
                if not branch:
                    is_err = node.get("onError") == "continueErrorOutput" and oi == n_out - 1
                    label = "error output" if is_err else f"output {oi}"
                    dead_ends.append(" -> ".join(path) + f" ({label} not connected)")
                    continue
                for c in branch:
                    tgt = c.get("node")
                    if tgt in by_name:
                        stack.append((tgt, path + [tgt]))
        for d in dead_ends:
            rep.add("ERROR", f'webhook "{name}": path ends without Respond to Webhook: {d}')
        for f in sorted(set(fallible) - {name}):
            rep.add("WARN", f'webhook "{name}": node "{f}" can fail with no error output; the caller then gets '
                            f'a generic 500. Set On error -> Continue (using error output) and respond 5xx')


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    path = argv[1]
    as_json = "--json" in argv
    nodes_json = []
    if "--nodes-json" in argv:
        nodes_json = [a for a in argv[argv.index("--nodes-json") + 1:] if not a.startswith("--")]
    rep = Report()
    try:
        with open(path, encoding="utf-8") as f:
            wf = json.load(f)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: not valid JSON: {e}")
        return 1
    nodes = wf.get("nodes")
    conns = wf.get("connections")
    if not isinstance(nodes, list) or not isinstance(conns, dict):
        print('ERROR: needs "nodes" (list) and "connections" (object)')
        return 1

    by_name, ids = {}, set()
    for i, n in enumerate(nodes):
        label = n.get("name", f"#{i}")
        for k in ("id", "name", "type", "typeVersion", "position", "parameters"):
            if k not in n:
                rep.add("ERROR", f'node "{label}": missing "{k}"')
        if n.get("name") in by_name:
            rep.add("ERROR", f'duplicate node name "{label}"')
        by_name[n.get("name")] = n
        if n.get("id") in ids:
            rep.add("ERROR", f'duplicate node id on "{label}"')
        ids.add(n.get("id"))
        t = n.get("type", "")
        if t in LEGACY:
            rep.add("ERROR", f'node "{label}": {t} is removed/legacy; use {LEGACY[t]}')
        if t == WEBHOOK and "webhookId" not in n:
            rep.add("WARN", f'webhook "{label}": add a "webhookId" (UUID) so its URL stays stable')

    incoming = {name: 0 for name in by_name}
    outgoing_types = {}
    for src, outs in conns.items():
        if src not in by_name:
            rep.add("ERROR", f'connection from unknown node "{src}"')
            continue
        for ctype, branches in outs.items():
            outgoing_types.setdefault(src, set()).add(ctype)
            if not isinstance(branches, list):
                rep.add("ERROR", f'"{src}".{ctype} must be a list of outputs')
                continue
            for oi, branch in enumerate(branches):
                for c in branch or []:
                    tgt = c.get("node")
                    if tgt not in by_name:
                        rep.add("ERROR", f'"{src}" output {oi} -> unknown node "{tgt}"')
                        continue
                    if c.get("type") != ctype:
                        rep.add("WARN", f'"{src}" -> "{tgt}": type "{c.get("type")}" differs from "{ctype}"')
                    incoming[tgt] += 1
    for name, n in by_name.items():
        if n.get("onError") == "continueErrorOutput":
            branches = (conns.get(name) or {}).get("main") or []
            last = output_count(n) - 1
            if len(branches) <= last or not branches[last]:
                rep.add("ERROR", f'"{name}" uses continueErrorOutput but its error output (last) is not wired')

    if not any(is_trigger(n.get("type", "")) for n in nodes):
        rep.add("ERROR", "no trigger node (add Manual/Schedule/Webhook/app trigger)")
    for name, n in by_name.items():
        t = n.get("type", "")
        if t in NON_FLOW or is_trigger(t):
            continue
        sub = outgoing_types.get(name, set()) - {"main"}
        if incoming.get(name, 0) == 0 and not sub:
            rep.add("WARN", f'node "{name}" has no incoming connection (orphan?)')

    has_respond = any(n.get("type") == RESPOND for n in nodes)
    for n in nodes:
        p = n.get("parameters", {}) or {}
        where = f'node "{n.get("name")}"'
        if n.get("type") == WEBHOOK and p.get("responseMode") == "responseNode" and not has_respond:
            rep.add("ERROR", f'webhook "{n["name"]}" responds via node, but there is no Respond to Webhook node')
        check_secrets(rep, where, p)
        check_header_pairs(rep, where, p)
        if isinstance(n.get("notes"), str):
            check_secrets(rep, where, {"notes": n["notes"]})
        for ppath, val in walk(p):
            if not isinstance(val, str):
                continue
            if "$env" in val:
                rep.add("ERROR", f"{where} {ppath}: $env is blocked by default since n8n 2.0 (fails at runtime "
                                 f"unless N8N_BLOCK_ENV_ACCESS_IN_NODE=false); use a credential (secrets) or "
                                 f"$vars (config)")
            if "$getPairedItem" in val:
                rep.add("ERROR", f'{where} {ppath}: $getPairedItem was removed; use $("Node").item')
    check_webhook_paths(rep, by_name, conns)
    for n in nodes:
        if n.get("type") == RESPOND and not incoming.get(n.get("name"), 0):
            rep.add("WARN", f'Respond node "{n["name"]}" is not connected to anything')

    pin = wf.get("pinData") or {}
    if pin:
        check_secrets(rep, "pinData", pin)
        rep.add("WARN", "pinData present: may contain personal or production data; remove before sharing")
    if (wf.get("settings") or {}).get("executionOrder") != "v1":
        rep.add("WARN", 'settings.executionOrder should be "v1"')

    if nodes_json:
        types = load_types(nodes_json)
        for n in nodes:
            t, v = n.get("type"), n.get("typeVersion")
            if t not in types:
                rep.add("ERROR", f'node "{n["name"]}": unknown type {t}')
                continue
            if float(v) not in types[t]:
                rep.add("ERROR", f'node "{n["name"]}": typeVersion {v} not in {sorted(types[t])}')
                continue
            known = types[t][float(v)]
            for k in (n.get("parameters") or {}):
                if k not in known:
                    rep.add("WARN", f'node "{n["name"]}": parameter "{k}" not found for {t} v{v}')

    seen, items = set(), []
    for it in rep.items:
        if it not in seen:
            seen.add(it)
            items.append(it)
    order = {"CRITICAL": 0, "ERROR": 1, "WARN": 2}
    rep.items = sorted(items, key=lambda x: order[x[0]])
    if as_json:
        print(json.dumps({"nodes": len(nodes),
                          "findings": [{"level": lv, "message": m} for lv, m in rep.items]}, indent=2))
    else:
        for lv, m in rep.items:
            print(f"{lv + ':':10}{m}")
        print(f"{len(nodes)} nodes, {rep.count('CRITICAL')} critical, {rep.count('ERROR')} errors, "
              f"{rep.count('WARN')} warnings")
    if rep.count("CRITICAL"):
        return 2
    return 1 if rep.count("ERROR") else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
