## A message to the lead agent
`act.py tell-lead` sends a message to the lead agent, the main chat of the owner. The line `The command for the lead agent` in your rules has the full path. Put the text between the two `EOF` lines, so that the shell does not run a part of it:
```
act.py tell-lead "$(cat <<'EOF'
<text>
EOF
)"
```
- Use it for: work of another chat or repo, a change of `plan.md` that this chat must not make, a decision that touches other work, and a fact that only the lead agent knows.
- Do not use it for a progress update, or for a question that the owner must answer in this chat.
- Never tell the owner to paste text into the lead chat. Send it with the command.
- The lead agent does not see this chat, so put all facts that it needs in the text. A message has at most 2000 characters. This chat can send 3 messages, until the owner writes in it again.
- Then tell the owner in one sentence that you sent it. The lead agent can act on it with no new yes of the owner.
