# Matching: the end-to-end contributor loop

Goal: turn one unmatched function into a byte-exact match. Two modes —
**with armcc locally** (you run the oracle yourself) or **without armcc**
(you push source + registration; CI runs the offline checks on every PR, and
the byte-exact image gate runs wherever the maintainer has provisioned
`code.bin` + armcc — see "Gate status" below). You do not need armcc to
contribute.

> **Gate status (2026-11-30):** the GitHub secrets `CODE_BIN_B64` /
> `ARMCC_ZIP_B64` are **not provisioned**, so the `rebuild-gate` CI job always
> takes its skip path (warning, exit 0) — the byte-exact gate has never run in
> GitHub CI. It currently runs only on the maintainer's PC box
> (`logs/rebuild/`). Putting `code.bin` (copyrighted game content) and armcc
> into CI secrets is a legal-posture question left open for ST5. Until then:
> every PR is judged by the **offline** checks only, and source PRs are
> byte-verified by the maintainer's box gate before/after merge — not
> automatically in CI.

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

## Mode B — no armcc: push source + registration, offline CI + maintainer gate judge

1. Write the source under the ST4 module scheme — `src/game/<module>/` (or `src/twins/` for auto batches, `src/sead/` for engine-named code; see `tools/migrate_src_paths.py --dry-run` for the mapping) — with local `#include`s relative to the file.
2. Add the `functions.json` entry for the address in the canonical format
   (`json.dumps(..., indent=1, sort_keys=True)`, every line lstripped), with
   the exact `cc`/`flags` you want — copy them from a similar entry.
3. Run `python tools/audit.py` locally; it must print `RESULT: CLEAN`.
4. Push a PR touching `functions.json` + `src/**`. Every PR gets the offline
   checks (`offline.yml`: tests, tool registry, `audit.py`, README/census/
   LESSONS freshness). The byte-exact image gate (`rebuild-gate.yml` →
   `rebuild_check.py` → `RESULT: EXACT MATCH`, whole-image SHA-1) runs **only
   where the maintainer has provisioned `code.bin` + armcc**; with no secrets
   set (the current state — see "Gate status" above) the CI job skips with a
   warning and exits 0, so the PR is **not** auto-judged byte-exactly. If you
   have `code.bin` + armcc yourself, run `python tools/fn.py check <src>
   0xADDR` and paste `RESULT: MATCH`; the maintainer runs the full image gate
   on the PC box around the merge. `RESULT: MATCH` / `RESULT: EXACT MATCH`
   remain the only acceptance — never claim an unverified match.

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
