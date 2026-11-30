"""Tests for tools/export.py (roadmap ST3): the pinned export bundle.

Covers: bundle layout (manifest/slots/dispatch + shipped files), dispatch
precedence (source > lifted > hle_stub), determinism (same tree+commit -> same
bundle_sha256, no timestamps), verify/tamper detection, the fail-closed legal
guard, and reproducibility on the real repo tree (CI runs this on a clean
checkout, which is the ST3 done-when).
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import export  # noqa: E402

COMMIT = "deadbeef" * 8


def make_root(tmp):
    """A minimal synthetic repo: ledger, function table, one source, one lifted, one header."""
    root = Path(tmp) / "repo"
    (root / "src" / "game" / "x").mkdir(parents=True)
    (root / "src_lifted").mkdir(parents=True)
    (root / "shared" / "include").mkdir(parents=True)
    (root / "src" / "game" / "x" / "func_00100000.c").write_text("void f(void){}\n")
    (root / "src_lifted" / "func_00100100.c").write_text("// LIFTED\nvoid g(void){}\n")
    (root / "shared" / "include" / "albw_types.h").write_text("typedef unsigned int u32;\n")
    ledger = {
        "00100000": {"path": "src/game/x/func_00100000.c", "cc": "4.1/b1049",
                     "flags": "-O3", "status": "honest", "hack_reasons": []},
        "00100010": {"path": "src/game/x/func_00100000.c", "cc": "4.1/b1049",
                     "flags": "-O3", "status": "hack", "hack_reasons": ["weak"]},
        "00100100": {"path": "src_lifted/func_00100100.c", "cc": "4.1/b1049",
                     "status": "lifted"},
        "00100200": {"status": "no_source"},
        "00100300": {"status": "excluded_library"},
    }
    (root / "functions.json").write_text(json.dumps(ledger, indent=1, sort_keys=True))
    (root / "funcs.json").write_text(json.dumps({"starts": [0x100000, 0x100100, 0x100200, 0x100400],
                                                 "bl": [], "ptr": []}))
    return root


class BundleTests(unittest.TestCase):
    def test_bundle_layout_and_dispatch_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp)
            out = Path(tmp) / "bundle"
            m = export.write_bundle(str(root), str(out), commit=COMMIT)
            self.assertEqual(m["kind"], "albw-export-bundle")
            self.assertEqual(m["commit"], COMMIT)
            for name in ("manifest.json", "slots.json", "dispatch.json", "funcs.json",
                         "src/game/x/func_00100000.c", "src_lifted/func_00100100.c",
                         "shared/include/albw_types.h"):
                self.assertTrue((out / name).is_file(), name)
            slots = json.loads((out / "slots.json").read_text())["slots"]
            self.assertEqual(set(slots), {"00100000", "00100010", "00100100", "00100200", "00100300"})
            disp = json.loads((out / "dispatch.json").read_text())["slots"]
            self.assertEqual(disp["00100000"]["impl"], "source")
            self.assertEqual(disp["00100000"]["kind"], "honest")
            self.assertEqual(disp["00100010"]["impl"], "source")
            self.assertEqual(disp["00100010"]["kind"], "hack")
            self.assertEqual(disp["00100100"]["impl"], "lifted")
            self.assertEqual(disp["00100100"]["file"], "src_lifted/func_00100100.c")
            self.assertEqual(disp["00100200"]["impl"], "hle_stub")
            self.assertEqual(disp["00100300"]["kind"], "excluded_library")
            # funcs.json start with no ledger entry -> hle_stub/unindexed
            self.assertEqual(disp["00100400"]["impl"], "hle_stub")
            self.assertEqual(disp["00100400"]["kind"], "unindexed")
            self.assertEqual(m["counts"]["slots"], 6)
            self.assertEqual(m["counts"]["source"], 2)
            self.assertEqual(m["counts"]["lifted"], 1)
            self.assertEqual(m["counts"]["hle_stub"], 3)
            # legal posture: only whitelisted files ship
            shipped = {e["path"] for e in m["files"]}
            self.assertTrue(all(p.startswith(export.ALLOWED_PREFIXES) or p == "funcs.json"
                                for p in shipped))

    def test_deterministic_no_timestamps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp)
            m1 = export.write_bundle(str(root), str(Path(tmp) / "b1"), commit=COMMIT)
            m2 = export.write_bundle(str(root), str(Path(tmp) / "b2"), commit=COMMIT)
            self.assertEqual(m1, m2)
            self.assertEqual(m1["bundle_sha256"], m2["bundle_sha256"])
            text = (Path(tmp) / "b1" / "manifest.json").read_text()
            for key in ("time", "date", "generated_at", "timestamp"):
                self.assertNotIn(key, text)
            # different commit stamp -> different bundle hash (pinning works)
            m3 = export.write_bundle(str(root), str(Path(tmp) / "b3"), commit="0" * 40)
            self.assertNotEqual(m1["bundle_sha256"], m3["bundle_sha256"])

    def test_bundle_hash_pins_slots_and_dispatch(self):
        """A dirty-tree export with a --commit override must not collide with
        the clean bundle: bundle_sha256 also covers slots/dispatch (ledger),
        not just {commit, files}."""
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp)
            m1, _s, _d = export.build_manifest(str(root), COMMIT)
            # change only the ledger (shipped files untouched) -> files identical,
            # slots/dispatch differ -> hash must differ
            ledger = json.loads((root / "functions.json").read_text())
            ledger["00100200"]["status"] = "excluded"
            (root / "functions.json").write_text(json.dumps(ledger, indent=1, sort_keys=True))
            m2, _s2, _d2 = export.build_manifest(str(root), COMMIT)
            self.assertEqual(m1["files"], m2["files"])  # file part alone would collide
            self.assertNotEqual(m1["bundle_sha256"], m2["bundle_sha256"])

    def test_verify_ok_then_tamper_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp)
            out = str(Path(tmp) / "bundle")
            export.write_bundle(str(root), out, commit=COMMIT)
            self.assertEqual(export.verify_bundle(str(root), out, commit=COMMIT), [])
            # tamper with a shipped source
            p = Path(out) / "src/game/x/func_00100000.c"
            p.write_text("void f(void){ /* tampered */ }\n")
            problems = export.verify_bundle(str(root), out, commit=COMMIT)
            self.assertTrue(any("func_00100000.c" in p for p in problems), problems)
            # delete a shipped file
            p.unlink()
            problems = export.verify_bundle(str(root), out, commit=COMMIT)
            self.assertTrue(any("missing file" in p for p in problems), problems)
            # wrong commit stamp
            export.write_bundle(str(root), out, commit=COMMIT)
            problems = export.verify_bundle(str(root), out, commit="f" * 40)
            self.assertTrue(any("commit" in p for p in problems), problems)

    def test_forbidden_path_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp)
            ledger = json.loads((root / "functions.json").read_text())
            ledger["00100000"]["path"] = "code.bin"
            (root / "functions.json").write_text(json.dumps(ledger))
            (root / "code.bin").write_bytes(b"\0" * 16)
            with self.assertRaises(ValueError):
                export.write_bundle(str(root), str(Path(tmp) / "b"), commit=COMMIT)

    @unittest.skipUnless((ROOT / "functions.json").is_file(), "needs the real repo tree")
    def test_real_repo_reproducible_and_verifiable(self):
        """ST3 done-when: one command, reproducible from a (clean) checkout."""
        with tempfile.TemporaryDirectory() as tmp:
            b1, b2 = str(Path(tmp) / "b1"), str(Path(tmp) / "b2")
            m1 = export.write_bundle(str(ROOT), b1)
            m2 = export.write_bundle(str(ROOT), b2)
            self.assertEqual(m1["bundle_sha256"], m2["bundle_sha256"])
            self.assertEqual(m1["commit"], export.git_commit(str(ROOT)))
            self.assertEqual(export.verify_bundle(str(ROOT), b1), [])
            self.assertGreater(m1["counts"]["slots"], 17000)
            self.assertGreater(m1["counts"]["files"], 13000)


if __name__ == "__main__":
    unittest.main()
