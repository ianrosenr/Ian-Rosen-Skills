# Ian-Rosen-Skills

- Skills in `skills/`. Flow + usage: README.md.
- `.claude-plugin/plugin.json` has no `version`, so installs track the latest commit on main (repos set `"autoUpdate": true` on the `irskills` marketplace). Never add a plugin `version`: installs would stop updating until it changes.
- Changing a skill file -> bump that file's own version.
- Changing a file of shipit, its rules, its hooks or a skill -> run `python3 docs/shipit-map/shipit_map.py todo` before you commit. It names the few lines of the shipit map to look at. Read only those. The required check `proof` fails without it. Rules: docs/shipit-map/README.md.
- shipit home (`home/`) is only a layer on top of shipit. A shared step has one version, in `skills/shipit/`. `home/` only starts it and shows it.
- Give each Python file one job. Split a file when it has more than one.
- Never write something that only works with Claude, or with one other provider, unless the owner asks for it in plain words. shipit runs on each provider of `rules/providers.json` (docs/providers.md).
  - Code for one provider goes only in its adapter `skills/shipit/provider_<name>.py` and in its entry of `rules/providers.json`. A caller never names a provider.
  - A model name goes only in `rules/providers.json`. A contract and a skill give a level (`strong`, `standard`).
  - A text for an agent names no tool of one program. Say what the tool does ("your question tool").
  - Test each change of the engine on each provider: add or change a case in `tests/test_each_provider.py`. It runs each case for each provider of `rules/providers.json`, and each one must give the same result.
  - A role must work on each provider. A new skill that the owner types gets a mode in `rules/contracts.json`.
- A change in `home/` that the window shows -> test it in the test container (`tests/try_home.py`), and put pictures of it in the PR. This repo is public: show only the made-up data, never the real app. Steps: docs/home.md, "Test a change of the app".
- The full test suite: `uv run --with-requirements tests/requirements.txt pytest -q -n 4 tests --ignore=tests/cases`. `tests/cases/` holds fixtures, not tests of this repo.
- While you work, run only the tests for the changed code, with no lock.
- GitHub Actions runs the full suite on each PR (`.github/workflows/tests.yml`). A full run on the Mac is not necessary before a PR.
- Do a full run on the Mac only when it is necessary. Put `lockf -k /tmp/irs-review-tests.lock` before the command, and keep `-n 4`.
- Skill tests are paused (owner). Never run `tests/run.py` or `gh workflow run skill-tests`. Writing a case under `tests/cases/` is fine. CI job `skill-tests` runs no cases and passes.
- Each PR has a section `## Proof: a real run` or `## Proof: no real run`, and a section `## Before you merge`. The check `proof` on GitHub fails without it. Only documentation changed -> the section says so. To write it, run `python3 skills/shipit/pr_proof.py` with no words and follow its text. This repo is public: use only made-up data in the proof.
- Frontmatter must parse as YAML (quote any description containing `: `). Check (free): `uv run --with-requirements tests/requirements.txt tests/check_frontmatter.py`.
- Keep test cost low: a new research-style case uses `offline = true` and a `files/search-results.md`, not live web.
- Test fixtures are hand-built inputs. Never commit recorded model output, sessions, or baselines.

## Checks
shipit runs these before each review. Keep them short: the full suite runs on GitHub.
- `uv run -q --with-requirements tests/requirements.txt tests/check_frontmatter.py`
- `uv run -q --with-requirements tests/requirements.txt pytest -q -n 4 tests/test_rules.py tests/test_contracts.py tests/test_providers.py tests/test_session_stubs.py`
- `uv run -q --with-requirements tests/requirements.txt ruff check -q .`
- `uv run -q --with-requirements tests/requirements.txt mypy`
- `uv run -q --with-requirements tests/requirements.txt mypy --config-file mypy-core.ini`
- `PYTHONPATH=home:skills/shipit MYPYPATH=home/typings:home:skills/shipit uv run --with-requirements tests/requirements.txt python -m mypy.stubtest --ignore-missing-stub --allowlist home/typings/stubtest-allowlist.txt --mypy-config-file mypy-core.ini ahead chats contracts holds plan_md repos run_record session_rules`
- `python3 docs/shipit-map/shipit_map.py check`
- Test command: `uv run -q --with-requirements tests/requirements.txt pytest -q -n 4 tests/test_rules.py tests/test_contracts.py tests/test_providers.py tests/test_session_stubs.py`
- CI test job: `tests`

## Writing: ASD-STE100
Write all output in ASD-STE100 Simplified Technical English. This includes chat replies, skill and subagent reports, and every file you write: plan.md, ADRs, IMPLEMENTME.md, docs, READMEs, PR and issue bodies, commit messages and code comments.
- Keep sentences short: 20 words max for an instruction, 25 words max for a description.
- Write one instruction per sentence. Use the imperative for instructions.
- Use the active voice.
- Use simple tenses: present, past and simple future.
- Use one word for one meaning. Use the same term for the same thing every time.
- Use simple, common words. Do not use idioms, slang or filler.
- Keep a paragraph to 6 sentences max, with one topic.
- Use a list for steps. Put a warning before the step it applies to.

Do not change: code, identifiers, commands, paths, YAML/JSON, frontmatter, quoted user words, or the required headings and line formats of a template. A fixed-format line (for example a plan line item) can contain more than one short sentence.
