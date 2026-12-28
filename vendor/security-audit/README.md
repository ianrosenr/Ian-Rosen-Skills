# security-audit (copy)

A part of https://github.com/cloudflare/security-audit-skill (MIT, see `LICENSE`), commit `ff8913ca900023b4b50b7d0db54fb9c321d7d29f` (2026-12-17). It holds only what a review of one change needs.

- `diff-review/build-packet.cjs` makes the prompt of the security agent. `diff-review/gate.cjs` checks its answer.
- `skills/shipit/security_review.py` runs both. They need Node.js 18 or later and git.
- It is not a skill. Never copy the `SKILL.md` of the original: Claude Code would then load its description in each session. Only shipit starts this review.
- Do not change these files. To update: read the changes in the original repo, copy the same files from a newer commit, and write that commit here.
