<div align="center">

# Claude Skills

**Ready-to-use instructions that guide Claude through specialised tasks: business strategy, prompt writing, animated reels, n8n automation and reading public web pages.**

![Skills](https://img.shields.io/badge/skills-5-8a6d3b)
![Works with](https://img.shields.io/badge/works%20with-Claude.ai%20%7C%20Claude%20Code-c8a97e)
![Language](https://img.shields.io/badge/answers%20in-your%20language-6b5b45)
[![License: CC BY-NC 4.0](https://img.shields.io/badge/license-CC%20BY--NC%204.0-a0855b)](LICENSE)

[Skills](#skills) · [Install](#install) · [How a skill works](#how-a-skill-works) · [Quality](#quality-and-safety) · [Changelog](CHANGELOG.md) · [License](#license) · [Disclaimer](#disclaimer) · [Português](#em-português)

</div>

---

## Skills

| Skill | Version | Category | What it does |
|---|:---:|---|---|
| [**business-strategist**](business-strategist/) | 2.4 | Business | Helps brainstorm, analyse and plan business ideas, from side hustles to larger companies. Educational only, not financial advice. Three modes: Explorer, Analyst and Executor. |
| [**prompt-engineer**](prompt-engineer/) | 1.2 | Productivity | Writes, improves or shortens prompts for any AI, topic or language, aiming for good results with fewer total tokens. |
| [**animated-reels**](animated-reels/) | 1.2.1 | Content | Turns an idea into a finished vertical video (1080×1920) with script, narration, word-by-word captions and motion graphics in paper, 3D or presenter style. Runs locally with Python and ffmpeg. |
| [**n8n-automation**](n8n-automation/) | 1.2 | Automation | Plans, builds, tests and hands off n8n workflows (AI agents, webhooks, schedules) built to import cleanly, with a static checker for leaked secrets and broken webhook paths. |
| [**obscura-kf**](obscura-kf/) | 1.1.1 | Research | Opens a public web page or PDF by its address (news, laws, government sites) and extracts clean text, tables and links, marking crossed-out text. Follows robots.txt and stops when a site refuses. Does not check whether a law is in force. |

Every skill is generic: it works for anyone and replies in the user's language. The instructions themselves are written in English, which models follow most reliably.

## Install

Each folder is one self-contained skill. The folder name matches the skill `name`.

**Claude.ai (web, desktop and mobile)**

1. Download the skill folder (or the whole repo: **Code → Download ZIP**) and zip the skill folder on its own, e.g. `n8n-automation.zip`.
2. In Claude, open **Plugins** in the sidebar (or *Customize → Skills* on older layouts) and choose **Upload**.
3. Upload the ZIP. The skill turns on automatically when a request matches its description.

**Claude Code**

```bash
git clone https://github.com/keni00975-rgb/claude-skills.git
cp -r claude-skills/n8n-automation ~/.claude/skills/        # all projects
# or: cp -r claude-skills/n8n-automation .claude/skills/   # one project only
```

Skills enabled on claude.ai also sync to Claude Code when you sign in with the same account. Run `/skills` to check.

## How a skill works

```
skill-name/
├── SKILL.md        # required: name + description (when to use) and the instructions
├── README.md       # what it does, how to use it, what is inside
├── references/     # optional: detailed guides Claude reads only when needed
├── scripts/        # optional: code Claude runs (Python, no secrets)
└── tests/          # optional: test plans and test helpers
```

Claude reads only the short `description` of every installed skill. When a request matches, it loads that skill's `SKILL.md`, and opens `references/` or runs `scripts/` only if the task needs them. This keeps conversations fast and cheap.

## Quality and safety

- **Reviewed before release.** Each version is reviewed and checked with sample cases before it is published; notes on what was and was not tested live in each skill's README.
- **No secrets, no personal data.** Skills never ask for API keys or passwords in the chat. Keys go in environment variables on your own machine.
- **Pinned downloads.** When a skill downloads its own scripts (animated-reels), it uses a fixed commit and checks every file's SHA-256 before running anything.
- **Versioned.** Every release is listed in the [changelog](CHANGELOG.md), and older versions stay in the git history.

## License

Created by **Kenneth** ([@keni00975-rgb](https://github.com/keni00975-rgb)). Licensed under [CC BY-NC 4.0](LICENSE).

- **You can** use these skills, share them and adapt them, for free.
- **You must** give credit: name the author, link to this repository and say if you changed something.
- **You cannot** sell them or use them commercially (including adapted versions) without written permission.

Suggested credit: `Based on "skill-name" by Kenneth (github.com/keni00975-rgb/claude-skills), CC BY-NC 4.0.`

For commercial use, open an issue in this repository.

## Disclaimer

These skills are provided **as is**, for educational and productivity purposes, with no warranty of any kind (see Section 5 of the [license](LICENSE)).

- AI output can be wrong, incomplete or out of date. Always review it before you use it.
- Nothing here is financial, legal, tax or professional advice, and no result, income or profit is promised.
- You are responsible for the decisions you make, the content you publish and the automations you run, including any costs from third-party services (AI providers, n8n, ad platforms).
- The author is not liable for any loss or damage arising from the use of these skills.

## Em português

Skills prontas que orientam o Claude em tarefas específicas: estratégia de negócios, criação de prompts, reels animados, automações no n8n e leitura de páginas públicas. Todas respondem no idioma de quem usa, inclusive português.

**Como instalar no claude.ai:** baixe a pasta da skill, compacte em `.zip`, abra **Plugins** (ou *Personalizar → Skills*) no Claude e envie o arquivo. **No Claude Code:** copie a pasta para `~/.claude/skills/`.

**Aviso:** as skills são oferecidas como estão, sem garantia de resultado. A IA pode errar, então revise tudo antes de usar. Nada aqui é consultoria financeira, jurídica ou profissional, e quem usa é responsável pelas próprias decisões.

**Licença:** CC BY-NC 4.0. Pode usar, compartilhar e adaptar de graça, desde que dê os créditos ao autor (Kenneth) com o link deste repositório. Não é permitido vender nem usar comercialmente sem autorização por escrito.
