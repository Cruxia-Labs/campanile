"""scars — the birth record of an instruction file.

An agent contract (AGENTS.md, CLAUDE.md, .cursorrules, GEMINI.md) is a
set of standing orders with a full public revision history. This module
replays that history and dates every prohibition's BIRTH — the commit
that first added it — and reports whether the birth commit also changed
code. A prohibition born alongside a code change is CO-COMMITTED: the
commandment and the correction arrived together. Co-committed is a fact
about commits, never a claim about causes, minds, or fault.

Scar tissue (n): the fraction of a contract's prohibitions that were
born in the same commit as code changes.

Pure stdlib + the git binary. Reads structure and the contract file
itself; author identities are never read, stored, or printed.

One law learned the hard way and enforced here: `git log --follow
--reverse` silently truncates history to a single commit. The walker
takes git's forward order and reverses in Python.
"""
from __future__ import annotations

import difflib
import re
import subprocess
from pathlib import Path

CONTRACT_NAMES = ("AGENTS.md", "CLAUDE.md", ".cursorrules", "GEMINI.md")
PROHIB = re.compile(r"\b(never|do not|don't|must not|forbidden)\b", re.I)
MIN_RULE_LEN = 15


def _git(repo: str, *args: str, timeout: int = 300) -> str:
    try:
        return subprocess.run(
            ["git", "-C", repo, *args], capture_output=True, timeout=timeout
        ).stdout.decode("utf-8", "replace")
    except Exception:
        return ""


def find_contracts(repo: str) -> list[str]:
    """Files at HEAD whose basename is a known contract name (works on
    worktrees and bare clones alike)."""
    out = _git(repo, "ls-tree", "-r", "--name-only", "HEAD")
    return sorted(p for p in out.splitlines()
                  if Path(p).name in CONTRACT_NAMES)


def births(repo: str, path: str) -> list[dict]:
    """Every prohibition birth in the contract's full history.

    Returns dicts: rule, date (UTC day), commit, co_committed (bool),
    n_other_files (int). Deduplicated by normalized rule prefix so a
    rule that moves within the file is born once.
    """
    hist = [ln.split(None, 1) for ln in
            _git(repo, "log", "--follow", "--format=%H %cs", "--",
                 path).splitlines()[::-1] if ln.strip()]
    prev: list[str] = []
    seen: set[str] = set()
    out: list[dict] = []
    for sha, date in hist:
        cur = _git(repo, "show", f"{sha}:{path}", timeout=120)
        if not cur:
            continue  # unreadable at this commit (rename hop); next wins
        cur_lines = cur.splitlines()
        adds = [ln[2:].strip() for ln in difflib.ndiff(prev, cur_lines)
                if ln.startswith("+ ")]
        prev = cur_lines
        born_here = []
        for a in adds:
            if PROHIB.search(a) and len(a) > MIN_RULE_LEN:
                key = re.sub(r"\W+", "", a.lower())[:60]
                if key not in seen:
                    seen.add(key)
                    born_here.append(a)
        if not born_here:
            continue
        other = [f for f in _git(repo, "show", "--name-only", "--format=",
                                 sha, timeout=120).splitlines()
                 if f.strip() and Path(f.strip()).name not in CONTRACT_NAMES]
        for a in born_here:
            out.append({"rule": a, "date": date, "commit": sha[:12],
                        "co_committed": bool(other),
                        "n_other_files": len(other)})
    return out


def census(repo: str) -> dict:
    """The scar census of one repository's contracts."""
    files = []
    for path in find_contracts(repo):
        b = births(repo, path)
        co = sum(1 for x in b if x["co_committed"])
        files.append({"path": path, "births": len(b), "co_committed": co,
                      "records": b})
    tot = sum(f["births"] for f in files)
    co = sum(f["co_committed"] for f in files)
    return {"contracts": files, "births": tot, "co_committed": co}


def render(repo_name: str, cen: dict, full: bool = False) -> str:
    """The report. Dates and counts; rule text only with --rules."""
    lines = []
    if not cen["contracts"]:
        lines.append(f"campanile scars — {repo_name}: no agent contract "
                     f"found ({', '.join(CONTRACT_NAMES)})")
        return "\n".join(lines) + "\n"
    for f in cen["contracts"]:
        n, co = f["births"], f["co_committed"]
        pct = f"{100 * co // n}%" if n else "—"
        lines.append(f"{f['path']}: {n} prohibition births, "
                     f"{co} co-committed with code changes ({pct})")
        for r in f["records"] if full else f["records"][:0]:
            mark = "±" if r["co_committed"] else " "
            lines.append(f"  {r['date']} {mark} {r['rule'][:100]}")
    n, co = cen["births"], cen["co_committed"]
    if n:
        lines.append(f"scar tissue: {co}/{n} prohibitions born in the same "
                     f"commit as code changes ({100 * co // n}%)")
    lines.append("")
    lines.append("co-committed is a fact about commits — the rule and the "
                 "change arrived together. it is a reading of the record, "
                 "never a claim about causes or intent.")
    return "\n".join(lines) + "\n"
