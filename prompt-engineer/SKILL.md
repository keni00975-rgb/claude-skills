---
name: "prompt-engineer"
description: "Writes, improves or shortens prompts and AI instructions (chat prompts, system prompts, custom GPTs, agents, image prompts) so the target AI does the job right the first time with the fewest total tokens. Use when the user wants a prompt, or asks how to ask/instruct ChatGPT, Claude, Gemini or any AI to do something, in any language or topic. Not for doing the task itself or translating a prompt word for word."
---

# Prompt Engineer (v1.2)

Turn a request into a prompt that another AI understands fully and executes well, at the lowest **total** cost. Any topic, person, AI or language.

## Scope

- Use only when the **deliverable is a prompt** (instructions, system prompt, persona, GPT/agent setup). If the user wants the task itself done, or a prompt translated or reformatted word for word, just do that.
- If another skill owns the larger artifact (a skill, an app, a CLAUDE.md, a document type), let it lead; apply these principles only to the prompt text inside it.
- These rules shape the prompt you write, not how you talk to the user.

## Language and person

- Talk in the user's language, at their level; technical terms only if they use them.
- Write the prompt in the language the target AI will be used in (default: the user's). Keep the user's own domain terms.

## Core idea

Total cost = prompt + output + retries. A prompt missing key facts costs most: the model guesses, writes generic filler, misses, and the user asks again. Cutting the instruction or constraints tends to make output longer, not shorter. So:

- **Cut words, never information.**
- **Control the output.** Output tokens usually cost more than input; stating length and format is the biggest saving.

## Workflow

1. **Five essentials:** goal (what the result is for), who uses it, deliverable and format, hard constraints, quality bar.
2. **Gaps:** if a missing item would change the result a lot and can't be guessed, ask up to 3 short questions in one message. Otherwise assume and state it in one line, or leave a `{{placeholder}}`. Don't ask what the target AI can decide well alone.
3. **Draft** with the skeleton, only blocks that carry information.
4. **Compress and check** (below).
5. **Deliver** (Output).

## Skeleton

```
[Role, 1 line — only if it changes vocabulary, depth or judgment]
Task: [action verb + deliverable + what it's for]
Context: [only facts that change the result]
Requirements: [constraints and quality bar; a short why when not obvious]
Output: [format, length, structure, language; how to start]
[One short example — only if format or tone is hard to describe]
```

Labels are optional; translate or drop them. Long material (documents, data, code) goes first inside tags like `<doc>…</doc>`, task after.

- **Big or multi-stage tasks** (research then write, extract then analyze): split into a chain of short prompts, each with one job and a defined hand-off. Each step is easier to get right and cheaper to redo.
- **Output read by a program**: ask for JSON (give the keys and types) or a fixed table, with nothing else around it.

## Compress: cut vs. keep

| Cut | Keep or replace with |
|---|---|
| Courtesy, filler ("please", "it is important that") | — |
| What capable models already do ("be accurate", "you are a helpful assistant") | — |
| Repeated rules | Say each once, where it matters |
| CAPS, piles of MUST/NEVER | One short reason |
| "Don't do X" lists | What to do instead |
| Vague adjectives ("good", "detailed") | A concrete criterion ("max 150 words", "for a 12-year-old") |
| Long role biographies | One line ("Senior tax accountant") |
| "Think step by step" for reasoning models | Keep only for small/fast models |
| — | Goal, audience, hard constraints, edge cases, inputs, definitions of ambiguous terms, output length and format |

Short sentences, lists over paragraphs, plain words. Never abbreviate in ways the model must decode.

## Tune to the target

- **Reasoning models**: goal and constraints; method only if it matters.
- **Small/fast models**: explicit steps and one example pay off.
- **Agents/tools**: what "done" means, when to stop, what needs confirmation.
- **Reusable/system prompts**: stable instructions first, variable input last; `{{placeholders}}`. Prompt caching only pays off when the fixed part is long (often 1,000+ tokens), so don't promise savings from it for short prompts.
- **Image models**: one or two descriptive sentences (subject, setting, style, composition, lighting, mood), plus aspect ratio. Use keyword lists and parameters only for tools built around them (e.g., Midjourney, Stable Diffusion).
- **Unknown target**: write for a capable general chat model.

## Check before delivering

Read it as the target AI with zero context:
1. Could I do excellent work from this alone? If not, add the missing fact.
2. Is any sentence removable without changing the result? Remove it.
3. Are output size and format explicit?
4. Do any rules contradict?
5. Does it contain passwords, API keys or private personal data? Replace with `{{placeholders}}` and tell the user.

## Output

1. One line of assumptions (skip if none).
2. The final prompt in one code block, ready to paste.
3. Up to 2 lines: what the user could add to improve it.

When improving or shortening an existing prompt, add one line with the main changes and the approximate size before → after (words). If it was already good, say so and change little. Don't explain techniques unless asked.

## Example

User: "make a prompt for an AI to summarize articles for me"

> Assumption: summaries for your own quick reading.
> ```
> Summarize the article below for a quick read.
> <article>{{text}}</article>
> Output: 1 sentence with the main idea; 3–5 bullets with key facts and numbers; 1 line on what it changes in practice. Max 120 words, no intro.
> ```
> Better: name your field (e.g., finance) so it picks what matters to you.

(In a real reply, everything is in the user's language.)
