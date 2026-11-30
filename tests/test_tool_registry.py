"""Tool registry checks (roadmap ST1): shared/tools.json vs the live tools/.

Two CI checks, enforced here and wired as named steps in
.github/workflows/offline.yml:
  1. test_live_tool_without_registry_entry_fails — every top-level
     tools/<name>.py must have a registry entry.
  2. test_registry_entry_without_tool_fails — every registry entry must have
     a live tools/<name>.py (entries pointing at tools/archive/ fail here).

Both also validate the registry schema (required fields, category/status
enums, retired entries carry an explicit status_note, test file exists,
archived tools are not registered). tools/archive/ is scanned only to
assert it stays out of the registry — archived tools are excluded from CI
by construction (the live-tool scan is top-level tools/*.py only).
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "tools"
ARCHIVE_DIR = TOOLS_DIR / "archive"
REGISTRY_PATH = ROOT / "shared" / "tools.json"
NAME_RE = re.compile(r"[a-z0-9_]+\Z")
ENTRY_FIELDS = {"name", "purpose", "category", "status", "test", "status_note"}
REQUIRED_FIELDS = {"name", "purpose", "category", "status", "test"}


def live_tool_names():
    """Top-level tools/*.py only — tools/archive/ is excluded from CI."""
    return sorted(p.stem for p in TOOLS_DIR.glob("*.py"))


def archived_tool_names():
    if not ARCHIVE_DIR.is_dir():
        return []
    return sorted(p.stem for p in ARCHIVE_DIR.glob("*.py"))


def registry_entries():
    """Load shared/tools.json and validate its schema; AssertionError on drift."""
    doc = json.loads(REGISTRY_PATH.read_text())
    assert isinstance(doc, dict), "registry root must be an object"
    tools = doc.get("tools")
    assert isinstance(tools, list), "registry 'tools' must be a list of entries"
    categories = doc.get("categories", ["ledger", "research", "export"])
    statuses = doc.get("statuses", ["active", "retired"])

    seen = set()
    for entry in tools:
        where = f"entry {entry.get('name')!r}"
        assert isinstance(entry, dict), f"{where}: not an object"
        unknown = set(entry) - ENTRY_FIELDS
        assert not unknown, f"{where}: unknown fields {sorted(unknown)}"
        missing = REQUIRED_FIELDS - set(entry)
        assert not missing, f"{where}: missing fields {sorted(missing)}"
        name = entry["name"]
        assert NAME_RE.match(name), f"{where}: bad name {name!r}"
        assert name not in seen, f"{where}: duplicate name"
        seen.add(name)
        assert entry["category"] in categories, f"{where}: category {entry['category']!r} not in {categories}"
        assert entry["status"] in statuses, f"{where}: status {entry['status']!r} not in {statuses}"
        assert "\n" not in entry["purpose"] and entry["purpose"].strip(), f"{where}: purpose must be one non-empty line"
        test = ROOT / entry["test"]
        assert entry["test"].startswith("tests/") and test.is_file(), f"{where}: test file {entry['test']!r} does not exist"
        if entry["status"] == "retired":
            note = entry.get("status_note", "")
            assert note.strip(), f"{where}: retired tools must carry an explicit status_note"
        else:
            assert "status_note" not in entry or entry["status_note"].strip(), f"{where}: empty status_note"
    archived = set(archived_tool_names())
    registered_archived = seen & archived
    assert not registered_archived, (
        f"archived tools must not be registered (excluded from CI): {sorted(registered_archived)}"
    )
    return doc, [e["name"] for e in tools]


class TestToolRegistry(unittest.TestCase):
    def test_live_tool_without_registry_entry_fails(self):
        """CI check 1: every live tools/<name>.py has a shared/tools.json entry."""
        _, names = registry_entries()
        unregistered = sorted(set(live_tool_names()) - set(names))
        self.assertEqual(
            unregistered, [],
            "live tools without a registry entry (add an entry to shared/tools.json "
            "or git mv the tool to tools/archive/ in the same commit): "
            + ", ".join(f"tools/{n}.py" for n in unregistered),
        )

    def test_registry_entry_without_tool_fails(self):
        """CI check 2: every registry entry has a live tools/<name>.py."""
        _, names = registry_entries()
        live = set(live_tool_names())
        missing = sorted(set(names) - live)
        self.assertEqual(
            missing, [],
            "registry entries without a live tool (remove the entry or restore the tool): "
            + ", ".join(f"{n} (expected tools/{n}.py)" for n in missing),
        )


if __name__ == "__main__":
    unittest.main()
