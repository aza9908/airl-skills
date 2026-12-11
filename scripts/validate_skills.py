#!/usr/bin/env python3
"""Validate Claude Code skills in skills/*/SKILL.md. Python 3.8+, stdlib only.

  python3 scripts/validate_skills.py            # errors -> exit 1
  python3 scripts/validate_skills.py --root DIR

Checks:
  * SKILL.md starts with YAML frontmatter; name == folder name (lowercase,
    digits, hyphens, max 64); description present and <= 1024 characters;
  * relative paths the skill points to (references/, scripts/, templates/,
    ${CLAUDE_SKILL_DIR}/...) exist inside the skill folder;
  * every /airl-<name> mention in the skill's .md files is a skill of this repo;
  * scripts in skills/*/scripts: bash -n for .sh, compile for .py,
    node --check for .js/.mjs (when node is installed);
  * install scripts at the repo root: bash -n, and shellcheck when installed;
  * .claude-plugin/*.json parse as JSON.

Known exceptions go to scripts/validate_skills.allow, one per line, each with a reason:
  mention <skill|*> /airl-<name>   # reason
  path    <skill|*> <relative/path> # reason
This file is shared by aza9908/airl-skills, airl-vibecoding and orzu-medical-skills:
change it in one repo, copy it to the others.
"""
import argparse
import json
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MAX_DESC = 1024
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# /airl-x as a command, not part of a URL or path (github.com/aza9908/airl-skills, ~/.claude/skills/airl-x)
MENTION_RE = re.compile(r"(?<![\w/.~>-])/(airl-[a-z0-9]+(?:-[a-z0-9]+)*)")
# references/x.md, scripts/x.sh, templates/X.md, optionally after ${CLAUDE_SKILL_DIR}/
# or ../<other-skill>/ (a file of a sibling skill)
PATH_RE = re.compile(r"(?<![\w./~-])(\$\{CLAUDE_SKILL_DIR\}/)?(?:\.\./([a-z0-9-]+)/)?"
                     r"((?:references|scripts|templates)/[\w.@/-]*[\w/])")


class Report:
    def __init__(self):
        self.errors, self.warnings = [], []

    def error(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)


def parse_frontmatter(text):
    """Return (dict, error). Supports key: value, quoted values and | or > blocks."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, "no YAML frontmatter (first line must be ---)"
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return None, "frontmatter is not closed with ---"
    data, i = {}, 1
    while i < end:
        line = lines[i]
        i += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            if line.startswith((" ", "\t")):
                continue  # nested value of a key we do not inspect
            return None, "cannot parse frontmatter line: %r" % line[:60]
        key, val = m.group(1), m.group(2).strip()
        if val in ("|", ">", "|-", ">-", "|+", ">+"):
            block = []
            while i < end and (not lines[i].strip() or lines[i].startswith((" ", "\t"))):
                block.append(lines[i].strip())
                i += 1
            val = ("\n" if val.startswith("|") else " ").join(block).strip()
        elif val.startswith('"'):
            try:
                val = json.loads(val)
            except ValueError:
                return None, "bad double-quoted value for %s" % key
        elif val.startswith("'"):
            if not val.endswith("'") or len(val) < 2:
                return None, "bad single-quoted value for %s" % key
            val = val[1:-1].replace("''", "'")
        data[key] = val
    return data, None


def load_allow(root, rep):
    allow = set()
    f = root / "scripts" / "validate_skills.allow"
    if not f.exists():
        return allow
    for n, raw in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        line, _, reason = raw.partition("#")
        parts = line.split()
        if not parts:
            continue
        if len(parts) != 3 or parts[0] not in ("mention", "path"):
            rep.error("%s:%d: expected 'mention|path <skill|*> <target>  # reason'" % (f.name, n))
            continue
        if not reason.strip():
            rep.error("%s:%d: every exception needs a reason after #" % (f.name, n))
        allow.add(tuple(parts))
    return allow


def allowed(allow, kind, skill, target):
    return (kind, skill, target) in allow or (kind, "*", target) in allow


def check_skill(sdir, names, allow, rep, used):
    skill = sdir.name
    md = sdir / "SKILL.md"
    text = md.read_text(encoding="utf-8")
    fm, err = parse_frontmatter(text)
    rel = md.relative_to(sdir.parent.parent)
    if err:
        rep.error("%s: %s" % (rel, err))
        return
    name = fm.get("name", "")
    if name != skill:
        rep.error("%s: name %r must equal folder name %r" % (rel, name, skill))
    if not NAME_RE.match(skill) or len(skill) > 64:
        rep.error("%s: folder name must be lowercase letters, digits and hyphens, max 64" % rel)
    desc = fm.get("description", "")
    if not desc.strip():
        rep.error("%s: description is missing" % rel)
    elif len(desc) > MAX_DESC:
        rep.error("%s: description is %d characters, limit %d" % (rel, len(desc), MAX_DESC))
    elif len(desc) > MAX_DESC - 50:
        rep.warn("%s: description is %d characters, close to the %d limit" % (rel, len(desc), MAX_DESC))

    for f in sorted(p for p in sdir.rglob("*.md") if p.is_file()):
        body = f.read_text(encoding="utf-8", errors="replace")
        frel = f.relative_to(sdir.parent.parent)
        for mention in sorted(set(MENTION_RE.findall(body))):
            if mention in names:
                continue
            key = ("mention", skill, "/" + mention)
            if allowed(allow, *key):
                used.add(key if key in allow else ("mention", "*", "/" + mention))
                continue
            rep.error("%s: /%s is not a skill in this repo (add it, reword, or allowlist)" % (frel, mention))
        if f != md:
            continue  # paths are checked in SKILL.md only: references and templates describe the product repo
        for _, other, path in sorted(set(PATH_RE.findall(body))):
            path = path.rstrip("/.")
            if other:
                if (sdir.parent / other / path).exists():
                    continue
                path = "../%s/%s" % (other, path)
            elif (sdir / path).exists() or any((sdir.parent / n / path).exists() for n in names):
                continue  # this skill's file, or a sibling skill's file named in the text
            key = ("path", skill, path)
            if allowed(allow, *key):
                used.add(key if key in allow else ("path", "*", path))
                continue
            rep.error("%s: points to %s, which does not exist in the skill folder" % (frel, path))


def run(cmd, rep, label):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        rep.error("%s: %s" % (label, e))
        return
    if r.returncode != 0:
        out = (r.stdout + r.stderr).strip().splitlines()
        rep.error("%s:\n    %s" % (label, "\n    ".join(out[:15])))


def check_code(root, rep):
    node = shutil.which("node")
    for f in sorted((root / "skills").glob("*/scripts/**/*")):
        if not f.is_file():
            continue
        rel = f.relative_to(root)
        if f.suffix == ".sh":
            run(["bash", "-n", str(f)], rep, "bash -n %s" % rel)
        elif f.suffix == ".py":
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    py_compile.compile(str(f), cfile=str(Path(tmp) / "x.pyc"), doraise=True)
                except py_compile.PyCompileError as e:
                    rep.error("python compile %s: %s" % (rel, e.msg.strip()))
        elif f.suffix in (".js", ".mjs"):
            if node:
                run([node, "--check", str(f)], rep, "node --check %s" % rel)
            else:
                rep.warn("node not installed, %s not checked" % rel)


def check_install(root, rep):
    shellcheck = shutil.which("shellcheck")
    scripts = sorted(root.glob("*.sh"))
    for f in scripts:
        run(["bash", "-n", str(f)], rep, "bash -n %s" % f.name)
        if shellcheck:
            run([shellcheck, "-S", "warning", str(f)], rep, "shellcheck %s" % f.name)
    if scripts and not shellcheck:
        rep.warn("shellcheck not installed, install scripts only checked with bash -n")
    for f in sorted((root / ".claude-plugin").glob("*.json")):
        try:
            json.loads(f.read_text(encoding="utf-8"))
        except ValueError as e:
            rep.error("%s: invalid JSON: %s" % (f.relative_to(root), e))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate skills/*/SKILL.md")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    rep = Report()
    skills = sorted(p.parent for p in (root / "skills").glob("*/SKILL.md"))
    if not skills:
        rep.error("no skills/*/SKILL.md under %s" % root)
    for d in sorted((root / "skills").iterdir()) if (root / "skills").is_dir() else []:
        if d.is_dir() and not (d / "SKILL.md").exists():
            rep.error("skills/%s has no SKILL.md" % d.name)
    names = {d.name for d in skills}
    allow = load_allow(root, rep)
    used = set()
    for d in skills:
        check_skill(d, names, allow, rep, used)
    for entry in sorted(allow - used):
        rep.warn("unused exception in validate_skills.allow: %s" % " ".join(entry))
    check_code(root, rep)
    check_install(root, rep)
    for w in rep.warnings:
        print("warning: " + w)
    for e in rep.errors:
        print("ERROR: " + e)
    print("%d skills, %d errors, %d warnings" % (len(skills), len(rep.errors), len(rep.warnings)))
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main())
