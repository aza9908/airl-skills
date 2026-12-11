# AGENTS.md

AIRL skills for Claude Code (course VibeOps by AI Research Labs, airl.kz). Each
`skills/<name>/` is one skill: `SKILL.md` (Russian instructions for Claude) plus
`references/`, `scripts/`, `templates/`. Participants install them with `install.sh`
into `~/.claude/skills/`, or as the Claude Code plugin `airl` (`.claude-plugin/`).

## Layout

- `skills/<name>/SKILL.md` - frontmatter `name` must equal the folder name, `description` max 1024 chars
- `skills/*/scripts/` - helper scripts the skills run (Python stdlib, bash, node)
- `skills/*/templates/` - documents the skills create in the user's repo (source of truth)
- `methodology/` - course guides; `methodology/templates/` is a generated mirror of `skills/*/templates/`
- `tests/`, `skills/*/tests/` - pytest suites (stdlib + git, no network)
- `examples/airl-hub-demo/` - demo hub built with the skills (own node tests, not part of `check`)
- `scripts/validate_skills.py` - shared validator, same file in airl-vibecoding and orzu-medical-skills

## Commands

```bash
pip install -r requirements-dev.txt     # pytest, pyyaml, shellcheck
bash scripts/check.sh                   # run before every commit: validate + pytest + template sync
python3 scripts/validate_skills.py      # frontmatter, paths, /airl-* links, bash -n, shellcheck, node --check
python3 -m pytest                       # all tests from the repo root
python3 scripts/sync_templates.py       # after editing skills/*/templates/ (--check only compares)
bash install.sh                         # installs into ~/.claude/skills (replaces each skill folder)
```

Database tests (`tests/test_db_suites.py`, `tests/test_airl_ai.py`) skip unless
`TEST_DATABASE_URL` points to a throwaway PostgreSQL 16 database. They create and drop
scratch schemas. Never use a production database for them.

CI: `.github/workflows/checks.yml` runs `bash scripts/check.sh` on pull requests and pushes to `main`.

## Conventions

- Skill text, comments and user-facing messages are in Russian, plain language for non-programmers.
- Skill scripts use the Python stdlib only (3.8+); no new runtime dependencies.
- Refer to a skill's own files as `${CLAUDE_SKILL_DIR}/scripts/...`.
- A `/airl-<name>` mention must be a skill in this repo, or an entry with a reason in
  `scripts/validate_skills.allow`.
- After changing a skill that orzu-medical-skills also ships (airl-code-review,
  airl-context, airl-dwh), resync it there: `python3 scripts/sync_skills.py --src ../airl-skills`.
- Commits: small and focused, message in English.

## Do not

- Edit `methodology/templates/<skill>/` by hand: change `skills/<skill>/templates/` and run `sync_templates.py`.
- Rename a skill or the plugin without checking aza9908/airl-vibecoding and orzu-medical-skills for name clashes.
- Run DB tests, `test_modules.sh` or skill scripts against a real company database or server.
- Commit secrets, `.env` files or real personal data (examples use made-up data).
- Delete or skip existing tests to get green.
