# docs/history/ — narrative records, moved here unchanged (roadmap ST2)

These documents are **historical narrative**: the phase-by-phase automation
plan and the research surveys that inspired parts of the tooling. They are
kept verbatim for context and provenance — do not edit them in place; new
facts belong in `docs/LESSONS.md`, `shared/` data files, or the tool
registry, not here.

- `AUTOMATION_PLAN.md` — the original phase plan (phases 1–10) behind the
  current `tools/`. Referenced by some older docstrings for phase numbers;
  the live pipeline map is `docs/architecture.md`.
- `RECOMP_IDEAS.md` — ideas imported from the N64Recomp/ReXGlue/3dsrecomp
  research report (`logs/decomp-tools-review.md`): binary-derived symbols,
  coverage-weighted ranking, scripted-gameplay coverage, behavioral oracle.
  The implemented pieces are live tools (`symscan` is archived,
  `coverage_*` are live); the research itself is history.

Current, maintained documentation lives one level up: `docs/architecture.md`
(pipeline map), `docs/matching.md` (contributor loop), `docs/LESSONS.md`
(measured lessons + the CI-checked shape-verification block).
