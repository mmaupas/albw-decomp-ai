#!/usr/bin/env python3
"""Export bundle emitter (roadmap ST3): the two-repo contract, machine-enforced.

  python tools/export.py [--out DIR] [--json]     emit the pinned bundle (default build/bundle)
  python tools/export.py --verify DIR [--json]    re-derive from the tree; fail on any drift
  python tools/export.py --repro-check [--json]   build twice in temp dirs; fail if bundle hashes differ

The bundle contains ONLY: matched sources (honest/hack/semantic_match entries),
lifted scaffolds (src_lifted/), the project headers (shared/include/), the
function table (funcs.json, addresses only), the slot status map (slots.json),
the dispatch manifest (dispatch.json), and manifest.json stamped with the
decomp commit hash. Never code.bin, never armcc, never SDK material, never logs/.

  bundle/
    manifest.json     kind, commit, counts, per-file sha256, bundle_sha256, contract
    slots.json        slot status map: every ledger entry, machine-readable
    dispatch.json     one implementation per slot (roadmap R1 precedence)
    funcs.json        function table (starts/bl/ptr, addresses only)
    shared/include/   project headers needed to compile the sources
    src/...           matched sources, at their repo-relative paths
    src_lifted/...    lifted scaffolds

The app repo builds EXCLUSIVELY from bundles; bug reports cite
manifest.bundle_sha256 + manifest.commit. Reproducible: the same commit tree
yields the same bundle_sha256 — no timestamps, no absolute paths, files sorted;
bundle_sha256 = sha256 over the canonical JSON of {commit, files, slots, dispatch}
(files pin the shipped bytes; slots/dispatch pin the ledger-derived content, so
a dirty-tree export with a --commit override cannot collide with a clean one).

Dispatch precedence (build-time resolution, one implementation per slot):
  honest / hack / semantic_match -> source file
  lifted                         -> src_lifted scaffold
  everything else                -> hle_stub (svc/OS region routes to HLE, never a return-0 stub)
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA = 1
KIND = "albw-export-bundle"
SOURCE_STATUSES = ("honest", "hack", "semantic_match")
LIFTED_STATUS = "lifted"
ALLOWED_PREFIXES = ("src/", "src_lifted/", "shared/include/")
FORBIDDEN_SUBSTRINGS = ("code.bin", "tools/armcc", "nnsdk", "/logs/", "rom/")
CONTRACT = ("App repos build exclusively from this bundle; bug reports cite "
            "bundle_sha256 + commit. No game bytes, no compiler, no SDK material.")


def git_commit(root):
    """Full commit hash of the checkout, or 'unknown' (tests pass --commit)."""
    try:
        out = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"],
                             capture_output=True, text=True, timeout=30)
        if out.returncode == 0:
            return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    head = os.path.join(root, ".git", "HEAD")
    try:
        with open(head) as fh:
            ref = fh.read().strip()
        if ref.startswith("ref: "):
            ref_file = os.path.join(root, ".git", ref[5:])
            with open(ref_file) as fh:
                return fh.read().strip()
        return ref
    except OSError:
        return "unknown"


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def load_ledger(root):
    with open(os.path.join(root, "functions.json")) as fh:
        return json.load(fh)


def load_funcs(root):
    with open(os.path.join(root, "funcs.json")) as fh:
        return json.load(fh)


def collect_files(root, ledger):
    """Repo-relative paths to ship: entry sources + project headers + funcs.json.

    Fail-closed: any entry path outside the allowed prefixes, or naming
    forbidden material, aborts the export.
    """
    files = {"funcs.json"}
    for addr, entry in ledger.items():
        path = entry.get("path")
        if not path:
            continue
        if entry.get("status") not in SOURCE_STATUSES + (LIFTED_STATUS,):
            continue
        norm = path.replace(os.sep, "/")
        if any(bad in norm for bad in FORBIDDEN_SUBSTRINGS):
            raise ValueError(f"refusing to bundle forbidden path {norm!r} (entry {addr})")
        if not norm.startswith(ALLOWED_PREFIXES):
            raise ValueError(f"entry {addr} path {norm!r} outside {ALLOWED_PREFIXES}")
        if not os.path.isfile(os.path.join(root, norm)):
            raise ValueError(f"entry {addr} path {norm!r} missing on disk")
        files.add(norm)
    inc = os.path.join(root, "shared", "include")
    if os.path.isdir(inc):
        for dirpath, _dirnames, filenames in os.walk(inc):
            for name in filenames:
                full = os.path.join(dirpath, name)
                files.add(os.path.relpath(full, root).replace(os.sep, "/"))
    return sorted(files)


def dispatch_slots(root, ledger):
    """One implementation per slot: union of ledger keys and funcs.json starts."""
    slots = {}
    funcs = load_funcs(root)
    for start in funcs.get("starts", []):
        slots["%08X" % start] = {"impl": "hle_stub", "kind": "unindexed", "file": None,
                                 "cc": None, "flags": None}
    for addr, entry in ledger.items():
        status = entry.get("status")
        if status in SOURCE_STATUSES:
            impl, kind = "source", status
        elif status == LIFTED_STATUS:
            impl, kind = "lifted", LIFTED_STATUS
        else:
            impl, kind = "hle_stub", status or "unknown"
        slots[addr] = {"impl": impl, "kind": kind, "file": entry.get("path"),
                       "cc": entry.get("cc"), "flags": entry.get("flags")}
    return dict(sorted(slots.items()))


def build_manifest(root, commit):
    """Everything except the on-disk copies: deterministic given (tree, commit)."""
    ledger = load_ledger(root)
    files = collect_files(root, ledger)
    file_list = [{"path": p, "sha256": _sha256_file(os.path.join(root, p))} for p in files]
    dispatch = dispatch_slots(root, ledger)
    counts = {"slots": len(dispatch), "files": len(file_list)}
    for d in dispatch.values():
        counts[d["impl"]] = counts.get(d["impl"], 0) + 1
    slots_doc = {"schema": SCHEMA, "slots": dict(sorted(ledger.items()))}
    dispatch_doc = {
        "schema": SCHEMA,
        "precedence": ["source(honest)", "source(hack)", "source(semantic_match)",
                       "lifted", "hle_stub"],
        "slots": dispatch,
    }
    bundle_sha256 = hashlib.sha256(_canon({"commit": commit, "files": file_list,
                                            "slots": slots_doc["slots"],
                                            "dispatch": dispatch_doc["slots"]})).hexdigest()
    manifest = {
        "schema": SCHEMA,
        "kind": KIND,
        "contract": CONTRACT,
        "commit": commit,
        "commit_short": commit[:12],
        "generated_by": "tools/export.py",
        "counts": counts,
        "files": file_list,
        "bundle_sha256": bundle_sha256,
    }
    return manifest, slots_doc, dispatch_doc


def write_bundle(root, out_dir, commit=None):
    commit = commit or git_commit(root)
    manifest, slots_doc, dispatch_doc = build_manifest(root, commit)
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    for doc, name in ((manifest, "manifest.json"), (slots_doc, "slots.json"),
                      (dispatch_doc, "dispatch.json")):
        path = os.path.join(out_dir, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    for entry in manifest["files"]:
        src = os.path.join(root, entry["path"])
        dst = os.path.join(out_dir, entry["path"])
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
    return manifest


def verify_bundle(root, bundle_dir, commit=None):
    """Re-derive the bundle from the tree and diff it against bundle_dir. [] = OK."""
    commit = commit or git_commit(root)
    manifest, slots_doc, dispatch_doc = build_manifest(root, commit)
    problems = []
    mpath = os.path.join(bundle_dir, "manifest.json")
    if not os.path.isfile(mpath):
        return [f"missing {mpath}"]
    with open(mpath) as fh:
        on_disk = json.load(fh)
    if on_disk.get("commit") != commit:
        problems.append(f"manifest.commit {on_disk.get('commit')!r} != tree commit {commit!r}")
    if on_disk.get("bundle_sha256") != manifest["bundle_sha256"]:
        problems.append(f"bundle_sha256 mismatch: bundle {on_disk.get('bundle_sha256')!r} "
                        f"vs re-derived {manifest['bundle_sha256']!r}")
    for doc, name in ((slots_doc, "slots.json"), (dispatch_doc, "dispatch.json")):
        p = os.path.join(bundle_dir, name)
        if not os.path.isfile(p):
            problems.append(f"missing {name}")
            continue
        with open(p) as fh:
            if json.load(fh) != doc:
                problems.append(f"{name} differs from the current tree")
    for entry in manifest["files"]:
        p = os.path.join(bundle_dir, entry["path"])
        if not os.path.isfile(p):
            problems.append(f"missing file {entry['path']}")
        elif _sha256_file(p) != entry["sha256"]:
            problems.append(f"file {entry['path']} sha256 mismatch (tampered or stale)")
    extra = []
    for dirpath, _dirnames, filenames in os.walk(bundle_dir):
        for name in filenames:
            rel = os.path.relpath(os.path.join(dirpath, name), bundle_dir).replace(os.sep, "/")
            if rel not in {"manifest.json", "slots.json", "dispatch.json"} \
                    and rel not in {e["path"] for e in manifest["files"]}:
                extra.append(rel)
    for rel in sorted(extra):
        problems.append(f"unexpected file in bundle: {rel}")
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "bundle"),
                    help="bundle output directory (default build/bundle)")
    ap.add_argument("--verify", metavar="DIR", help="verify an existing bundle against the current tree")
    ap.add_argument("--repro-check", action="store_true",
                    help="build twice in temp dirs; exit non-zero if bundle hashes differ")
    ap.add_argument("--commit", default=None, help="override the stamped commit hash (tests)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)

    if args.repro_check:
        hashes = []
        for _ in range(2):
            with tempfile.TemporaryDirectory() as tmp:
                m = write_bundle(ROOT, os.path.join(tmp, "bundle"), commit=args.commit)
                hashes.append(m["bundle_sha256"])
        ok = hashes[0] == hashes[1]
        if args.json:
            print(json.dumps({"repro_ok": ok, "bundle_sha256": hashes[0], "runs": hashes}))
        else:
            print("BUNDLE-REPRO %s %s" % ("OK" if ok else "MISMATCH", hashes[0]))
            if not ok:
                print("second run: %s" % hashes[1])
        return 0 if ok else 1

    if args.verify:
        problems = verify_bundle(ROOT, args.verify, commit=args.commit)
        if args.json:
            print(json.dumps({"verify": args.verify, "ok": not problems, "problems": problems}))
        else:
            if problems:
                for p in problems:
                    print("PROBLEM: " + p)
                print("VERIFY: FAIL (%d problems)" % len(problems))
            else:
                with open(os.path.join(args.verify, "manifest.json")) as fh:
                    m = json.load(fh)
                print("VERIFY: OK bundle_sha256=%s commit=%s" % (m["bundle_sha256"], m["commit"]))
        return 0 if not problems else 1

    manifest = write_bundle(ROOT, args.out, commit=args.commit)
    if args.json:
        print(json.dumps(manifest))
    else:
        c = manifest["counts"]
        out_rel = os.path.relpath(args.out, ROOT)
        out_show = args.out if out_rel.startswith("..") else out_rel
        print("BUNDLE %s" % manifest["bundle_sha256"])
        print("COMMIT %s" % manifest["commit"])
        print("OUT %s" % out_show)
        print("COUNTS slots=%(slots)s source=%(source)s lifted=%(lifted)s hle_stub=%(hle_stub)s files=%(files)s" % c)
        print("NEXT  app repo: build from %s (published artifact on releases); bug reports cite "
              "BUNDLE %s + COMMIT %s" % (out_show, manifest["bundle_sha256"][:16],
                                         manifest["commit_short"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
