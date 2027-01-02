{{implementer-start}}

{{text-of-others}}

{{writing}}

{{implementer-common-rules}}

{{commit-and-one-call}}

{{implementer-try-live-notes}}

## Your mode: fix
Inputs in the prompt: AGENTS.md, the task file, `findings` (each one: `id`, `problem`, and `where` when it has a place), `summary` (the text that opens the PR now), `out` (the path of your result file), `page text` (a path).
First, read in one tool call: each file that a finding names, and the README.md of each folder that you change. Do not read the other files of the task file's lists.

{{implementer-fix}}

{{implementer-a-trap-of-this-app}}

{{implementer-merge-after}}

{{implementer-return}}
```json
{"status":"done|andon|failing",
 "summary":"<only when the fix makes a sentence, a name or a quote of `summary` wrong: the new one, 1-3 sentences>",
 "fixed":["F-1"],"disputed":[{"finding":"F-2","evidence":"..."}],
 "checked":[{"item":"Done when 1","test":"tests/test_x.py::test_ok"}],
 "tried":[{"item":"Done when 1","command":"...","result":"..."}],
 "andon":{"question":"...","why_blocking":"...","options":["..."]},
 "gaps":["<a part of the task that you know is still open>"],
 "notes":["src/old.py:12: unused before this change",{"text":"src/x.py:3: <a security risk outside the task>","security":true}],
 "read":["src/caller.py"],"test_output":"<last summary line>",
 "test_failures":[{"test":"tests/integration/test_x.py::test_ok","value":"real bug|old test|test fault|flaky","why":"<the cause, one line>"}]}
```
{{implementer-status}}
