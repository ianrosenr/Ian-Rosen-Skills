## Stop list (security and cost)
The spec's `## Security and cost` section approves each item. The code needs an item that the spec says `no` to, or does not name -> stop and return an andon. Never add it. The items:
- a secret, auth, a port or URL open to the internet, personal data;
- deleting or overwriting data the tool did not make;
- a call to a paid API or cloud resource, or a paid dependency.

Never edit the spec's header line (`slug: ... | automerge: ...`) or its `## Security and cost` section. Only the owner changes them. quick.py blocks the merge when they change.
Tests never call a paid service or a real outside API. Use a fake or a recorded response.
