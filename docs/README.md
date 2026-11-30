# docs/ — documentation index

| Document | Audience | What it answers |
|---|---|---|
| `architecture.md` | anyone | One-page pipeline map: which tool decides what, where the ledger lives, what CI enforces |
| `matching.md` | function matchers | The end-to-end loop, with and without armcc (CI gate as byte-exact reviewer) |
| `LESSONS.md` | everyone | What worked / didn't, measured; hosts the CI-fresh shape-verification block |
| `history/` | historians | Narrative phase records and research surveys, kept unchanged |
| `../CONTRIBUTING.md` | all contributors | The three doors: match a function / improve a tool / build from an export bundle |
| `../shared/tools.json` | tool users | The registry of live tools (purpose, owner category, status, test file) |

Root `README.md` has the project status and layout; `AGENTS.md` has the
non-negotiable rules. `logs/README.md` explains every state directory under
`logs/` and the prune commands.
