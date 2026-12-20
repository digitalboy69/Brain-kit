# Making the brain a stronger system (v2.1 reasoning + what is next)

## What v2.1 changed, and why
The index is the map every other command trusts. A wrong map costs more tokens than no map: the AI greps, over-reads or guesses line counts. The review of a real `symbols.idx` (2,832 symbols) found four ways the map misled:

| Blind spot | Fix in v2.1 | Principle |
|---|---|---|
| Public objects (`window.KP = {...}`, `var GK = window.GK = {}`, `Object.freeze(...)`) absent | New kinds `global` / `obj`; 2-letter constants allowed | Index the **public surface** first: that is what other code calls. |
| 34x `html`, 29x `text`, `$`, `h`, `X` | Nested short generic names (`html`, `build`) and names defined in 4+ files become `local` (hidden unless `--all`); camelCase names stay visible; names under 2 chars dropped | **Noise is a cost.** Hide by default, never delete: `--all` keeps it recoverable. |
| `file:line` only | `file:start-end` + parameter list; `show` reads the exact range | A pointer without a size makes the reader guess. |
| Late panels, CSS tokens invisible | `register_calls` config -> `panel` kind; CSS `token` kind with `used xN`/`unused`; `map DIR` prints `.panel-*` families | Each project has its own registration vocabulary; make it configuration, not code. |

Design rules kept: pure standard library, line-based (fast: 8,200 symbols in 0.4 s), old `file:line` indexes still load, every new behaviour has a selftest case.

## Validated on a real project (208 files, 4,638 symbols, 0.15 s)
Running the new indexer on an uploaded real repo found three bugs the synthetic tests missed, all fixed and covered by selftest: lines over 400 characters were skipped (and corrupted brace counting), dense code with several `function x(){}` on one line indexed only the first, and arrow functions with one bare parameter got the wrong parameter list. It also showed that hiding every nested helper is too aggressive (`buildFullReportText`, `closeModal` are distinctive), so only short generic words are hidden. CSS families (`.le-*`, `.aw-*`...) and `--line used x276` come out as intended.

## Known limits (be honest about them)
- Brace counting ignores regex literals and some multi-line strings; a drift resyncs at the next column-0 declaration but can mislabel a few symbols as `local`.
- The common-name rule can hide a legitimately repeated name (`init`); `find` always prints how many were hidden.
- `impact` is still text-based.

## Done since (v2.2 / v2.3)
- Freshness guard (index refreshes itself), `ready`, install-by-link.
- Self-improvement loop: usage log -> `retro`; `learn --test`; `recipe`/`do`; `bench` (hit@1/hit@5 + the Router row that fixes a miss).

## Done in v2.4
- `explain`, unchanged-output cache for `show`/`outline`/`explain`, `show --since`, cache-stable `prefix` + `brief` split, `when`; the AI_GUIDE auto block no longer carries a date.

## Next, in order of payoff
1. **Auto-propose Router rows** from bench misses and `find` misses (today it prints the row; a human/AI pastes it).
2. **Lesson regression runner:** `recheck` runs every lesson's `--test` and reports which mistakes have come back.
3. **Real call graph where cheap.** Python `ast` (stdlib) for `impact`: exact callers/importers. JS: resolve `import`/`require` paths. Keep the text fallback.
4. **UI vocabulary command.** `ui` -> panels, token families, unused tokens, classes with no CSS: purpose-built for design overhauls.
5. **Measured savings.** Log tokens in/out per command to `.cache/usage.jsonl`; `cost --report` shows real savings, not one project's estimate.
6. **Safety.** Wider secret patterns (Vercel/npm/DB URLs/.env), entropy check, quote `{test}` in `test_cmd`, Windows hook + `python` fallback.
7. **CI.** GitHub Actions: selftest on Python 3.8-3.13 x Linux/macOS/Windows.
8. **Handoff as data.** Write `HANDOFF.json` next to the markdown so tools can resume without parsing prose.
9. **Fixtures from real projects** in `Test/` (sources, not only the index) so regressions in the indexer are caught on real code.
