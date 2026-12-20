# n8n expressions cheat sheet

Expressions go inside `{{ }}` in any field; in JSON the field value starts with `=`. They are JavaScript (one expression, or an IIFE for multi-line logic).

## Reading data

| Need | Expression |
|---|---|
| Field of the current item (direct parent) | `{{ $json.email }}` / `{{ $json["first name"] }}` |
| Same item from an earlier node (safe after branches/merges) | `{{ $('Get lead').item.json.email }}` |
| First / last item of a node | `{{ $('Get rows').first().json.id }}` / `.last()` |
| All items of a node (array) | `{{ $('Get rows').all().map(i => i.json.name).join(', ') }}` |
| All input items (in Code) | `$input.all()`; current item in per-item mode: `$input.item` |
| Item index | `{{ $itemIndex }}` |
| Webhook body / query / headers | `{{ $json.body.name }}`, `{{ $json.query.id }}`, `{{ $json.headers['x-signature'] }}` |
| Binary file name | `{{ $binary.data.fileName }}` |
| Execution id / workflow name | `{{ $execution.id }}`, `{{ $workflow.name }}` |
| Non-secret variables (paid plans) | `{{ $vars.COMPANY_NAME }}` |

Rule: use `$json` only right after the single node that produced the data. Anywhere else (after If/Switch/Merge, inside loops, several nodes later), reference the node by name: `$('Node name').item.json`.

## Safe defaults and transforms

```
{{ $json.phone ?? 'no phone' }}
{{ $json.customer?.address?.city }}
{{ $json.name.trim().toLowerCase() }}
{{ $json.tags.includes('vip') }}
{{ $json.items.filter(i => i.qty > 0).length }}
{{ $json.price.toFixed(2) }}
{{ Number($json.amount).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' }) }}
{{ JSON.stringify($json) }}
{{ $json.text.split('\n')[0] }}
```

n8n extras: `.isEmpty()`, `.isNotEmpty()`, `.extractEmail()`, `.extractUrl()`, `.toTitleCase()`, `.removeDuplicates()`, `.sum()`, `.average()`, `.first()`, `.last()`, `.chunk(n)`, `.pluck('field')`.

Multi-line logic (IIFE):
```
{{ (() => {
  const total = $json.items.reduce((s, i) => s + i.price * i.qty, 0);
  return total > 500 ? 'high' : 'normal';
})() }}
```

## Dates (Luxon)

```
{{ $now }}                                   // now, workflow timezone
{{ $today }}                                 // today 00:00
{{ $now.setZone('America/Sao_Paulo').toFormat('dd/MM/yyyy HH:mm') }}
{{ $now.minus({ days: 1 }).toISODate() }}    // yesterday, 2026-12-18
{{ $now.startOf('month').toISO() }}
{{ DateTime.fromISO($json.created_at).toFormat('dd LLL', { locale: 'pt-BR' }) }}
{{ DateTime.fromFormat($json.data, 'dd/MM/yyyy') }}
{{ $now.diff(DateTime.fromISO($json.due), 'days').days > 3 }}
{{ $now.weekday }}                           // 1 = Monday ... 7 = Sunday
```

Set the workflow timezone (Workflow settings) so `$now` and schedules agree.

## JSON bodies

In HTTP Request `jsonBody`, build an object and stringify:
`={{ JSON.stringify({ name: $json.name, tags: $json.tags }) }}`
Or write JSON with embedded expressions; strings need quotes: `{ "name": "{{ $json.name }}", "qty": {{ $json.qty }} }`.

## Common mistakes

- `[object Object]` in a message → you passed an object; pick a field or `JSON.stringify` it.
- "Referenced node is unexecuted" → that node didn't run on this path; reference a node that always runs, or use `$('Node').isExecuted`.
- Wrong item paired after Merge/Loop → reference by node name with `.item`, or use `.itemMatching($itemIndex)`.
- Number compared as string → convert with `Number()` or set If "type validation" to loose.
- `$env.X` fails → blocked by default since 2.0; use credentials or `$vars`.
