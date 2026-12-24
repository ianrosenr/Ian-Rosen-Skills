# <tool name>
slug: <slug> | automerge: <yes|no> | test_cmd: `<cmd>`

## Goal
<2-4 lines in the owner's words: what the tool does and for whom>

## How it runs
- runtime: <for example Python 3.12, uv>
- start: <command, schedule or URL>
- where: <laptop | homelab | GitHub Actions | other>
- input: <what goes in>
- output: <what comes out>
- storage: <none | what, where>
- outside services: <none | each service and what for>

## Decisions
- <one line per answer or choice; mark your own choices "(Claude)". After the merge, only this section stays in force>

## Security and cost
- secrets: <no | yes: what, where it comes from, login method (OAuth, OIDC, CLI login, or static key: why no other login)>
- auth: <no | yes: what>
- exposed: <no | yes: port or URL>
- personal data: <no | yes: what>
- delete: <no | yes: what>
- paid service: <no | yes: what, spend limit>
- paid dependency: <no | yes: what>

## End-to-end check
- run: `<the command a user runs; it must run on this computer, with fake outside services>`
- expect: <what the user must see>

## Out of scope
- <what not to build>

## Questions
- none
