"""Makes Codex trust the guard hook of shipit, and no other hook.

Codex runs a hook only after the owner approved it: it keeps a key and a hash of each approved hook. `--dangerously-bypass-hook-trust` turns that off for all hooks, also for one of the owner, of a plugin or of a repo.
So shipit asks Codex for the key and the hash of its own hook (`hooks/list`, no model call), and approves only that one, in the start options of the session. No Codex file changes. Measured with Codex 0.166.0.
"""

import tempfile

from usage_read import answer

MESSAGES = [{"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "shipit", "title": "shipit", "version": "1.0.0"}, "capabilities": None}},
            {"method": "initialized"}, {"id": 2, "method": "hooks/list", "params": {}}]
NOT_SAFE = "Codex does not accept the hook that holds the limits of an agent, so no session started. Maybe this version of Codex is too new or too old for shipit"


def trusted(options, config, program="codex", env=None):
    """The start options that approve the hook in `options` (`-c hooks.PreToolUse=...`). config: makes start options from a dict (provider_codex.config).
    Codex does not trust the hook after that -> ValueError, because a session without the guard has no limits."""
    more = config({"hooks.state": {h["key"]: {"trusted_hash": h["currentHash"]} for h in own(options, program, env)}})
    hooks = own([*options, *more], program, env)
    if not hooks or any(h["trustStatus"] != "trusted" or not h["enabled"] for h in hooks):
        raise ValueError(NOT_SAFE)
    return more


def own(options, program, env):
    """The hooks that come from the start options, as Codex sees them."""
    try:
        said = answer([program, "app-server", *options, "--listen", "stdio://"], MESSAGES, tempfile.gettempdir(), lambda m: m.get("id") == 2, env, timeout=20)
        return [h for d in said["result"]["data"] for h in d["hooks"] if h["source"] == "sessionFlags"]
    except (OSError, ValueError, KeyError) as e:
        raise ValueError(NOT_SAFE) from e
