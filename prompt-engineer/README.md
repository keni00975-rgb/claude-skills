# prompt-engineer (v1.2)

A Claude skill that writes, improves or shortens prompts for any AI (ChatGPT, Claude, Gemini, image models, agents), so the job is done right the first time with the fewest **total** tokens: prompt + answer + retries.

## What it does

- Collects the five essentials (goal, audience, deliverable, constraints, quality bar) and asks at most three short questions.
- Writes the prompt with a compact skeleton and states the output length and format, the biggest saving.
- Cuts words, never information: removes filler, repeated rules and vague adjectives.
- Adapts to the target: reasoning models, small models, agents, reusable system prompts, image models.
- Checks for passwords and personal data and replaces them with `{{placeholders}}`.
- When shortening a prompt, shows the size before and after.

## Install

- **Claude.ai:** zip this folder and upload it under **Plugins** (or *Customize → Skills*).
- **Claude Code:** copy this folder to `~/.claude/skills/prompt-engineer/`.

## Use

- "Make a prompt for an AI to summarise articles for me."
- "Shorten this system prompt without losing quality: …"
- "Write an image prompt for a cosy coffee shop logo."

It only triggers when the deliverable is a prompt. To get the task itself done, just ask for the task.

## Files

| Path | Purpose |
|---|---|
| `SKILL.md` | The skill (single file, no dependencies) |

## License

[CC BY-NC 4.0](../LICENSE): free to use and adapt with credit to Kenneth ([keni00975-rgb/claude-skills](https://github.com/keni00975-rgb/claude-skills)); no commercial use without permission.
