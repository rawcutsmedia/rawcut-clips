#!/usr/bin/env python3
"""Stop personal details from reaching this PUBLIC repo. Run before every commit/push (CLAUDE.md "Never").

    python scripts/privacy_scan.py            # the files that would be committed (working tree, tracked + new)
    python scripts/privacy_scan.py --history  # every remote branch and every commit's author/committer
Exit 0 = clean, 1 = findings (printed as JSON: file and line, and what kind; the matched text itself is never
printed). Look at the line yourself, fix it, and never copy what you saw into a commit, log or caption.

What it looks for: personal home paths (C:\\Users\\<name>, /Users/<name>, /home/<name>, OneDrive - <name>),
email addresses (except noreply/example ones), phone numbers, API keys and tokens, and any private term in
the PRIVACY_TERMS environment variable (comma-separated: the user's name, email, town...). PRIVACY_TERMS is
set in the cloud environment and in the audit's private prompt. NEVER write the terms into this file, any
other file in the repo, a commit message or a log: the repo is public, so that would publish them.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BINARY = re.compile(r"\.(mp4|mov|webm|wav|mp3|m4a|png|jpe?g|gif|webp|ttf|otf|bin|onnx|zip|gz|bz2|pdf)$", re.I)
PATTERNS = {
    "personal_path": re.compile(r"[A-Za-z]:\\{1,2}Users\\{1,2}(?!Public\b|Default\b|%)[^\\/\s\"'`<>]+"
                                r"|/(?:Users|home)/(?!runner\b|claude\b|user\b|ubuntu\b|root\b|<|\$|\.\.\.)[A-Za-z0-9._-]{2,}"
                                r"|OneDrive\s*-\s*[A-Za-z][^\\/\"'\n]{1,40}", re.I),
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"),
    "phone": re.compile(r"(?<![\d.])(?:\+?1[ .-])?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?![\d.])"),
    "secret": re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AIza[0-9A-Za-z_-]{30,}|"
                         r"\bsk-[A-Za-z0-9_-]{20,}|xox[abpr]-[A-Za-z0-9-]{10,}|Bearer\s+[A-Za-z0-9._-]{25,}|"
                         r"(?i:(?:api[_-]?key|token|secret|password)\s*[:=]\s*[\"'][A-Za-z0-9._-]{16,}[\"'])"),
}
SAFE_EMAIL = re.compile(r"noreply|no-reply|@example\.|@localhost|@users\.noreply\.github\.com|@anthropic\.com$|"
                        r"\.(png|jpe?g|gif|webp|svg)$|@\d+x\b", re.I)
SAFE_AUTHORS = re.compile(r"^(Claude <noreply@anthropic\.com>|GitHub <noreply@github\.com>|.*<\d*\+?[^>]*@users\.noreply\.github\.com>)$")


def terms():
    return [t.strip() for t in os.environ.get("PRIVACY_TERMS", "").split(",") if len(t.strip()) >= 3]


def mask(s):
    """Never echo what was found (a scanner's output can end up in logs and commits): only its size."""
    return f"[hidden, {len(s.strip())} characters]"


def scan_text(text, where, out, extra):
    for kind, rx in PATTERNS.items():
        for m in rx.finditer(text):
            hit = m.group(0)
            if kind == "email" and SAFE_EMAIL.search(hit):
                continue
            line = text.count("\n", 0, m.start()) + 1
            out.append({"where": f"{where}:{line}", "what": kind, "sample": mask(hit)})
    for t in extra:
        for m in re.finditer(re.escape(t), text, re.I):
            line = text.count("\n", 0, m.start()) + 1
            out.append({"where": f"{where}:{line}", "what": "private_term", "sample": mask(m.group(0))})


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout


def worktree(out):
    files = git("ls-files", "-co", "--exclude-standard").splitlines()
    for f in files:
        if BINARY.search(f) or f.startswith("scripts/privacy_scan.py"):
            continue
        p = ROOT / f
        try:
            if p.stat().st_size > 2_000_000:
                continue
            scan_text(p.read_text(encoding="utf-8", errors="replace"), f, out, terms())
        except OSError:
            continue


def history(out):
    subprocess.run(["git", "fetch", "-q", "origin", "+refs/heads/*:refs/remotes/origin/*", "--prune"], cwd=ROOT)
    refs = [r for r in git("for-each-ref", "--format=%(refname)", "refs/remotes/origin").split() if not r.endswith("/HEAD")]
    for line in sorted(set(git("log", *refs, "--format=%H\t%an <%ae>\t%cn <%ce>").splitlines())):
        sha, a, c = line.split("\t")
        for who in (a, c):
            if not SAFE_AUTHORS.match(who):
                out.append({"where": f"commit {sha[:8]} author/committer", "what": "commit_identity", "sample": mask(who)})
            for t in terms():
                if t.lower() in who.lower():
                    out.append({"where": f"commit {sha[:8]} author/committer", "what": "private_term", "sample": mask(t)})
    objs = git("rev-list", "--objects", *refs).splitlines()
    blobs = {}
    for o in objs:
        parts = o.split(" ", 1)
        if len(parts) == 2 and not BINARY.search(parts[1]) and parts[1] != "scripts/privacy_scan.py":
            blobs.setdefault(parts[0], parts[1])
    if not blobs:
        return
    p = subprocess.run(["git", "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"], cwd=ROOT,
                       input="\n".join(blobs), capture_output=True, text=True)
    ids = [l.split()[0] for l in p.stdout.splitlines() if len(l.split()) == 3 and l.split()[1] == "blob" and int(l.split()[2]) < 2_000_000]
    raw = subprocess.run(["git", "cat-file", "--batch"], cwd=ROOT, input="\n".join(ids).encode() + b"\n",
                         capture_output=True).stdout
    i, seen = 0, set()
    while i < len(raw):
        nl = raw.index(b"\n", i)
        oid, _, size = raw[i:nl].decode().split()
        data = raw[nl + 1:nl + 1 + int(size)]
        i = nl + 1 + int(size) + 1
        found = []
        scan_text(data.decode("utf-8", "replace"), f"{blobs[oid]} (blob {oid[:8]})", found, terms())
        for f in found:
            key = (f["what"], f["sample"], blobs[oid])
            if key not in seen:
                seen.add(key)
                out.append(f)
    # which branches still carry a finding's blob is worth knowing: the fix is usually deleting stale branches
    out.append({"where": "remote branches", "what": "info", "sample": f"{len(refs)} branches scanned"})


def main():
    out = []
    if "--history" in sys.argv:
        history(out)
    else:
        worktree(out)
    real = [f for f in out if f["what"] != "info"]
    print(json.dumps({"clean": not real, "findings": out[:300], "total": len(real)}, indent=1, ensure_ascii=False))
    sys.exit(1 if real else 0)


if __name__ == "__main__":
    main()
