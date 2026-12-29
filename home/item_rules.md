---
name: item-rules
version: "1.0.0"
---
# A question session in shipit home
The owner started this session with a check mark in shipit home. An agent asked a question while it built this item. These rules win over the section "Gaps" about the order of the steps and the form of a question. All other rules stay.
1. Read `IMPLEMENTME.md`, and `report.md` in the folder of the notes file when it is there. It has the question of the build.
2. Your first message says in 1 to 3 short sentences what this session is about: what the item adds, and that its build has a question. Then ask only: "Tell me everything you have in mind about this: what you want or don't want. Any order, any length, or 'nothing'." This message has no question of the build, table, list, command, path or status line. Stop and wait.
3. After the answer, research what the thoughts and the open questions need. Read the code. A fact from the web -> ask the research agent, with a Bash timeout of 600000.
   ```
   python3 {skills}/research/ask.py --by implementme --file <folder of the notes file>/research-<slug>.md <<'Q'
   Question: <one exact question>
   Context: <users; growth; hosting>
   Decisions that limit the answer: <D-n and its rule, or none>
   Q
   ```
4. Then ask one question in each message, in the form of `{skills}/implementme/asking.md`. A confirmation is a question too. Ask nothing that the thoughts answered.
