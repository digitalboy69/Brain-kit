# Brain-kit: full documentation (v2.4.0)

Raw reference for everything in this repository, written from the source code. Where the code and an older README disagree, this file follows the code. Section 21 lists known limits and bugs honestly.

Contents
1. What it is
2. Repository layout
3. Installing
4. `install.py` in detail
5. What lands in a project
6. Core concepts
7. Configuration: `brain/brain.json`
8. The symbol index (`symbols.idx`)
9. Command reference
10. How `ctx` ranks files
11. Output compression (`run`)
12. The pre-commit hook
13. Multi-tool pointer files
14. Templates
15. The skill
16. The self-improvement system
17. Data formats
18. Selftest
19. Security and privacy
20. Performance
21. Known limits and bugs
22. Version and git history
23. Troubleshooting and FAQ
24. Extending the kit

---

## 1. What it is

Brain-kit gives an AI coding assistant a cheap, accurate map of a codebase so it does not have to read files to find its way around. It is one Python file (`brain/brain.py`, 1,931 lines, standard library only, Python 3.8+) plus markdown templates and a Claude skill.

The problem: an assistant starting a session either reads many files (expensive) or greps blindly (slow, misses things). The kit replaces that with:

| Piece | File in the project | Purpose |
|---|---|---|
| Rules + router + changelog | `AI_GUIDE.md` | The few rules and "if the request is about X, go to Y" rows an AI needs. Never read whole. |
| File map | `STRUCTURE.md` | One line per file saying what it does. Read per folder with `map DIR`. |
| Symbol index | `symbols.idx` | Every function/class/global/CSS token with `file:start-end` and parameters. Queried with `find`/`outline`/`show`. |
| Memory | `docs/LESSONS.md`, `docs/HANDOFF.md`, `docs/*PLAN*.md` | Mistakes already paid for, where the last session stopped, plans with checklists. |
| Commands | `python3 brain/brain.py <cmd>` | Retrieval, impact analysis, compressed test output, audits, secrets scan, self-improvement. |
| Skill | `.claude/skills/codebase-brain/` | Tells Claude (and by pointer files other tools) to use all of the above. |

Design rules visible in the code: standard library only, line-based parsing (fast, imperfect), no database, everything is a text file you can read, generated files are marked, every behaviour has a selftest case.

Honest scope: it does not execute your source code. It does run shell commands you configure (`commands.build/syntax/tests`, `test_cmd`, recipes, anything passed to `run`), and `start`/`brief`/`handoff` run `git fetch origin` (a network call made by git).

---

## 2. Repository layout

Branches: `main` and `Root` are identical (both at the same commit). The earlier `upgrade-v2.1` branch was merged and deleted. History was rewritten once to remove two test folders (see section 22).

| Path | Lines | What it is |
|---|---:|---|
| `README.md` | 105 | Human intro. Its first lines are a pointer telling AI agents to read only `INSTALL_FOR_AI.md`. |
| `INSTALL_FOR_AI.md` | 62 | The instruction file an AI follows when a user pastes the repo URL and says "install this skill". |
| `AGENTS.md`, `CLAUDE.md` | 2 each | Two-line pointers (for agents that auto-read these) to `INSTALL_FOR_AI.md`. They belong to the kit repo only and are never copied to a project. |
| `install.py` | 105 | The installer (section 4). |
| `install.sh` | 3 | `exec python3 install.py "$@"` wrapper. |
| `make_zip.py` | 17 | Builds `dist/ai-brain-kit.zip` and `dist/ai-brain-skill.zip`. |
| `ROADMAP.md` | 39 | Reasoning behind v2.1+ changes, what is done, what is next. |
| `.gitignore` | 6 | `__pycache__/ *.pyc brain/.cache/ brain/brain.json dist/ .DS_Store` |
| `brain/brain.py` | 1931 | The whole tool. |
| `brain/selftest.py` | 175 | End-to-end tests (section 18). Run via `python3 brain/brain.py selftest`. |
| `brain/templates/AI_GUIDE.md` | 81 | Template for the project's `AI_GUIDE.md`. |
| `brain/templates/AI_START_HERE.md` | 29 | Template for `docs/AI_START_HERE.md` (the source of the pointer files' content). |
| `brain/templates/LESSONS.md` | 4 | Template for `docs/LESSONS.md`. |
| `brain/templates/PLAN_TEMPLATE.md` | 30 | Template for `docs/PLAN_TEMPLATE.md`. |
| `skill/codebase-brain/SKILL.md` | 47 | The Claude skill (section 15). |
| `skill/codebase-brain/references/prompts.md` | 22 | Prompts to paste. |
| `skill/codebase-brain/references/working-method.md` | 31 | The working method and token rules. |
| `DOCUMENTATION.md` | this file | Full reference. |

`brain/brain.json` is git-ignored inside the kit (it is per-project config written by `init`).

---

## 3. Installing

### 3.1 By link (the intended way)
Paste the repo URL to an AI and say "Install this skill into my project." The AI reads only `INSTALL_FOR_AI.md` and:
1. clones the kit to a temp folder (`git clone --depth 1 <url> "${TMPDIR:-/tmp}/brain-kit"`),
2. runs `python3 <clone>/install.py <PROJECT> --tool auto --cleanup`,
3. runs `python3 brain/brain.py ready` and does what it lists until it prints `READY` (fills `AI_GUIDE.md`, `STRUCTURE.md`, `brain.json` commands),
4. verifies (`ready`, `audit`, `brief`), deletes the clone, and reports in at most six lines.

It does not commit or push, does not change source code, and does not write secrets anywhere.

### 3.2 By hand
```
git clone --depth 1 https://github.com/digitalboy69/Brain-kit /tmp/brain-kit
python3 /tmp/brain-kit/install.py /path/to/project --tool auto --cleanup
cd /path/to/project && python3 brain/brain.py ready
```

### 3.3 Skill only, into the AI's own environment
`python3 install.py --global` copies the skill to `~/.claude/skills/codebase-brain/` and bundles the brain inside it (`assets/brain/`) plus a copy of the installer (`scripts/install.py`). Later, from any repo: `python3 ~/.claude/skills/codebase-brain/scripts/install.py <repo> --tool auto`. If the home folder is not writable (hosted chat), build `python3 make_zip.py` and upload `dist/ai-brain-skill.zip` in Settings -> Capabilities -> Skills.

---

## 4. `install.py` in detail

Usage:
```
python3 install.py [PROJECT] [--tool auto|all|claude,cursor,copilot,windsurf,gemini,agents,cline,aider]
                   [--cleanup] [--no-hooks] [--no-skill] [--no-init] [--no-verify]
python3 install.py --global
```
`PROJECT` defaults to the current folder. The last output line starts with `INSTALL OK` or `INSTALL FAILED`; failure exits with status 1.

### 4.1 Locating the kit (`locate()`)
Two layouts are supported:
- **repo layout:** `install.py` next to `brain/` and `skill/codebase-brain/`.
- **skill layout:** `install.py` in `<skill>/scripts/` with the brain in `<skill>/assets/brain/`. This is how an installed skill can set up other repos without the kit.
If neither exists: `INSTALL FAILED: kit files (brain/, skill/) not found next to install.py`.

### 4.2 Project install steps
1. Refuse if the target is not a folder, if Python is older than 3.8, or if the target is the kit folder itself (repo layout).
2. Copy `brain/` to `<project>/brain/`, excluding `__pycache__`, `.cache`, `brain.json`. If the project already has `brain/brain.json`, it is read first and written back so a re-run never loses config.
3. Unless `--no-skill`: copy the skill to `<project>/.claude/skills/codebase-brain/` (excluding `assets`, `scripts`, `__pycache__`; no bundle for project installs).
4. Tool list: `--tool X` if given and not `auto`, otherwise `detect_tools()`.
5. Unless `--no-init`: run `brain/brain.py init --tool <tools>` (plus `--no-hooks` if given), then `brain/brain.py index`; fail if `symbols.idx` does not exist.
6. Unless `--no-verify`: run `brain/brain.py selftest`; fail on a non-zero result.
7. `--cleanup`: if the kit folder is inside the project and contains both `install.py` and `INSTALL_FOR_AI.md`, `chdir` to the project and `rmtree` the kit (read-only files handled).
8. Print `INSTALL OK project=... tools=... <index summary>` and a `NEXT (AI)` line pointing at `ready`.

Re-running is safe: `init` never overwrites existing `AI_GUIDE.md`, `STRUCTURE.md`, `docs/*`, pointer-file content outside the marker block, or `brain.json`; `brain.py` and templates are refreshed by the copy.

### 4.3 Tool auto-detection (`detect_tools`)
Always `claude,agents`, plus when these exist in the project: `cursor` (`.cursor`, `.cursorrules`), `copilot` (`.github/copilot-instructions.md`), `windsurf` (`.windsurf`, `.windsurfrules`), `gemini` (`GEMINI.md`, `.gemini`), `cline` (`.clinerules`), `aider` (`CONVENTIONS.md`, `.aider.conf.yml`).

### 4.4 Global install
Copies the skill (excluding `assets`, `scripts`) then the bundle: `assets/brain/` (excluding `__pycache__`, `.cache`, `brain.json`) and `scripts/install.py`. On `OSError` it fails with the zip-fallback advice.

### 4.5 `make_zip.py`
Writes `dist/ai-brain-kit.zip` (whole repo under `ai-brain-kit/`, skipping `.git dist __pycache__ .cache Test`, `*.pyc`, `*.zip`) and `dist/ai-brain-skill.zip` (`skill/codebase-brain` under `codebase-brain/`). Note: the skill zip does not bundle the brain; use `--global` for a self-contained skill.

---

## 5. What lands in a project

| Path | Created by | Tracked in git? | Notes |
|---|---|---|---|
| `brain/brain.py`, `brain/selftest.py`, `brain/templates/*` | installer | yes | The tool. |
| `brain/brain.json` | `init` | yes | Config (section 7). Written once with detected commands. |
| `brain/recipes.json` | `recipe add` | yes | Named commands (section 16). |
| `brain/.cache/` | runtime | no (`.gitignore`) | `last_run.log`, `usage.jsonl`. |
| `AI_GUIDE.md` | `init` from template | yes | Rules/router/changelog. The `AUTO:START..AUTO:END` block is rewritten by every `index`. |
| `STRUCTURE.md` | `init` + `structure --draft` | yes | One line per file. |
| `symbols.idx` | `index` | yes (the hook stages it) | Generated. |
| `docs/AI_START_HERE.md`, `docs/LESSONS.md`, `docs/PLAN_TEMPLATE.md` | `init` | yes | Memory and templates. |
| `docs/HANDOFF.md` | `handoff` | yes | Resume note. |
| `docs/BENCH.tsv` | `bench add` | yes | Retrieval test pairs. |
| `.claude/skills/codebase-brain/` | installer | yes | The skill. |
| `CLAUDE.md`, `AGENTS.md`, and per `--tool`: `.cursor/rules/brain.mdc`, `.cursorrules`, `.github/copilot-instructions.md`, `.windsurf/rules/brain.md`, `.windsurfrules`, `GEMINI.md`, `.clinerules`, `CONVENTIONS.md` | `init` | yes | Pointer files (section 13). |
| `.githooks/pre-commit` | `hooks` | yes | Plus `git config core.hooksPath .githooks` (local, not tracked). |
| `.gitignore` | `init` | yes | Appended: `brain/.cache/` and `__pycache__/`. |

The kit's own files (`README.md`, `INSTALL_FOR_AI.md`, `install.py`, `make_zip.py`, `ROADMAP.md`, `DOCUMENTATION.md`, `AGENTS.md`/`CLAUDE.md` of the kit) never enter a project.

---

## 6. Core concepts

**Project root.** `brain/` must sit at the project root: `ROOT = dirname(dirname(brain.py))`.

**`project_files()`** returns every relative path in the project: `git ls-files -co --exclude-standard` (tracked + untracked-not-ignored); if git yields nothing, a directory walk skipping `ignore_dirs`. Then it drops paths whose folders are in `ignore_dirs` and filenames matching `ignore_globs`, and keeps only real files. The result is cached per process.

**Token estimate.** `est(s) = len(s) / 3.8` (rough; real tokenizers differ by about plus or minus 15%).

**Binary detection.** `is_binary(path)` is used before reading; files larger than `max_index_file_kb` are not indexed.

**Test detection (`is_test`).** A path is a test if a folder is named `test tests __tests__ spec specs e2e`, or the basename starts with `test_`, or matches `_test .test .spec _spec test` before the extension.

**Areas.** `area_of(rel)` groups files by top folder for the statistics block and `inventory`.

---

## 7. Configuration: `brain/brain.json`

`cfg()` starts from `DEFAULT_CFG` and overlays `brain.json`. For the list keys (`ignore_dirs`, `ignore_globs`, `structure_ignore`, `index_ignore_globs`, `register_calls`) the file's values are **unioned** with the defaults (you can add but not remove defaults). All other keys replace the default. Invalid JSON aborts with exit 2.

| Key | Default | Meaning |
|---|---|---|
| `project` | `""` | Name used in templates; `init` sets it to the folder name. |
| `ignore_dirs` | `.git node_modules dist build out target vendor __pycache__ .venv venv .next .nuxt .cache coverage .idea .vscode .gradle Pods bin obj .terraform .pytest_cache` | Folders never scanned. |
| `ignore_globs` | `*.pyc *.min.js *.min.css *.map *.lock package-lock.json yarn.lock pnpm-lock.yaml` images, fonts, `*.pdf *.zip *.mp3 *.mp4 *.mov *.sqlite *.db .DS_Store` | Files never scanned. |
| `structure_ignore` | `symbols.idx brain/* .claude/* .githooks/* .cursor/* .windsurf/* .github/copilot-instructions.md AI_GUIDE.md STRUCTURE.md CLAUDE.md AGENTS.md GEMINI.md CONVENTIONS.md .cursorrules .windsurfrules .clinerules docs/ALL_FEATURES.md docs/LESSONS.md docs/HANDOFF.md` | Files that need no line in `STRUCTURE.md`. |
| `index_ignore_globs` | `brain/* .claude/*` | Files not indexed for symbols. |
| `max_index_file_kb` | `1500` | Skip indexing larger files. |
| `register_calls` | `registerPanel registerLatePanel registerTab registerRoute` | `fn('id', ...)` calls whose id becomes a `panel` symbol. |
| `telemetry` | `true` | Local usage log feeding `retro`. |
| `seen_cache` | `true` | `show`/`outline`/`explain` answer an identical repeat with a one-line "unchanged" stub (section 16.7). |
| `seen_ttl_min` | `45` | Minutes after which the session memory (stubs and `--since` baselines) is forgotten. |
| `auto_refresh` | `true` | `find/ctx/brief` rebuild `symbols.idx` when stale. |
| `commands_checked` | `false` | Set true when build/syntax/tests are filled in or confirmed absent; `ready` requires it otherwise. |
| `common_name_threshold` | `4` | A function name defined in this many files is hidden (`local`). `0` turns the rule off. |
| `local_min_len` | `3` | Nested single-word helpers shorter than this are dropped. |
| `commands` | `{"build": "", "syntax": "", "tests": []}` | Used by `check`. `init` fills these from project files (section 9, `init`). |
| `test_cmd` | `""` | Template with `{test}` for running one test file (`tests-for`, `check --changed`). |
| `plans_glob` | `docs/*PLAN*.md` | Where plans live. |
| `main_branch` | `main` | Branch compared against for "behind origin" checks. |

---

## 8. The symbol index (`symbols.idx`)

### 8.1 File format (v2)
Two comment lines, then one line per symbol, sorted by lowercased name, then path, then line:
```
# AUTO-GENERATED by brain/brain.py ... Format v2: name<TAB>kind<TAB>file:start-end<TAB>(params | used xN)
# kinds: fn class const type id global obj panel token local(...)
buildFullReportText<TAB>fn<TAB>shared/export-addon.js:256-265<TAB>(chart, profile, sections)
--line<TAB>token<TAB>css/01-tokens.css:12<TAB>used x276
```
- The range is `start-end`; when end equals start it is written as `start` only.
- The fourth column is optional: a parameter list `(a, b)`, or `used xN` / `unused` for CSS tokens.
- The loader also reads **v1** (`name kind file:line`). A legacy fourth column (for example an app name) is ignored unless it starts with `(` or `used x` or equals `unused`.
- In memory each row is `Sym(name, kind, rel, line, end, sig)`.

### 8.2 Kinds
| Kind | Meaning | Rank in `find` |
|---|---|---:|
| `global` | `window.X = ...`, `var X = window.X = ...` | 0 |
| `obj` | Namespace object: `const Env = {` / `[` / `Object.` / `(function` / `new ` with a capitalised name of 2+ chars | 0 |
| `class` | Class (any language) or CSS class selector (+2 rank penalty for CSS) | 1 (3 for CSS) |
| `fn` | Function/method | 1 |
| `panel` | Id passed to a `register_calls` function | 1 |
| `type` | `interface type enum struct trait ...` | 2 |
| `const` | `ALL_CAPS` constant | 2 |
| `token` | CSS custom property `--name:` | 3 |
| `id` | HTML `id="..."` | 3 |
| `local` | Nested or common helper (stored, hidden by default) | 5 |

### 8.3 Languages and rules
File extension decides the language (`EXT`): py; js (`.js .jsx .mjs .cjs .ts .tsx .vue .svelte`); go; rs; jvm (`.java .kt .kts .cs .scala`); rb; php; c (`.c .h .cc .cpp .hpp`); swift; dart; sh (`.sh .bash`); sql; html (`.html .htm`); css (`.css .scss`).

- **Generic path** (`index_generic`, all languages except js and css): for each line (lines over 400 characters are skipped) the first matching pattern of that language wins. Duplicate `(name, kind)` for `class`/`fn` within one file is dropped. For `fn`/`class`/`type` in files of at most 4,000 lines (not html/css/sql) the end line comes from `body_range` (indentation for Python, brace matching otherwise, capped at 400 lines); `fn` also gets a parameter list.
  - Python: `class`, `def`/`async def` (indent up to 8, so methods are included), `ALL_CAPS` constants with 3+ chars at column 0.
  - Go: `func` (with or without receiver), `type X struct|interface`.
  - Rust: `fn` (with `pub`, `async`, `unsafe`), `struct enum trait union`.
  - JVM: class/interface/enum/object/record forms and method signatures.
  - Ruby: `class`/`module`, `def`. PHP: class/interface/trait, `function`. C/C++: struct/enum/union/class/namespace, function definitions, `#define ALL_CAPS`. Swift: class/struct/enum/protocol/extension/actor, `func`. Dart: class/mixin/enum/extension, functions. Shell: `name()` functions. SQL: `create table|view|function|procedure|index|trigger`. HTML: `id=`.
- **JS/TS** (`index_js`): described in 8.4.
- **CSS/SCSS** (`index_css`): every `--token:` on a line (regex `(?<![\w-])(--[A-Za-z][\w-]*)\s*:`) and a class selector at line start (`^\s*\.name\s*[{,:\s]`); deduped per file. `var(--token)` uses are counted project-wide across css/html/js files and written as `used xN` or `unused`.

### 8.4 The JS/TS algorithm
1. If the average line length exceeds 400 the file is treated as minified/bundled and skipped. Lines over 20,000 characters are skipped.
2. For each line: string literals are blanked, `/* */` and `//` comments and multi-line template literals are removed, then `{`/`}` are counted to keep a **depth**.
3. **Wrapper detection:** if one of the first 40 non-comment lines matches an IIFE opener (`(function () {`, `(() => {`, `;(async x => {` ...), `base = 1`, otherwise `0`. Direct children of a whole-file IIFE count as top level.
4. **Drift resync:** in non-wrapped files, a column-0 `function`/`class` seen at depth above 0 resets depth to 0 (a regex literal or odd string may have thrown the count off); open items get their end set to the previous line.
5. **Symbol patterns** (first match wins): `class`; `function name`; `const|let|var name = (...) =>` or `= x =>`; `const name = function`; `window|globalThis|self.name = function|arrow` (kind `fn`); `const X = window.X =` (`global`); `window.name =` anything else (`global`); `const Name = {|[|Object.|(function|(()=>|new` (`obj`); `const ALL_CAPS =` (`const`; 2+ chars); `interface|type|enum` (`type`).
6. **Depth rules:**
   - At depth above `base`: only `fn`/`class` are kept. A name that is *generic* (at most 7 chars, matching `[A-Za-z][a-z0-9]*`, so no camelCase, digits-only-after-first-letter, underscores or capitals inside) and at least `local_min_len` long becomes `local` (one per name per file). A *distinctive* name (camelCase, long, snake_case) stays a normal `fn`.
   - At top level: `fn`/`class` names shorter than 2 are dropped; duplicates of `(name, kind)` in the same file are dropped.
7. **Dense lines:** if a line is over 120 characters, additional `function name(` declarations on that line are indexed too (depth computed from the braces before each one).
8. **Registrations:** any `register_calls` function followed by a quoted id on any line (not a comment) yields a `panel` symbol.
9. **Ranges:** an item whose opening line has an unbalanced `{` stays open until depth returns to its starting depth; a balanced one-liner ends on its own line; an item with no brace and no trailing `;`/`,` waits at most three lines. Unclosed items keep end = start.
10. **Signature:** for `fn` kinds only, the parameter list directly after the name (`name(a, b)`, `= (a, b) =>`, `= function (a)`, `= x =>`).

### 8.5 After per-file indexing (`cmd_index`)
- **Common-name rule:** any `fn` name defined in at least `common_name_threshold` (default 4) distinct files, in any language, is turned into `local`.
- **Token usage:** each `token` gets `used xN` or `unused`.
- The index is written, then the **auto block** in `AI_GUIDE.md` between `<!-- AUTO:START ... -->` and `<!-- AUTO:END -->` is rewritten (file count, line count, symbol count and a table of the 14 biggest areas; since v2.4 it carries no date, so it only changes when the numbers change); it is created if missing.
- `index` is also called by `init`, `check`, the pre-commit hook, and automatically (section 8.6).

### 8.6 Freshness
`load_idx()` calls `idx_stale()` once per process when `auto_refresh` is true: the index is stale if a file of an indexable language has a modification time newer than `symbols.idx`, or an indexed path no longer exists in `project_files()`, or the index cannot be read. Stale or missing triggers `cmd_index(quiet=True)`. Cost: one `stat` per project file plus a pass over the index. Caveat: filesystems with coarse timestamps can mark a file edited in the same tick as not newer.

### 8.7 CSS families
`prefix_groups` groups CSS `class`/`token` names containing `-` by first segment: `.panel-*`, `--accent-*`. Groups of 3 or more, top 12, are printed by `map DIR` as `css families: ...`.

---

## 9. Command reference

Run everything as `python3 brain/brain.py <command> [args]`. Exit codes: 0 success, 1 problem found, 2 usage error. Unknown command or `help` prints the module docstring. Every command except `selftest`, `version`, `retro`, `help` is logged locally (section 16).

### 9.1 Start
| Command | Behaviour |
|---|---|
| `brief ["task words"]` | The one command to begin a session. Prints the **stable prefix** (byte-identical between sessions: terse output rules; `PROJECT:` (up to 900 characters of AI_GUIDE "Project in 10 lines", skipping empty/`FILL` lines); the `LOOP`, `TOOLS`, `WHEN`, `NEVER read ... whole` and `SELF-IMPROVE` lines; `RECIPES (do NAME): ...` if any), then the marker line `--- session state (changes every session ...) ---` and the `start` output; `RECENT CHANGES` (last 4 bullets of AI_GUIDE section 7); `LESSONS: N recorded`; `[brief ~N tokens]`. With task words it then prints `ctx` for them. |
| `start` | `git: <branch> @ <sha> | behind origin/<main_branch>: N | working tree: N changed files`; a `!! BEHIND` warning with the rebase command if behind; the next open step of each plan; the first 16 non-empty lines of `docs/HANDOFF.md` up to its `Branch:` line. Runs `git fetch -q origin` (25 s timeout). |
| `ready` | Prints file and symbol counts, then `READY` or `NOT READY (n)` with the list and exit 1. Checks: AI_GUIDE exists; no `FILL IN` / `FILL THIS IN` markers and "Project in 10 lines" bullets answered; Router has at least one non-example row; no `describe me` in STRUCTURE.md; `commands` has build/syntax/tests or `commands_checked` is true; `symbols.idx` exists. A missing git hook is a printed **note**, not a failure. |
| `prefix` | Prints only the stable prefix of `brief` (the token estimate goes to stderr). Byte-identical between sessions as long as `AI_GUIDE.md`'s project text and the recipe names do not change, so a framework that builds the system prompt can put it first and benefit from provider prompt caching, then add `brief` output for the session state. |
| `when` | Prints the decision table: which command to use when. |

### 9.2 Find
| Command | Behaviour |
|---|---|
| `ctx "task" [--max TOKENS]` | Task-aware retrieval (section 10). Default budget 1,500 tokens. |
| `find NAME [--all]` | Exact name (case-insensitive), then prefix, then substring (only for queries over 3 characters), each sorted by kind rank, path, line; at most 30 lines. Locals hidden unless `--all`; if hidden locals share the exact name it prints `(+N local helper(s) named "X" hidden; add --all ...)`. No hit prints a hint and records a miss for `retro`. Line format: `name<TAB>kind<TAB>file:start-end[<TAB>sig]`. |
| `explain NAME [--lines N]` | Everything needed before touching a symbol, in one call: header (`name kind file:start-end (params)`), the file's purpose from `STRUCTURE.md`, `--- BODY` (default 40 lines), `--- USED BY` (blast radius, call sites, the first 6 files with line numbers), `--- TESTS` (up to 3 with their run command), `--- LESSONS` (up to 3 whose refs or text name it). Replaces four calls: `find` + `show` + `impact` + `tests-for`. Unknown name: exit 1 with a hint. |
| `outline FILE [--all]` | `FILE` matches an exact path or a path suffix. Lists up to 200 symbols as `start-end kind name(sig)`; notes how many locals are hidden. |
| `show NAME [--lines N] [--file PATH] [--since]` | Prints the body of a symbol (default cap 80 lines). Exact name first, then case-insensitive; ordered by kind rank; the header names up to five other candidates. Uses the stored range when present, otherwise `body_range`. With `--since`: only what changed since this symbol was last shown or explained in this session (a unified diff, 2 context lines, 60 lines max; `unchanged since you last saw it` if nothing), else the hunks of `git diff -U2 HEAD` that overlap the symbol, else a note that there is no baseline. |
| `map [DIR]` | No argument: top folders with the number of `STRUCTURE.md` entries. With `DIR`: `STRUCTURE.md` lines whose path starts with `DIR/`, equals `DIR`, or whose filename contains `DIR` (150 max), then CSS families. Works even when `STRUCTURE.md` is empty (it says so). |
| `guide [SECTION]` | Without argument: every `## ` section of AI_GUIDE.md with its token cost. With a number or word: prints that section (matches on the start of the title, then anywhere in it). |

`show`, `outline` and `explain` are read-only and deterministic, so they go through the unchanged-output cache (section 16.7). Add `--again` to any of them to bypass it.

### 9.3 Impact
| Command | Behaviour |
|---|---|
| `impact NAME` | Scans every source-language file (not `brain/`, `.claude/`, `symbols.idx`; lines over 600 characters skipped) for the word. Each hit is a **call** (`name(`), an **import** line (matches `import/from..import/require(/#include/use/using/@import`) or a **ref**. Prints where it is defined; a blast radius: `HIGH` above 12 source files, `MEDIUM` above 3, else `LOW`; per file the line numbers (`12` call, `12i` import, `12r` mention, 8 per file, 30 files max); tests that mention it; files importing a module whose stem equals the name. Names under 4 characters carry a warning. |
| `tests-for FILE|NAME` | For a file: scores each test file: +3 if its name contains the file's stem (separators removed), +2 if the stem appears as a word in the test, +1 per symbol of the file (names over 5 chars, first 12) found in the test; needs 2+; best 6. For a word: test files mentioning it (8). Prints each test with the command to run it. |

`test_cmd_for` builds the run command: the `test_cmd` template with `{test}` replaced by the path (raw, not quoted); with no template, by extension: `.py` -> `python3 -m pytest -q {test}` if `pytest` appears in `requirements.txt`/`pyproject.toml` else `python3 {test}`; `.js/.mjs/.cjs` -> `node {test}`; `.go` -> `go test ./<dir>/...`; otherwise none.

### 9.4 Run and measure
| Command | Behaviour |
|---|---|
| `run "cmd" [--max N]` | Runs `cmd` in the shell at the project root (900 s timeout, exit 124 on timeout), saves the full output to `brain/.cache/last_run.log`, prints `exit=N  X lines -> Y shown` plus compressed output (section 11; default 30 lines) and returns the command's own exit code. Records the command and, on failure, the first error line for `retro`. |
| `diff [--hunks]` | `git diff --numstat HEAD` plus untracked files: per file `+added -deleted`, path and its STRUCTURE.md purpose; brain/generated files (matching `structure_ignore`) are counted but hidden; with `--hunks` the first 80 hunk headers; lists new files not yet in STRUCTURE.md. |
| `cost` | Token cost of reading AI_GUIDE.md and STRUCTURE.md whole vs the `brief` size (percentage saved), whole-project token total, and the eight most expensive files. |
| `inventory` | Writes `docs/ALL_FEATURES.md`: a one-file inventory (files, lines, size by area and by extension, then per folder a table of file / lines / size / purpose taken from `STRUCTURE.md`). The file is excluded from `STRUCTURE.md` checks by `structure_ignore`, and the file itself is left out of the count. |

### 9.5 Keep (memory and checks)
| Command | Behaviour |
|---|---|
| `learn "text" [--ref a,b] [--test path[::name]]` | Appends `- [YYYY-MM-DD] text — test: T — refs: a, b` to `docs/LESSONS.md` (created with a header if missing). Skips text already present (case-insensitive substring). |
| `audit [--quiet]` | Checks and reports `ERROR`/`WARN`/`INFO` (25 lines per level); exit 1 only if there are errors. Rules below. |
| `handoff ["note"]` | Rewrites `docs/HANDOFF.md`: timestamp, the last 6 notes plus the new one (`- [date time] note`), next plan steps, branch/sha/behind, last 5 commits, up to 20 uncommitted files. The next session reads it through `start`/`brief`. Runs `git fetch`. |
| `secrets [--staged|--all]` | Scans added lines of `git diff --cached` (default) or every project file except `brain/` (`--all`). Prints `SECRET? <kind> file:line <first6…last2>`; exit 1 on any hit. A line containing `brain:allow-secret` is skipped, as are lines over 2,000 characters. Patterns in section 19. |
| `structure [--draft]` | Compares `STRUCTURE.md` with the project (minus `structure_ignore`): lists `NOT IN STRUCTURE.md` and `IN STRUCTURE.md BUT MISSING ON DISK` (40 each); exit 1 if any. `--draft` appends missing files under `### Added <date>` using the file's first comment/docstring/title or `<name> (describe me)`. |
| `check [--changed]` | `index`, `structure`, `secrets --staged`, then `commands.build` and `commands.syntax` if set, then tests (all of `commands.tests`, or with `--changed` only tests relevant to changed files via `tests_for_file`/`test_cmd_for`), then `audit --quiet`. Prints `CHECK: ALL GOOD` or `PROBLEMS ABOVE`. |
| `hooks` | Writes `.githooks/pre-commit` (executable) and runs `git config core.hooksPath .githooks`. Section 12. |

**`audit` rules:**
- ERROR: a lesson ref that is a file path which no longer exists; a lesson ref that is a symbol no longer in the index; a lesson `test:` path that no longer exists; AI_GUIDE.md missing.
- WARN: a lesson older than the last git change of its ref file; two lessons that look contradictory (one negative, one positive, sharing 3+ words and a ref or 4+ words); duplicate lessons; AI_GUIDE.md mentions a path that does not exist; a Router row names an unknown symbol; AI_GUIDE.md still has unfilled sections; changelog (section 7) over 30 lines; a recipe's test file or script missing; a `docs/BENCH.tsv` path missing; a plan with open steps untouched for more than 45 days.
- INFO: lines still saying `describe me`; large non-test, non-generated files over 15,000 tokens (top 3).

### 9.6 Self-improvement
See section 16 for `retro`, `recipe`, `do`, `bench`, and `learn --test`.

### 9.7 System
| Command | Behaviour |
|---|---|
| `init [--tool all|a,b] [--no-hooks]` | Writes `brain/brain.json` once (project name, detected commands); `AI_GUIDE.md`, `docs/PLAN_TEMPLATE.md`, `docs/AI_START_HERE.md`, `docs/LESSONS.md` from templates when absent (placeholders `{{PROJECT}}`, `{{TOP_TYPES}}`); pointer files for the chosen tools (default `claude,agents`); `.gitignore` entries; a minimal `STRUCTURE.md`; then `structure --draft`, `index` and (unless `--no-hooks`) `hooks`. Idempotent. |
| `index` | Rebuilds `symbols.idx` and the AI_GUIDE auto block. |
| `selftest` | Runs `brain/selftest.py` in a temporary project. |
| `version` | Prints `ai-brain 2.3.0`. |

**Command detection in `init` (`detect`):** `package.json` -> `npm run build` / `npm run lint` / `npm test` only if those scripts exist; else Python markers (`pyproject.toml setup.py requirements.txt`) -> syntax `python3 -m compileall -q .` and pytest if tests exist (`test_cmd` = `python3 -m pytest -q {test}`); `go.mod` -> `go build ./...` + `go test ./...`; `Cargo.toml` -> `cargo build` + `cargo test`; `Makefile` -> `make`.

---

## 10. How `ctx` ranks files

1. **Tokenise** the task: split on camelCase, digits, `_`/`-`; lower-case; drop stop words (`add make fix change update create use get set new old all any need want please code file files function` plus common English words) and apply a light stemmer (`ing ed es s ly` when 3+ letters remain). If no file matches at all, it retries with the stop words kept and scores a file by the sum of the idf of the terms it contains divided by the number of query terms.
2. **Document model** (`build_docs`): each project file (not `symbols.idx`, `brain/`, `.claude/`) is a bag of weighted terms: folder names x1.0, filename x3.0, its `STRUCTURE.md` purpose x2.0, each non-local symbol name x1.5 (first 300), and each Router row that links to the file adds its words x2.0.
3. **Score:** for every matching query term `idf * tf/(tf+1.5)` where `idf = ln(1 + N/(1 + df))`; multiplied by `0.55 + 0.45 * matched_terms/query_terms`. Tests are x0.8; files whose STRUCTURE.md line says "generated / do not edit / never hand-edit", `*.bundle.html`, `*.min.js` are x0.1.
4. **Output** (trimmed to `--max` tokens, default 1,500): top 8 `FILES` with purpose and up to 4 matching symbols with line numbers; `TESTS likely relevant` (from the top 4 non-test files); up to 4 `LESSONS` scoring 2+; up to 2 `ROUTER` rows scoring 2+; `NEXT:` hints. The full ranking is kept in memory for `bench`.

---

## 11. Output compression (`run`)

`compress(text, rc, maxn)`: strips ANSI codes and carriage-return progress; drops blank lines; keeps Python tracebacks through the final `*Error`/`Exception` line; keeps any line matching the failure vocabulary (fail/error/exception/traceback/panic/fatal/assert/denied/cannot/not found/undefined/timeout/segfault/abort and a few symbols) with one line before and two after, unless it looks like a pass line; always keeps summary lines (`N passed`, `Ran N`, `test result`, `build succeeded` ...) and the last 3 lines; when exit is 0 and nothing looks bad it keeps only summaries and the last 3; folds consecutive duplicates as `(xN)`; truncates lines to 220 characters; if still over `maxn` it keeps the head, a `... (N more kept lines hidden)` marker and the last 6.

---

## 12. The pre-commit hook

`.githooks/pre-commit` (POSIX `sh`), run on every commit:
1. `cd` to the repo top level.
2. `python3 brain/brain.py index` then `git add symbols.idx AI_GUIDE.md` (so the index in the commit is fresh).
3. `secrets --staged`: blocks the commit if anything looks like a secret.
4. `structure`: blocks the commit if a file is missing from `STRUCTURE.md` or a listed file is gone.
5. `audit --quiet`: shown, never blocks.
It requires `python3` on `PATH` and `git config core.hooksPath .githooks` (local setting; each clone must run `hooks` once). Selftest skips its hook-blocks-a-secret check when the environment ignores hooks.

---

## 13. Multi-tool pointer files

`init --tool` writes the same short instruction text (from `pointer_text`) into each tool's file, inside a managed block:
```
<!-- BRAIN:START -->
...text...
<!-- BRAIN:END -->
```
An existing file is updated in place between the markers, or the block is appended; the rest of the file is untouched. `.cursor/rules/brain.mdc` gets front matter (`alwaysApply: true`).

| Tool | Files written |
|---|---|
| `claude` | `CLAUDE.md` |
| `agents` | `AGENTS.md` (Codex, Jules, Amp, Zed, Warp, Factory and others read it) |
| `cursor` | `.cursor/rules/brain.mdc`, `.cursorrules` |
| `copilot` | `.github/copilot-instructions.md` |
| `windsurf` | `.windsurf/rules/brain.md`, `.windsurfrules` |
| `gemini` | `GEMINI.md` |
| `cline` | `.clinerules` |
| `aider` | `CONVENTIONS.md` |
`all` writes every row. Unknown names print a warning.

The text says, in order: (1) run `brief "<task>"` first every session; (2) never read AI_GUIDE.md, STRUCTURE.md or symbols.idx whole, navigate with the commands (the text names `explain`, `show --since`, `when`, and says that an "unchanged since shown" reply means the text is already in the conversation); (3) run tests through `run`; (4) terse output rules; (5) finish with `check --changed`, STRUCTURE.md and changelog updates, then `retro` (with `learn`/`recipe add`/`bench add` follow-ups) and `handoff` if unfinished; (6) `secrets --staged` before commits, rebase before pushing, screenshots first for UI changes; (7) if you build the system prompt, put `prefix` first.

---

## 14. Templates (`brain/templates/`)

- **`AI_GUIDE.md`** sections: `Project in 10 lines` (five bullets to answer), `0a WORKING METHOD`, `0 Token-saver rules`, `1 Architecture in 10 lines (FILL IN)`, `2 Router (FILL IN)` (a table: request / start in files / symbols), `3 Commands`, `4 Rules and gotchas`, `5 Deliver`, `6 Keeping this file alive`, `7 State and changelog`, `8 Auto-generated map` (the rewritten block).
- **`AI_START_HERE.md`** (becomes `docs/AI_START_HERE.md`): the working loop, the self-improvement loop and a lessons list.
- **`LESSONS.md`**: header and line format.
- **`PLAN_TEMPLATE.md`**: plan skeleton (rules, checklist, step details, pending owner decisions, notes, log). Plans matching `plans_glob` feed `start`/`brief` ("next open step") and `audit` (stale plans).

---

## 15. The skill (`skill/codebase-brain/`)

`SKILL.md` has YAML front matter (`name: codebase-brain`, a one-paragraph `description` that tells Claude when to use it: any multi-file work, onboarding, mapping a repo, setting the brain up; skip for a trivial one-file edit) and these sections:

| Section | Content |
|---|---|
| intro | What the brain is: AI_GUIDE.md + STRUCTURE.md + symbols.idx + `brain.py`. |
| 0. Output rules | Terse replies by default; the user's own instructions win. |
| 1. Detect | `brain/brain.py` exists -> use mode; missing -> set-up mode; no `python3` -> try `python`, else say so and fall back to normal search/read. |
| 2. Use mode | Start with `brief "<task>"`, navigate with `ctx/find/outline/map/guide`, use `explain NAME` before touching a symbol and `show NAME --since` after editing it (`impact`/`tests-for` for the full lists), run through `run`, finish with `check --changed`, STRUCTURE.md, changelog, `handoff`. Not found? `find NAME --all`. |
| 3. Set-up mode | Install with the bundled `scripts/install.py` (or follow `INSTALL_FOR_AI.md` of the repo), run `ready` until READY, run `audit`, do not change source, commit only if asked. |
| 4. Self-improvement loop | `learn --test`, `recipe add`, `bench add`, `retro`. |
| 5. Quality bar | Standards for finishing work. |

`references/prompts.md` holds prompts to paste; `references/working-method.md` holds the working method, the token rules and the savings table. The Claude Code location is `.claude/skills/codebase-brain/`; the global one is `~/.claude/skills/codebase-brain/`.

---

## 16. The self-improvement system

Goal: the brain should need fewer tokens and make fewer repeated mistakes the more it is used. Four mechanisms feed each other.

### 16.1 Usage log
Every command (except `selftest`, `version`, `retro`, `help`) appends one JSON line to `brain/.cache/usage.jsonl` when `telemetry` is true:
```
{"t": 1766160000, "cmd": "run", "a": "python3 chk.py", "out": 412, "rc": 1, "ms": 85,
 "run": "python3 chk.py", "err": "Error: flag missing"}      # run/err only for run and do
{"t": ..., "cmd": "find", "a": "zzznope", "out": 90, "rc": 0, "ms": 12, "miss": "zzznope"}   # miss only for finds with no hit
```
`t` seconds since epoch, `a` the arguments (first 100 chars), `out` characters printed, `rc` exit code, `ms` duration. The file is local, git-ignored, never transmitted; above 400,000 bytes it is cut to the last 1,500 lines. `first_error()` picks the error text: the last Python exception line (`...Error`/`...Exception`/`...Warning`), else the first line containing an error word (not `Traceback`), else the last non-empty line, cut to 160 characters.

### 16.2 `retro`
Prints (at most about 30 lines) from the log:
- `retro: N commands, ~T tokens of brain output`
- **MISTAKE (failed, then passed):** a `run`/`do` command that failed at least once and whose last run succeeded, unless the first 40 characters of its error (lower-case) already appear in a lesson. Suggests `learn "<what broke> -> <the fix>" --ref <file> [--test <test file>]`.
- **STILL FAILING:** the last run of that command still failed.
- **REPEATED Nx:** the same command run 3 or more times and not already a recipe. Suggests `recipe add <name> "<cmd>" --note "<why>" [--test <file>]`.
- **find "X" found nothing Nx:** a miss twice or more. Suggests a Router row, a STRUCTURE.md line, or `bench add`.
- **TOKENS by command:** the three commands with the most output tokens (`chars / 4`).
- **HEAVY:** a command seen at least twice averaging over 1,200 tokens, with advice: `ctx` -> `--max 600`; `show` -> `--lines N`; `outline` -> use `find`; `map` -> a sub-folder; `run` -> lower `--max`, then grep `brain/.cache/last_run.log`.
- `nothing to improve right now` when nothing is flagged. `retro --clear` deletes the log to start a fresh window.

### 16.3 Lessons with a test (`learn --test`)
Line format in `docs/LESSONS.md`:
```
- [2026-12-19] Error: flag missing -> create flag.txt first — test: tests/test_flags.py::test_flag — refs: chk.py, create_flag
```
`ctx` shows relevant lessons; `audit` reports the lesson as an ERROR if the `test:` file (the part before `::`) no longer exists, if a ref file is gone, or if a ref symbol is gone; as a WARN if the ref file changed after the lesson's date.

### 16.4 Recipes (`recipe`, `do`)
`brain/recipes.json` (tracked): 
```
{"chk": {"cmd": "python3 chk.py", "note": "flag check", "test": "src/kp.js", "added": "2026-12-19", "uses": 3}}
```
- `recipe add NAME "cmd" [--note why] [--test path]`: name must match `[a-z][a-z0-9-]{1,30}`; a command containing anything that matches a secret pattern is refused; a `--test` path that does not exist is refused.
- `recipe list` (name, command, note, test, uses), `recipe rm NAME`.
- `do NAME [args]`: replaces `{args}` in the command with the extra arguments (or appends them), prints `do NAME: <command>`, increments `uses`, and runs it through `run` (so output is compressed and failures are logged).
- Recipe names are listed by `brief` so the AI calls a name instead of retyping a long command.
- `audit` warns when a recipe's test file or script (`python3|node|bash|sh X.py|js|sh`) no longer exists.

### 16.5 Benchmark (`bench`)
`docs/BENCH.tsv` (tracked), one pair per line, `#` for comments:
```
<words a user would say><TAB><path of the file ctx must rank in its top 5>
```
- `bench add "words" path`: path must be a project file; duplicates ignored.
- `bench`: runs `ctx` for every pair (output suppressed), finds the rank of the expected file, prints `bench: N queries   hit@1 X%   hit@5 Y%`, and for each miss `MISS "<words>": wanted <path> (rank <n|none>), got <top file>` with the Router row that would fix it: `| <words> | \`<path>\` | <2-4 symbols> |`. Exit 1 if any miss. `audit` warns when a path vanished.

### 16.6 The loop
mistake -> `learn --test`; same command 3x -> `recipe`; wrong `ctx` hit -> `bench add` + Router row; end of task -> `retro`; then `audit`. The pointer files, `AI_GUIDE.md`, `docs/AI_START_HERE.md`, the skill and the `brief` output all state this loop.

### 16.7 Unchanged-output cache (v2.4)
Purpose: an AI often re-reads the same thing. If the output is byte-identical to what this session already received, resending it costs tokens and adds nothing.
- Applies to `show`, `outline`, `explain` (`SEEN_CMDS`) when `seen_cache` is true.
- The command runs normally into a buffer. The key is `command + arguments`; the value is the md5 of the output plus the time it was first printed, kept in `brain/.cache/seen.json` (git-ignored, at most 200 entries).
- If the key exists, the hash is identical, the exit code is 0, the output is at least 160 characters and `--again` was not given, the buffer is replaced by one line: `[show X: unchanged since shown N min ago (L lines, ~T tokens not re-sent). It is earlier in this conversation; add --again to print it anyway.]` and `T` is logged as `saved` for `retro`. A stub does not refresh the timestamp.
- **Safety:** the key is the output hash, so any change to the code changes the output and prints in full. Nothing is ever served stale. The remaining risk is the opposite one: the model's context was cleared or compacted and it is told "unchanged" for text it no longer has. Mitigations: entries expire after `seen_ttl_min` (45) minutes; `brief` and `start` wipe the cache (a new session); `--again` always reprints; the stub text says what to do.
- `seen.json` also keeps the last shown body of up to 60 symbols (30,000 characters each, same TTL) as the baseline for `show NAME --since`. This stores snippets of your source code in a local, git-ignored file.

### 16.8 Stable prefix for prompt caching (v2.4)
Provider prompt caching only helps when the start of the prompt is byte-identical between calls. `stable_prefix()` builds exactly that text: output rules, project summary, loop, tools, the `WHEN` line, the never-read rule, the self-improvement line and the recipe names. `brief` is `stable_prefix()` + a marker line + the volatile part (git state, behind-origin warning, plan step, handoff, recent changes, lesson count, optional `ctx`). `prefix` prints only the stable part. The `AI_GUIDE.md` auto block no longer contains a date for the same reason (it also stopped producing a daily diff). The `when` command and the pointer files tell the AI which command fits which moment.

---

## 17. Data formats (summary)

| File | Format |
|---|---|
| `symbols.idx` | Section 8.1. |
| `STRUCTURE.md` | One entry per file: ``- `path` — what it does`` (backticks and an em dash U+2014; the parser regex is ``^- `([^`]+)` — (.*)$``; a plain hyphen is not recognised). Folder entries end with `/`. |
| `docs/LESSONS.md` | `- [YYYY-MM-DD] text — test: T — refs: a, b` (test and refs optional). |
| `docs/HANDOFF.md` | Written by `handoff`; notes are `- [date time] text`, followed by plan steps, `Branch:`, `Last commits`, `Uncommitted`. |
| `docs/BENCH.tsv` | Section 16.5. |
| `brain/recipes.json` | Section 16.4. |
| `brain/.cache/usage.jsonl` | Section 16.1. |
| `brain/.cache/seen.json` | `{"items": {"show X": {"h": md5, "t": epoch}}, "bodies": {"path::name": {"t": epoch, "text": "..."}}}`; section 16.7. |
| `brain/.cache/last_run.log` | `$ <cmd>`, `exit=<n>`, then the full output of the last `run`. |
| `AI_GUIDE.md` auto block | Between `<!-- AUTO:START (...) -->` and `<!-- AUTO:END -->`: a date line and an area table. |
| Plans (`docs/*PLAN*.md`) | Checklist lines `- [ ]`, `- [~]`, `- [x]`; the first `[ ]` or `[~]` is the "next step". |
| Pointer files | Section 13. |

---

## 18. Selftest

`python3 brain/brain.py selftest` (or `python3 brain/selftest.py`) builds a temporary git project with Python, JS, CSS and HTML files, runs the real commands against it and prints `ok  <name>` per check, then `selftest: ALL PASSED` (exit 0) or the failures. Current count: 101 checks. Coverage by area:

- **init:** pointer files, idempotence.
- **index:** globals (`KP FM XS GK`), end lines, parameter lists, registered panels, common helper names hidden and recoverable with `--all`, 1-character names dropped, dense lines, generic nested names hidden, arrow-parameter signature, CSS tokens with usage counts, CSS families in `map`, v1 format still loads, auto-refresh on change and on deletion.
- **retrieval and navigation:** `find outline show ctx impact tests-for map guide`.
- **run and measure:** `run` compression, failing command exit code, `cost`, `inventory`.
- **memory:** `learn`, `learn --test`, `audit` (broken ref, vanished test), `handoff`, `brief`.
- **safety:** `secrets` detects a token; the pre-commit hook blocks a secret (skipped with a message when the environment ignores hooks); `structure` notices a new file and `--draft` fixes it; recipes refuse secrets and missing test paths.
- **self-improvement:** `retro` (mistake, repeat, miss, tokens, real exception, silencing by recipe and by lesson), `recipe`, `do`, `bench` (hit and miss), usage log local and git-ignored.
- **v2.4:** `explain` (all five parts; unknown name), the unchanged stub for an identical repeat, `--again`, `brief` starting a new session, changed code never served from the cache, `show --since` (diff, then unchanged), `when`, a byte-identical `prefix` across an index refresh, `brief` = prefix + marker, no date in the auto block, `retro` reporting saved tokens.
- **install (only when run from the kit repo):** installing with the kit cloned inside a project, `--cleanup` removes it, expected files present and kit files absent, the index works, `ready` asks for docs then reaches READY once filled, `--global` installs skill + bundle + installer, and the skill alone can set up another repo.

Limits of the suite: POSIX shell syntax (`HOME=... cmd`); the hook-blocking test cannot run where git ignores hooks; no Windows run.

---

## 19. Security and privacy

**What runs.** `sh()` runs commands with `shell=True` at the project root. It is used for git commands and for configured commands: `commands.build`, `commands.syntax`, `commands.tests`, the `test_cmd` template, recipes, and whatever is passed to `run`. The kit never imports or executes your project's source code itself.

**Network.** The kit makes no requests itself. `start`, `brief` and `handoff` run `git fetch -q origin` (25 s timeout), which contacts your git remote. `install.py` and the install instructions use `git clone` of the kit.

**Telemetry.** A local file only (section 16.1); `"telemetry": false` disables it.

**Recipes are executable.** `brain/recipes.json` is tracked, so anyone who can commit to the repo can add a command that `do` will run. Review recipes in untrusted repos before using `do`.

**Secret scanner patterns** (`SECRET_PATTERNS`): GitHub token (`gh[pousr]_` + 30 chars), GitHub fine-grained token (`github_pat_` + 40 chars), AWS access key (`AKIA` + 16), private key block (`-----BEGIN ... PRIVATE KEY-----`), API key `sk-` + 20, Slack token (`xox[baprs]-`), Google API key (`AIza` + 35), Stripe live key (`sk_live_`/`rk_live_`), Razorpay live key (`rzp_live_`), JWT (three base64url parts starting `eyJ`), and a hard-coded assignment (`secret|passwd|password|api_key|access_token|auth_token` = a quoted 16+ char value). Not covered: Vercel/npm/Twilio/SendGrid tokens, database URLs with passwords, `.env` files as such, entropy checks. Whitelist a line with `brain:allow-secret`. Reports show only the first 6 and last 2 characters.

**Installer safety.** `--cleanup` deletes the kit folder only if it is inside the project and contains both `install.py` and `INSTALL_FOR_AI.md`. The instruction file forbids writing tokens into files and committing without being asked.

---

## 20. Performance

Measured in this repository's development:
- 200 synthetic JS files, 8,200 symbols: index in about 0.36 s (second run 0.26 s).
- A real project of 208 files (159 CSS, 32 JS): 4,638 symbols in 0.15 s.
- The kit itself (15 files): about 0.06 s.
Auto-refresh adds one `stat` per file per process.

Token claims in `references/working-method.md` (cold start about 45,900 tokens vs `brief` about 830; `ctx` 300-1,500; `show` 100-600; `run` about 60 vs 3,000) are the original author's measurements on one 588-file, 2.1M-token project. They have not been reproduced here. `cost` computes the equivalent figures for your own project, and `retro` reports real output tokens per command.

---

## 21. Known limits and bugs

Found while reading the code for this document. None is hidden by the tests.

1. **`{test}` is substituted unquoted** (`test_cmd_for`): a test path with spaces or shell metacharacters breaks the command or could inject into it.
2. **Everything is shell-executed** (`shell=True`); recipes and `test_cmd` are trusted input.
3. **Hook on machines without `python3`:** the hook's `secrets` and `structure` lines treat "command not found" as a failure and block the commit with a misleading message. Windows needs `sh` (Git for Windows provides it) and a `python3` on `PATH`.
4. **Dead code:** `LANG['js']` and `LANG['css']` are no longer used (`index_js`/`index_css` replaced them); only `LANG['html']` and the other languages are used by the generic path.
5. **The unchanged-output cache trusts that the stub's text is still in the model's context** (section 16.7). TTL, session reset on `brief`/`start` and `--again` reduce but cannot remove that risk. `AI_GUIDE.md` is still rewritten on every `index`, but since v2.4 only when the numbers in its auto block change.
6. **`secrets --all` skips `brain/`**; the staged scan reads added lines only.
7. **JS indexing is line-based:** regex literals and unusual strings can desynchronise brace depth (resync happens at the next column-0 declaration in non-wrapped files; wrapped files can mislabel a few symbols `local`). Object-literal and class methods are not indexed as symbols; multi-line parameter lists are not captured; very long lines are cut off at 20,000 characters.
8. **The common-name rule can hide legitimate names** (any `fn` name in 4+ files, in every language: `init`, `run`, `__init__`...). `find` reports how many were hidden; `--all` lists them; `"common_name_threshold": 0` disables it.
9. **`impact` is textual:** same-named symbols in different modules are merged; lines over 600 characters and non-source languages are skipped.
10. **Staleness uses file modification times;** coarse timestamps can miss an edit made in the same tick as indexing.
11. **`STRUCTURE.md` needs the em dash** in each entry; a plain hyphen is silently ignored and the file then looks "missing" to `structure`.
12. **Token counts are estimates** (`chars/3.8`; the usage log uses `chars/4`).
13. **The skill zip does not bundle the brain** (`make_zip.py`); use `install.py --global` for a self-contained skill.
14. **Concurrency:** the usage log and `recipes.json` are written without locking.
15. **Savings figures** quoted in the skill reference are single-project measurements (section 20).
16. **Selftest** is POSIX-shell based and has not been run on Windows.

Fixed in v2.4: the auto block's date (daily diff churn). Fixed during the documentation pass: the module docstring and README claimed "No network" and "Never runs your code"; they now state the `git fetch` and the configured-command behaviour.

---

## 22. Version and git history

| Version | What changed |
|---|---|
| 2.0 | Original kit: `brain.py`, templates, skill, `install.py`/`install.sh` (the "Add files via GitPilot" commit). |
| 2.1 | Indexer rewrite for JS/TS (depth tracking, globals, namespace objects, registered panels, nested/common helper hiding, exact ranges and parameter lists), CSS tokens with usage counts and families, v2 index format, plus wording and hygiene fixes (start-here contradiction, README claim, `make_zip.py`, `.gitignore`, selftest hook skip, skill description). Real-repo fixes: long and dense lines, arrow parameters, camelCase nested names kept. |
| 2.2 | Install by link (`INSTALL_FOR_AI.md`, root pointers), `install.py` rewrite (`--tool auto`, `--cleanup`, `--global`, bundled skill), `ready`, self-refreshing `symbols.idx`. |
| 2.3 | Self-improvement loop: usage log, `retro`, `learn --test`, `recipe`/`do`, `bench`; real-exception capture. |
| 2.4 | Spend tokens once: `explain`, unchanged-output cache for `show`/`outline`/`explain`, `show --since`, cache-stable `prefix` (`brief` = prefix + session state), `when`; usage guidance added to pointer files, templates, skill and README. |

Commits on `main` (equal to `Root`), oldest first: `1dd9a90` Initial commit; `43a05f1` Add files via GitPilot; `90358ea` v2.1; `b1931e2` real-repo fixes; `c7557e9` v2.2; `1dba1c6` ready; `84f91b2` v2.3; `2c5b927` retro exception fix. (Hashes are the rewritten ones.)

History rewrite: two folders used for testing (`Test/` with an example `symbols.idx`, and `test_files/` with a whole sample repository) were removed from every commit with `git filter-repo`, and `main`/`Root` were force-pushed. Old commit hashes no longer exist on the branches; GitHub may still resolve them by direct hash for a while, and old clones must be re-cloned.

---

## 23. Troubleshooting and FAQ

| Symptom | Cause and fix |
|---|---|
| `ready` says NOT READY | Do each listed item: fill "Project in 10 lines", the Router, replace `describe me`, set `commands`. |
| `find` finds nothing for a name you know exists | It may be a hidden `local`: `find NAME --all`. Otherwise `ctx "words"`. Check the file is not in `ignore_dirs`/`index_ignore_globs`, is not over `max_index_file_kb`, and is not minified (average line over 400 chars). |
| Index looks stale | It refreshes itself; force with `python3 brain/brain.py index`. |
| `structure` fails / commit blocked | `python3 brain/brain.py structure --draft`, then edit the `describe me` lines; delete lines for removed files. |
| Commit blocked as a possible secret | Remove the secret; or add `brain:allow-secret` on that line if it is a false positive. |
| Hook does nothing | `python3 brain/brain.py hooks`, and check `git config core.hooksPath` prints `.githooks`. |
| `INSTALL FAILED: not a folder` / `kit files not found` | Wrong path, or `install.py` was copied away from `brain/` and `skill/`. |
| `INSTALL OK` but selftest line missing | You passed `--no-verify`. |
| `brain.json is not valid JSON` | Fix the file; exit code 2. |
| Output too long | `ctx --max 600`, `show --lines 30`, `run --max 15`. |
| Want no usage log | `"telemetry": false` in `brain.json`; delete `brain/.cache/usage.jsonl`. |
| The tool replies "unchanged since shown ..." but you no longer have that text (context was cleared) | Add `--again`, or run `brief` to start a new session. |
| Update the kit in a project | Re-run `install.py` (safe): refreshes `brain.py` and templates, keeps your docs and config. |

---

## 24. Extending the kit

- **Add a language:** add an entry to `LANG` (list of `(kind, regex)` with the name in group 1) and map its extensions in `EXT`; the generic indexer handles ranges and signatures. Add a selftest case.
- **Add a tool pointer:** add `'name': [(path, kind)]` to `TOOLS` (kind `plain`, `mdc` or `claude`) and a marker rule in `detect_tools()` in `install.py`.
- **Add a secret pattern:** append `(label, regex)` to `SECRET_PATTERNS`.
- **Make a command cache-aware:** add its name to `SEEN_CMDS` (it must be read-only and deterministic for a given project state).
- **Add a command:** write `cmd_x(args)` returning an exit code, add `'x': lambda: cmd_x(r)` to the table in `main()`, document it in the module docstring and here, and add a selftest case. Logging is automatic.
- **Teach the indexer a project vocabulary:** add function names to `register_calls` in `brain.json`.
- **Change what counts as noise:** `common_name_threshold`, `local_min_len`, `index_ignore_globs`.
- **Run the suite:** `python3 brain/brain.py selftest` must print `ALL PASSED` before any change is pushed.
