# Contributing

Three doors. Pick the one that fits; each has its own guide.

| Door | You want to… | Guide |
|---|---|---|
| 1 | **Match a function** (byte-exact source for an unmatched address) | `docs/matching.md` |
| 2 | **Improve a tool** (fix, extend, or add one in `tools/`) | rules below + `shared/tools.json` |
| 3 | **Build from an export bundle** (the playable-app side) | "Export bundles" below |

Quick map of the repo: `docs/architecture.md` (which tool decides what).
Non-negotiable rules (honest matches only, no game binaries/compiler/SDK
material committed, lifted ≠ matched): `AGENTS.md`.

## Door 1 — Match a function

See `docs/matching.md` for the full loop. Short version: with `code.bin` +
armcc locally, `python tools/worklist.py next` → `refine.py` → `fn.py check`
→ `worklist.py register`. **Without armcc**: write the source, add the
`functions.json` entry, run `python tools/audit.py` (must be CLEAN), push a
PR — every PR gets the offline CI checks; the byte-exact image gate runs
where the maintainer has provisioned `code.bin` + armcc (no CI secrets are
provisioned as of 2026-11-30 — an open ST5 legal decision — so today that
means the maintainer's PC box, not GitHub CI; see "Gate status" in
`docs/matching.md`). `RESULT: MATCH` (per function) / `RESULT: EXACT MATCH`
(image gate) is the only acceptance; never claim an unverified match.

## Door 2 — Improve a tool

- **New-tool rule: no registry entry, no merge.** Every live tool in
  `tools/` needs an entry in `shared/tools.json` (name, one-line purpose,
  owner category `ledger`/`research`/`export`, status, test file), and CI
  fails in both directions: a live `tools/*.py` without an entry, or an
  entry without a tool (`tests/test_tool_registry.py`, wired as two named
  steps in `.github/workflows/offline.yml`). Retired-but-kept tools carry
  `status: "retired"` plus an explicit `status_note`.
- Every entry's `test` must be an existing file under `tests/`; run
  `python -m unittest discover -s tests -v` before pushing. Then
  `python tools/audit.py` and `python tools/audit.py readme` (the latter
  refreshes the generated README blocks with `--write`).
- Dead one-shot tools go to `tools/archive/` (kept in git, excluded from CI)
  — do not delete them; see `tools/archive/README.md`.
- **New-directory rule: no README, no merge.** Any new directory needs a
  README explaining what lives there (`docs/history/`, `tools/archive/`,
  `logs/` are examples).
- Tool state goes under `logs/` (gitignored, regenerable — see
  `logs/README.md`); facts get exported to `shared/` and committed.
- Match the existing style: each tool's docstring is its documentation, and
  every tool prints a `NEXT:` line with the exact next command.

## Door 3 — Build from an export bundle

This repo (decomp) and the app repo (playable port) are separate; the
contract is one-way: **the app builds exclusively from export bundles
emitted by this repo, stamped with the decomp commit hash — bug reports
cite the bundle hash.** A bundle contains the matched sources + lifted
scaffolds + slot status map + dispatch manifest, and nothing else: no game
assets, no original bytes, no armcc (the app extracts assets from the user's
own dump; see the two-repo contract in the roadmap).

Emit a bundle from a clean checkout with one command:

```
python tools/export.py                 # writes build/bundle, prints BUNDLE <sha256> + COMMIT <hash>
python tools/export.py --verify build/bundle   # re-derive and diff (CI runs --repro-check on every push)
```

The bundle contains matched sources, lifted scaffolds, the slot status map,
the dispatch manifest, the project headers, and `manifest.json` stamped with
the decomp commit hash — nothing else (no game bytes, no compiler, no SDK).
Releases publish the bundle as an artifact; until then, build from a local
`build/bundle`. The near-equivalent testing artifact is `build/hybrid.bin`
from `tools/hybrid_build.py` (never a release artifact).

## Tests and CI locally

```
python -m unittest discover -s tests -v     # offline regression tests (stdlib only)
python tools/audit.py                        # ledger invariants — must be CLEAN
python tools/audit.py readme                 # generated README blocks current?
python tools/shape_verify.py lessons         # LESSONS.md shape block current?
```

CI (`offline.yml`) runs all of the above plus the two tool-registry checks on
every push/PR; `rebuild-gate.yml` runs the byte-exact image gate **only where
the secrets are provisioned** — none are as of 2026-11-30 (open ST5 decision,
see `docs/matching.md` "Gate status"), so in GitHub CI it currently skips
with a warning and exits 0; the full gate runs on the maintainer's PC box.
