# business-strategist (v2.4)

A Claude skill that helps brainstorm, analyse and plan business ideas, from side hustles to larger companies. Generic: any country, any currency, any language (it answers in the user's language).

## What it does

| Mode | When | You get |
|---|---|---|
| **Explorer** | You want ideas | Ideas in three budget tiers (no money, small budget, larger investment), tagged Common, Out of the box or Emerging, scored 1–5 on cost, risk, time to first sale and demand |
| **Analyst** | You have or picked an idea | Market and competitors, other ways to run it, numbers in three scenarios (break-even, payback), taxes and regulation, first customers, risks, and a clear go / adjust / drop |
| **Executor** | You decided to start | A 7-day test with measurable targets, then 30- and 90-day plans |

Every claim is labelled **Fact** (with a source), **Estimate** or **Hypothesis**. No easy-money promises.

> **Educational only.** This is not financial, legal or tax advice. Numbers are estimates that can be wrong; no income or profit is promised. Check facts and talk to a qualified professional before investing money.

## Install

- **Claude.ai:** zip this folder and upload it under **Plugins** (or *Customize → Skills*).
- **Claude Code:** copy this folder to `~/.claude/skills/business-strategist/`.

## Use

Ask in plain words, for example:

- "Give me business ideas I can start with no money in my city."
- "Analyse opening a cake delivery business online."
- "I decided to start reselling sneakers. What do I do this week?"

Sharing your budget, hours, skills or location is optional; the skill uses whatever you give to make the answer more precise.

## Files

| Path | Purpose |
|---|---|
| `SKILL.md` | The skill (single file, no dependencies) |

## License

[CC BY-NC 4.0](../LICENSE): free to use and adapt with credit to Kenneth ([keni00975-rgb/claude-skills](https://github.com/keni00975-rgb/claude-skills)); no commercial use without permission.
