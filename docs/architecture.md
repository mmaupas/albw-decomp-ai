# Architecture: one-page pipeline map

Which tool decides what, where the data lives, and what CI enforces.
The live tool inventory is **`shared/tools.json`** (one entry per tool:
purpose, owner category, status, test file — CI fails on any drift in either
direction, see `tests/test_tool_registry.py`).

## Data of record

| Artifact | Role |
|---|---|
| `functions.json` | The ledger: `address -> {path, cc, flags, status, hack_reasons}`. Canonical format: `json.dumps(..., indent=1, sort_keys=True)` with every line lstripped |
| `funcs.json` | Function table (`starts`/`bl`/`ptr`, integer addresses) |
| `src/` | Matched sources (honest/hack) under the ST4 module scheme: `src/game/<module>/`, `src/sead/`, `src/twins/`. `src_lifted/` = lifted scaffolds (mirrors the scheme), never registrable |
| `shared/` | Facts, committed: `symbols.jsonl`, `recipes.json`, `shape_verification.json`, `census.json`, `nnsdk_inventory.json`, `tools.json`, `include/` headers, start corrections |
| `logs/` | Regenerable/resumable state only — never committed (except `logs/README.md`); see its README for contents + prune commands |
| `tools/archive/` | Dead one-shot tools, kept in git, excluded from CI |

## Who decides what

| Question | Decider |
|---|---|
| Is one function byte-exact? | `tools/fn.py check` → `RESULT: MATCH`. The only per-function judge; tools propose, the oracle judges |
| Is the whole image byte-exact? | `tools/rebuild_check.py` → `RESULT: EXACT MATCH`, run by the `rebuild-gate` workflow only where `code.bin` + armcc are provisioned (no CI secrets as of 2026-11-30 — currently the maintainer's PC box; see `docs/matching.md` "Gate status") |
| May a source/registration be published? | `tools/worklist.py register` (refuses `src_lifted/`, enforces path/hack rules) + `tools/audit.py` (offline invariants, runs in CI on every push/PR) |
| Is a shape admissible to `shared/include/albw_shapes.h`? | `tools/shape_verify.py` — byte-exact at >= 3 distinct registered call sites, honest; verdicts in `shared/shape_verification.json`, LESSONS.md block CI-fresh |
| Does a function behave like the original? | `tools/behavioral_oracle.py` via `worklist.py verify` → `semantic_match` (never counts as honest bytes) |
| Is X a live tool? | `shared/tools.json` + CI registry checks. No entry, no merge |
| Relocation/symbol validity? | `tools/relocations.py` — fail-closed; unknown symbols never pass |

## Pipelines

```
Matching loop (per function):
  triage.py ──► worklist.py next ──► refine.py ──► fn.py check ──► worklist.py register ──► functions.json
                   │                  │  starts: dna.py query (twin) or synth.py skeleton
                   │                  │  waves: sweep.py / permuter.py (proposals_repair: RETIRED, falsified)
                   ▼                  ▼
             logs/triage/    logs/refine/<addr>/   then CI on push/PR: audit.py (+ readme freshness)
                                            and on master: rebuild-gate (rebuild_check.py, EXACT MATCH)

Shape loop (compounds the matching loop):
  shapemine.py ──► shape_verify.py (>=3 byte-exact sites) ──► shared/include/albw_shapes.h ──► reharvest.py next

Lifted/hybrid path (semantic, never byte-exact):
  lift.py ──► src_lifted/ (status "lifted") ──► hybrid_build.py (build/hybrid.bin, testing artifact only)
        └─► worklist.py verify + behavioral_oracle.py ──► semantic_match (wall_class required)

Coverage loop (backlog ranking + future app funnel):
  coverage_scenarios.py + coverage_run.py ──► logs/coverage/ ──► coverage_rank.py rank ──► worklist backlog order
```

## Tool categories (owner tracks in the registry)

- **ledger** — read/write the ledger of record and guard it: `fn`, `worklist`,
  `audit`, `rebuild_check`, `relocations`, `lift`, `dehack`, `common`
- **research** — matching physics, analysis, proposals: `dna`, `shapemine`,
  `shape_verify`, `recipes`, `synth`, `sweep`, `permuter`, `refine`,
  `reharvest`, `triage`, `objdiff`/`setup_objdiff`, `behavioral_oracle`,
  `coverage_*`, `synth_rom`; retired: `sdkmap`, `proposals_repair`
- **export** — artifacts for the app repo: `export` (the pinned bundle:
  `python tools/export.py` emits matched sources + lifted scaffolds + slot
  status map + dispatch manifest, stamped with the commit hash; CI checks
  reproducibility via `--repro-check`) and `hybrid_build` (testing artifact
  only, never a release)

## CI

- `offline.yml` (every push/PR): `python -m unittest discover -s tests`,
  the two tool-registry checks, `tools/audit.py`, `audit.py readme`
  (generated README blocks), `shape_verify.py lessons`
- `rebuild-gate.yml` (push to master + PRs touching `functions.json`, `src/**`,
  `tools/rebuild_check.py`, the workflow): provisions `code.bin` + armcc from
  secrets and runs `rebuild_check.py --list-mismatches`. **No secrets are
  provisioned as of 2026-11-30** (provisioning `code.bin`/armcc as CI secrets
  is an open ST5 legal-posture decision), so in GitHub CI this job always
  skips with a warning and exits 0 — the byte-exact gate currently runs only
  on the maintainer's PC box (`logs/rebuild/`). PRs are therefore judged in CI
  by `offline.yml` only, plus the maintainer's box gate around the merge.
