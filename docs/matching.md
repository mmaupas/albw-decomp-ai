# Matching: the end-to-end contributor loop

Goal: turn one unmatched function into a byte-exact match. Two modes —
**with armcc locally** (you run the oracle yourself) or **without armcc**
(you push source + registration; the rebuild-gate workflow in CI compiles
with armcc from secrets and is the reviewer, byte-exactly). You do not need
armcc to contribute.

Rules that never bend (see `AGENTS.md`): never claim a match you did not
verify (`fn.py check` → `RESULT: MATCH` is the only registration); honest
matches only — no `__weak`-to-stop-a-tail-call, no `__schedule_barrier()`,
no inline asm, no dummy/volatile locals, no OOB dummy arrays, no `& 0xffffffff`
masks, no identical-arm if/else, no permuter-only `perm_t` types. If you
cannot match honestly, record a hack (with `hack_reasons`) or stop and move on.
`src_lifted/` scaffolds and `semantic_match` never count as honest bytes and
`worklist.py register` refuses them outright.

## Mode A — local oracle (needs `code.bin` + `tools/armcc/4.1/b1049` + Wine)

Prereqs: `code.bin` in the repo root (USA `.code`, 6,455,296 bytes, SHA-1
`e6ab7d66ee62e879248b0660aaf38d22202e604b`) and armcc at
`tools/armcc/4.1/b1049/bin/armcc.exe`; `uv sync` or `pip install capstone`.

```
python tools/worklist.py next --budget 60     # hands out one candidate + the ONE next command
python tools/refine.py 0xADDR --budget 60      # closed-loop refiner (twin or synth start)
# a check takes ~5-9 s; NEVER run compiler jobs in parallel (--jobs 1 everywhere)
python tools/fn.py check <file.cpp> 0xADDR     # the oracle: RESULT: MATCH is required
python tools/worklist.py register 0xADDR       # verify at final path + update functions.json
python tools/audit.py                          # must be CLEAN before committing index changes
```

The agent skills `.agents/skills/decomp-loop/SKILL.md` (normal task) and
`.agents/skills/decomp-manual/SKILL.md` (near-miss `worklist.py report`
entries, de-hack work) hold the same procedure step by step; every tool prints
a `NEXT:` line with the exact next command. Use the `cc`/`flags` recorded in
`functions.json` for each function — never assume the defaults.

Manual paths when the loop stalls: `dna.py query 0xADDR` (structural twins),
`recipes.py query "<shape>"` (positive/negative physics),
`sweep.py <addr> <spec.py>`, `permuter.py <addr> <spec.py>`,
`shapemine.py`/`shape_verify.py` for shape-level unlocks (a shape admitted to
`shared/include/albw_shapes.h` must be byte-exact at >= 3 distinct registered
call sites; then `reharvest.py next` re-harvests its families).

## Mode B — no armcc: CI is the reviewer

1. Write the source under the ST4 module scheme — `src/game/<module>/` (or `src/twins/` for auto batches, `src/sead/` for engine-named code; see `tools/migrate_src_paths.py --dry-run` for the mapping) — with local `#include`s relative to the file.
2. Add the `functions.json` entry for the address in the canonical format
   (`json.dumps(..., indent=1, sort_keys=True)`, every line lstripped), with
   the exact `cc`/`flags` you want — copy them from a similar entry.
3. Run `python tools/audit.py` locally; it must print `RESULT: CLEAN`.
4. Push a PR touching `functions.json` + `src/**`. The `rebuild-gate`
   workflow provisions `code.bin` + armcc from secrets, recompiles every
   honest source, places the bytes at the original addresses, and compares the
   whole image SHA-1 (`rebuild_check.py` → `RESULT: EXACT MATCH`). That gate
   is the reviewer: byte-exact, automatic, no trusted humans. Fork PRs without
   secrets skip with a warning — same-repo PRs run the full gate.

## What counts as what

| Status | Meaning | Counts toward honest bytes? |
|---|---|---|
| `honest` | byte-exact via `fn.py check`, no tricks | yes |
| `hack` | byte-exact only with a recorded forbidden trick (`hack_reasons`) | no (listed separately) |
| `lifted` | `src_lifted/` semantic scaffold from `lift.py` | no, ever; never registrable |
| `semantic_match` | behavioral-oracle verdict (`worklist.py verify`, needs a `wall_class`) | no, ever |
| `no_source` / `excluded*` / `interior_address` | unmatched / out of scope | no |

## Pointers

- Pipeline map + who decides what: `docs/architecture.md`
- The three contributor doors: `CONTRIBUTING.md`
- Live tool inventory: `shared/tools.json` · measured lessons: `docs/LESSONS.md`
- Non-negotiable rules: `AGENTS.md`
