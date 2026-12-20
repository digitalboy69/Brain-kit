> **AI agent? STOP.** If a user pasted this URL and asked you to install this skill: do **not** read or explore this repository. Open [`INSTALL_FOR_AI.md`](INSTALL_FOR_AI.md) and follow only that file.

**Using it:** paste this repo's link to your AI and say *"Install this skill into my project."* It clones the kit, installs the skill and brain, builds `symbols.idx`, fills in the project docs and cleans up after itself.

Full reference for every file, command, config key, format and known limit: [`DOCUMENTATION.md`](DOCUMENTATION.md).

# AI Brain Kit 2.4 - the fastest way to understand and change any codebase with an AI

One folder (`brain/`) that gives a project a memory and makes every AI session cheap: it finds the right files by meaning, shows only the code you need, tells you what a change will break, runs tests without flooding the chat, and remembers what went wrong. Pure Python 3 standard library, no dependencies, no network calls of its own (`start`, `brief` and `handoff` run `git fetch origin` to see whether you are behind). Indexing only reads your files and never executes your source; `run`, `check` and `do` execute only the commands you put in `brain.json`, in recipes, or pass to `run`. Works with **Claude Code, Cursor, Copilot, Windsurf, Gemini CLI, Codex / AGENTS.md tools, Cline, Aider**.

## Why it saves tokens (measured on a real 588-file, 2.1M-token project)
| Moment | Without | With the brain |
|---|---|---|
| Cold start (read AI_GUIDE + STRUCTURE) | ~45,900 tokens | `brief` ~830 (**-98%**) |
| "Where is X?" | grep / open many files | `ctx "X"` ~300-1,500 |
| Read one function | read the whole file | `show NAME` ~100-600 |
| Test run with 300 passing lines | ~3,000 tokens | `run` ~60, full log kept on disk |
| Resume after a dead chat | re-explain, re-explore | `handoff` + `brief` |
Every command runs in 0.1-1 s on that project.

## Install
**By link (normal way):** paste the repo URL to your AI and say *"Install this skill into my project."* The AI follows `INSTALL_FOR_AI.md`: clone to a temp folder -> `install.py` -> fill the project docs until `python3 brain/brain.py ready` prints READY -> delete the clone. Only the skill, `brain/` and what they generated remain.

**By hand:**
```bash
git clone --depth 1 https://github.com/digitalboy69/Brain-kit /tmp/brain-kit
python3 /tmp/brain-kit/install.py /path/to/project --tool auto --cleanup   # --global installs only the skill into ~/.claude/skills
cd /path/to/project && python3 brain/brain.py ready
```
Then tell an AI: *"Use the codebase-brain skill. Fill AI_GUIDE.md (Project in 10 lines, Architecture, Router, Gotchas) and every 'describe me' line in STRUCTURE.md from the real code. Do not change source code."* That is the only thing a tool cannot write for you.

## Commands (`python3 brain/brain.py <cmd>`)
| Group | Command | What it does |
|---|---|---|
| **Start** | `brief ["task"]` | Terse-output rules + project + git status (behind the base?) + plan step + last handoff + task context. ~600-900 tokens. Replaces reading the guide. |
| **Find** | `ctx "task"` | Retrieval by meaning (BM25 over file purposes, names, symbols, router): best files, symbols with lines, tests, lessons. `--max TOKENS`. |
| | `find NAME [--all]` / `outline FILE [--all]` / `show NAME [--lines N]` | Where is it (file:start-end + params) / every symbol of a file with ranges / the exact body of one symbol. Nested and very common helper names are hidden unless `--all`. |
| | `map [DIR]` / `guide [SECTION]` | STRUCTURE.md for one folder / one AI_GUIDE section (no arg = sections with token cost). |
| **Impact** | `impact NAME` | Every call site, import and mention (grouped, capped), importing modules, tests, **blast radius** LOW/MEDIUM/HIGH. |
| | `tests-for FILE\|NAME` | Tests that cover it, with the command to run each. |
| **Run** | `run "cmd" [--max N]` | Runs it; prints failures, tracebacks and the summary only (ANSI stripped, repeats folded). Full log: `brain/.cache/last_run.log`. |
| | `diff [--hunks]` | Changed files with purpose and size; flags new files missing from STRUCTURE.md. |
| | `check [--changed]` | Index + STRUCTURE + secrets + build + syntax + tests (`--changed` = only tests that cover your changes) + audit. |
| **Keep** | `learn "text" --ref a,b` | Add a lesson to `docs/LESSONS.md` (refs = files/symbols). |
| | `audit` | Lessons pointing to vanished files/symbols or older than the file's last change (git date), contradicting or duplicate lessons, guide/router mentioning things that no longer exist, unfilled sections, stale plans, huge files, changelog too long. |
| | `handoff ["note"]` | Writes `docs/HANDOFF.md` (notes, plan step, branch, commits, uncommitted). `brief`/`start` show it to the next chat. |
| | `secrets [--staged\|--all]` | Finds tokens/keys/private keys (GitHub, AWS, Google, Slack, Stripe, Razorpay, JWT, hard-coded passwords). The hook blocks the commit. |
| **System** | `ready` | Is the brain filled in and fresh? Prints READY or the exact list of what is missing. |
| | `init`, `index`, `structure [--draft]`, `inventory`, `cost`, `hooks`, `start`, `selftest`, `version` | Set-up, index, keep STRUCTURE.md honest (`--draft` adds missing files), one-file inventory (`docs/ALL_FEATURES.md`), token cost of things, git hook, self-test. |

## What `init` creates
`brain/brain.json` (config, auto-detects npm/Python/Go/Cargo/make commands) · `AI_GUIDE.md` · `STRUCTURE.md` (drafted from every file's first comment) · `symbols.idx` · `docs/{AI_START_HERE,PLAN_TEMPLATE,LESSONS}.md` · `.githooks/pre-commit` (fresh index, secret scan, STRUCTURE check, audit warnings) · and tiny pointer files that tell each tool to run `brief` first and to answer tersely:

| `--tool` | File(s) written (an existing file is appended to inside a marked block, never overwritten) |
|---|---|
| `claude` | `CLAUDE.md` (+ the skill in `.claude/skills/codebase-brain/` unless `--no-skill`) |
| `agents` | `AGENTS.md` (Codex, Jules, Amp, Zed, Warp, Factory and others) |
| `cursor` | `.cursor/rules/brain.mdc` (alwaysApply) + `.cursorrules` |
| `copilot` | `.github/copilot-instructions.md` |
| `windsurf` | `.windsurf/rules/brain.md` + `.windsurfrules` |
| `gemini` | `GEMINI.md` |
| `cline` / `aider` | `.clinerules` / `CONVENTIONS.md` |
Default is `claude,agents`. `--tool all` writes everything. Re-running is safe.

## The Claude skill
Per project it is installed automatically. For all your projects / claude.ai: upload `ai-brain-skill.zip` in Settings -> Capabilities -> Skills (Claude Code personal: copy the folder to `~/.claude/skills/`).

## Config (`brain/brain.json`)
`commands.build|syntax|tests[]` · `test_cmd` (template with `{test}`) · `ignore_dirs` · `ignore_globs` · `structure_ignore` · `index_ignore_globs` · `plans_glob` · `main_branch`. List settings are merged with the defaults, so upgrading never loses a built-in ignore.

## Spend tokens once (v2.4)
| Command | Use it when | What you get |
|---|---|---|
| `explain NAME` | Before reading or changing a symbol | Definition, body, callers + blast radius, tests (with run command), lessons: one call instead of `find` + `show` + `impact` + `tests-for`. |
| `show NAME --since` | After you edited it | Only the lines that changed since you last looked (this session), else vs git HEAD. |
| (automatic) `show` / `outline` / `explain` repeat | The same read is asked again | One line: `unchanged since shown N min ago (~T tokens not re-sent)`; `--again` reprints. Changed code is never served from the cache; `brief`/`start` reset it; TTL `seen_ttl_min` (45). |
| `when` | Unsure which command fits | A decision table. |
| `prefix` | You build the system prompt | The stable part of `brief`, byte-identical between sessions (prompt-cache friendly). `brief` = prefix + a marker line + session state. |
`retro` reports how many tokens the unchanged-stubs saved. Config: `seen_cache`, `seen_ttl_min`.

## Self-improvement (gets sharper and cheaper with use)
| Command | What it does |
|---|---|
| `retro` | Reads the local usage log: mistakes you fixed but did not record, commands repeated 3x, `find` misses, token-heavy commands. Prints the exact next command for each. |
| `learn "broke -> fix" --ref F --test T` | One-line lesson with the test file that proves it; `audit` flags it when F or T disappears. |
| `recipe add NAME "cmd" --note why --test T` / `do NAME` / `recipe list` | Turn a repeated command into one word (listed in `brief`). Secrets are refused. |
| `bench add "words" file` / `bench` | A small query -> file list (`docs/BENCH.tsv`); `bench` prints hit@1 / hit@5 for `ctx` and the Router row that fixes each miss. |
The log is `brain/.cache/usage.jsonl`: local, git-ignored, never sent anywhere (`"telemetry": false` in `brain.json` turns it off).

## The symbol index (`symbols.idx`, format v2)
`name<TAB>kind<TAB>file:start-end<TAB>(params)`. Kinds: `fn class const type id` plus, for JS/TS, `global` (`window.X = ...`, `var X = window.X = ...`), `obj` (namespace objects such as `const Env = {...}`), `panel` (ids passed to `register_calls` such as `registerLatePanel('id')`), and for CSS `class` and `token` (`--custom-property`, with `used xN` / `unused`). Short generic helper names nested inside functions (`html`, `build`, `toast`; camelCase names like `buildReport` stay visible), and function names defined in many files (`common_name_threshold`, default 4: `render`, `open`...), are stored as `local`: hidden from `find`, `outline` and `ctx` unless you pass `--all`. `map DIR` prints CSS families (`.panel-*`, `--accent-*`). Old v1 indexes (`file:line`) still load. Config keys: `register_calls`, `local_min_len`, `common_name_threshold`.

## Languages indexed
Python, JS/TS/JSX/TSX/Vue/Svelte, Go, Rust, Java/Kotlin/C#/Scala, Ruby, PHP, C/C++, Swift, Dart, shell, SQL, HTML ids, CSS classes. Line-pattern based: fast and forgiving, may miss exotic syntax. Add a language: a regex list in `LANG` and an extension in `EXT` in `brain.py`.

## The method it teaches (`AI_GUIDE.md` section 0a)
Plan in a file -> rebase on the latest base -> research with 2+ sources -> done = test + build + screenshot you looked at + STRUCTURE.md + changelog + `learn` -> wire the feature everywhere it must appear -> push after each finished step -> UI: show first, push after approval -> park owner decisions -> terse replies.

## Notes
- Token counts are estimates (chars / 3.8), within ~15% of real tokenizers.
- `ctx` is keyword retrieval (BM25-style, stemming, camelCase/snake_case splitting), not embeddings: it works offline and instantly; it is only as good as your STRUCTURE.md purposes and symbol names, which is why filling them in matters.
- `impact` is text-based (word-boundary search), not a type-aware call graph: it can over-report same-named symbols and miss dynamic dispatch. It is a fast first look, not a proof.
- `run`'s compression is heuristic; if something looks too clean, grep the saved log.
- No secrets, tokens or personal data belong in any brain file.
- Tested: `python3 brain/brain.py selftest` (29 checks, throw-away project) and on a real 588-file project.
