# logs/ — tool state: regenerable, resumable, never committed (except this README)

Rule (roadmap ST2): anything in `logs/` that is a **fact** (measured,
reusable data) gets exported to `shared/` and committed there — e.g.
`shared/symbols.jsonl`, `shared/recipes.json`, `shared/shape_verification.json`,
`shared/nnsdk_inventory.json`, `shared/tools.json`. Everything else in `logs/`
is **state**: scratch, caches, locks, progress logs. It is gitignored
(`.gitignore` has `logs/*` + `!logs/README.md`), safe to delete, and
rebuilt by the tool that owns it.

## State directories

| Directory | Owner tool | Contents | Rebuild / prune |
|---|---|---|---|
| `autodecomp/` | `worklist.py` | `state.json` — next/register/verify progress | prune: `rm -rf logs/autodecomp` (rebuilt on next `worklist.py` run) |
| `coverage/` | `coverage_run.py`, `coverage_rank.py`, `coverage_scenarios.py` | `executed.jsonl`, `corpus/`, `rank/`, `report.json`, `states/` — Zakuro execution coverage + replay corpus | prune: `rm -rf logs/coverage`; rebuild: `python tools/coverage_run.py [--rom …]` / `… scenario NAME` |
| `hybrid/` | `hybrid_build.py` | `plan.json`, `state.json`, `obj/` — hybrid image build cache | prune: `rm -rf logs/hybrid` |
| `lift/` | `lift.py` | `state.json`, `lift.lock` — lifter progress + lock | prune: `rm -rf logs/lift` |
| `pseudocode/` | `tools/archive/ghidra_dump.py` (Ghidra postScript) | `func_<ADDR>.c` pseudocode dumps (~9k files) | prune: `rm -rf logs/pseudocode`; rebuild via Ghidra headless with the archived postScript |
| `rebuild/` | `rebuild_check.py` | `obj/` object cache + mismatch reports | prune: `rm -rf logs/rebuild` (next gate run recompiles) |
| `refine/` | `refine.py` | one dir per address (checkpoints, tried variants) | prune: `rm -rf logs/refine/<ADDR>` per target or wholesale |
| `reharvest/` | `reharvest.py` | per-shape `*.jsonl` run records | prune: `rm -rf logs/reharvest` |
| `rom/` | `synth_rom.py` | the wrong-region **EU cart**, user-supplied — used to build the synthetic USA .3ds for Zakuro coverage; never the target (target = USA `code.bin`) | do not prune blindly; re-supply your own dump |
| `sdkmap/` | `sdkmap.py` (retired) | `attempts.jsonl`, `fingerprints.json`, `inventory_cache.json`, `build/` | prune: `rm -rf logs/sdkmap` |
| `shapemine/` | `shapemine.py` | `fn.jsonl`, `motifs.json`, `candidates/`, `reported.json` | prune: `rm -rf logs/shapemine`; rebuild: `python tools/shapemine.py index` |
| `synth/` | `synth.py` | per-address sweep specs | prune: `rm -rf logs/synth` |
| `tmp/` | various | ad-hoc scratch (`aliases_*.json`, test snippets) | prune: `rm -rf logs/tmp` |
| `triage/` | `triage.py` | `unindexed_*.txt` classification buckets | prune: `rm -rf logs/triage`; rebuild: `python tools/triage.py` |

## Loose files

- `dna.jsonl` — structural index; rebuild: `python tools/dna.py index` (~1 min, incremental/resumable)
- `check_log.jsonl` — append-only log of `fn.py check` runs
- `twins.json` — old `tools/archive/twins.py` scan output
- `compiler.lock`, `worklist.lock`, `recipes.lock`, `lift/lift.lock` — cross-process locks; safe to delete when no tool is running
- `dehack_*.cpp/.o`, `gen_*.py`, `sweep_*.py`, `t_pop*`, `tmptest_verify.c` — one-shot campaign scratch from archived tools; prune freely
- `decomp-tools-review.md` — the N64Recomp/ReXGlue/3dsrecomp research survey; its committed, curated derivative is `docs/history/RECOMP_IDEAS.md`
- `__pycache__/` — interpreter cache

## Prune everything at once

```
rm -rf logs/autodecomp logs/coverage logs/hybrid logs/lift logs/pseudocode \
       logs/rebuild logs/refine logs/reharvest logs/sdkmap logs/shapemine \
       logs/synth logs/tmp logs/triage logs/__pycache__ \
       logs/dna.jsonl logs/check_log.jsonl logs/twins.json logs/*.lock logs/dehack_* logs/gen_*.py logs/sweep_*.py logs/t_pop* logs/tmptest_verify.c
```

(keep `logs/rom/` if you use the coverage pipeline). Nothing above is a
fact: anything worth keeping belongs in `shared/`, committed.
