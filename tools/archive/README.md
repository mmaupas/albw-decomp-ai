# tools/archive/ — dead one-shot tools, kept in git, excluded from CI

These tools are **not live**. They are kept in git for reference and history
(`git log`/`git mv` preserve them), but they are **excluded from CI**: the
tool-registry checks (`tests/test_tool_registry.py`) scan only the top level
of `tools/`, never this directory, and no registry entry in
`shared/tools.json` may point here.

Do not run them from this location — they are inert reference copies (their
`ROOT` math and sibling imports assume the old `tools/` layout). To revive
one, restore it with `git mv tools/archive/<name>.py tools/` and add a
registry entry in the same commit.

## Archived 2026-11-24 (roadmap ST1)

One-shot ops-twin campaign generators (their batches are registered; the
go-forward mechanism is `dna.py` + `reharvest.py` + `worklist.py`):

- `gen_new_tail.py`, `gen_new_vt.py`, `gen_new_vt2.py`, `gen_vt_dtor.py` —
  per-target source generators for the new/ctor/vtable-store twin families
- `gen_fac_twin.py`, `fac_family.py` — 00602CA4 factory-mk family generator
  and batch registrar (fac_family imports gen_fac_twin)
- `reg_with_aliases.py` — register-with-`shared/aliases.json` wrapper used
  by those campaigns

Superseded one-shot scanners/harvesters (replaced by `dna.py query`,
`worklist.py`'s own ops-twin map, and `reharvest.py` chains):

- `twins.py`, `deep_twins.py`, `ops_twins.py`, `clone_twin.py`
  (deep_twins imports clone_twin)

One-shot analysis/dump passes (outputs already committed under `shared/` or
`logs/`; nothing in the live workflow re-runs them):

- `symscan.py` — exidx/vtable/armlib cross-check that produced
  `shared/symbols.jsonl`
- `ghidra_dump.py` — Ghidra headless postScript (Jython, not a repo CLI);
  its dump lives in the gitignored `logs/pseudocode/`

Retired-but-kept tools are NOT here: `sdkmap.py` and `proposals_repair.py`
stay in `tools/` with explicit `retired` status lines in `shared/tools.json`
(roadmap ST1), because live code still imports/ invokes them
(`refine.py` imports `proposals_repair`).
