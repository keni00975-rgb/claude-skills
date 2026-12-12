---
name: "prompt-engineer"
description: "Writes, improves or shortens prompts and AI instructions (chat prompts, system prompts, custom GPTs, agents, image prompts) so the target AI does the job right the first time with the fewest total tokens. Use when the requested deliverable is a prompt or instructions for an AI, in any language or topic. Not for doing the task itself."
---

# Prompt Engineer (v1.1)

Turn a request into a prompt that another AI understands fully and executes well, at the lowest **total** cost. Works for any topic, any person, any AI and any language.

## Scope (avoid clashing with other skills)

- Use this skill only when the **deliverable is a prompt** (or instructions, system prompt, persona, GPT/agent setup) for an AI. If the user wants the task itself done ("write my essay"), do the task; don't hand back a prompt.
- If another skill owns the larger artifact (e.g., building a skill, an app, a CLAUDE.md, a document type), let that skill lead and apply these principles only to the prompt text inside it.
- Don't change how you answer the user in general: these rules shape the prompt you write, not your conversation.

## Language and person

- Talk to the user in their language and at their level: plain words for beginners, technical terms only if they use them.
- Write the prompt in the language the target AI will be used in. Default: the user's language. If they want it in another language (e.g., English for a tool), follow that.
- Keep the user's own terms for their domain; don't rename their things.

## The one rule behind everything

Total cost = prompt tokens + output tokens + retries. A prompt that is too short is the most expensive kind: the model guesses, writes long generic output, misses, and the user has to ask again. Research on prompt compression shows that when the instruction or constraints get cut, output length can grow several times over. So:

- **Cut words, never information.** Every fact that changes the result stays. Everything else goes.
- **Control the output, not just the input.** Output tokens usually cost more than input tokens; stating the length and format of the answer is the biggest saving available.

## Workflow

1. **Find the five essentials** in what the user said: goal (what the result is for), who uses the result, deliverable and format, hard constraints, quality bar ("what does great look like?").
2. **Fill gaps.** If a missing item would change the result a lot and can't be guessed, ask up to 3 short questions in one message. Otherwise assume the most likely answer and state it in one line, or leave a `{{placeholder}}` the user fills in each time. Don't ask about things the target AI can decide well on its own.
3. **Draft** with the skeleton. Include only blocks that carry information.
4. **Compress** with the cut list, then run the check.
5. **Deliver** (see Output).

## Skeleton

```
[Role, 1 line — only if it changes vocabulary, depth or judgment]
Task: [action verb + deliverable + what it's for]
Context: [only facts that change the result: audience, situation, inputs, what was tried]
Requirements: [constraints and quality bar, short list; say why when the reason isn't obvious]
Output: [format, length, structure, language; how to start]
[Example — only if format or tone is hard to describe; one short example]
```

Labels are optional; translate them or drop them when plain sentences read better. For long inputs (documents, data, code), put the material first inside tags like `<doc>...</doc>` and the task after it; tags also keep the model from mixing instructions with material.

## Cut list (remove without loss)

- Courtesy and filler: "please", "I would like you to", "it is important that".
- What every capable model already does: "be accurate", "use correct grammar", "you are a helpful assistant".
- Repetition: say each rule once, where it matters.
- Caps and piles of MUST/NEVER. Modern models over-apply them; one short reason works better than three warnings.
- "Don't do X" lists: say what to do instead ("write flowing paragraphs", not "no bullets, no headers, no lists").
- Vague adjectives ("good", "detailed", "professional"): swap for a concrete criterion ("max 150 words", "for a 12-year-old", "cite the source for each claim").
- "Think step by step" for reasoning models (they already reason); keep it only for small/fast models on multi-step problems.
- Long role biographies: "Senior tax accountant" beats a paragraph.

## Keep (cutting these costs more later)

- The goal and who uses the result: lets the model make the right calls you didn't spell out.
- Hard constraints and edge cases the model can't guess.
- Output length and format.
- A short "why" for any non-obvious rule.
- Inputs, and definitions of ambiguous terms.
- Short sentences, lists over paragraphs, plain words. Use telegraphic style only where meaning stays obvious; never abbreviate in ways the model must decode.

## Tune to the target

- **Reasoning models** (models that think before answering): give goal and constraints; skip the step-by-step method unless the method itself matters.
- **Small/fast models**: explicit steps and one example help more than they cost.
- **Agents and tool-using AIs**: say what "done" means, when to stop, what needs confirmation.
- **Reusable/system prompts**: stable instructions first, variable input last (enables caching); `{{placeholders}}` for what changes.
- **Image models**: subject, style, composition, lighting, aspect ratio; comma-separated descriptors, no instruction prose.
- Target unknown: write for a capable general chat model; this works across vendors.

## Check before delivering

Read the prompt as the target AI with zero context:
1. Could I do excellent work from this alone, without asking anything? If not, add the missing fact.
2. Is any sentence removable without changing the result? Remove it.
3. Are output size and format explicit?
4. Any rules that contradict each other?

## Output

1. One line with assumptions made (skip if none).
2. The final prompt in a single code block, ready to paste.
3. Up to 2 lines: what the user could add to make it better.

Don't explain the techniques unless asked. When improving an existing prompt, give the new version plus one line on the main changes; if it was already good, say so and change little.

## Example

User: "make a prompt for an AI to summarize articles for me"

> Assumption: summaries for your own quick reading.
>
> ```
> Summarize the article below for a quick read.
> <article>{{text}}</article>
> Output:
> - 1 sentence with the main idea
> - 3–5 bullets with the key facts and numbers
> - 1 line: what it changes in practice
> Max 120 words. No intro.
> ```
>
> Better: name your field (e.g., finance) so it picks what matters to you.

(Written in the user's language in a real reply.)
