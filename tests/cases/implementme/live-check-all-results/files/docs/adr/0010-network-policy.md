# 0010: NetworkPolicy for callers

- status: accepted

## Decision
Only the namespaces `tailscale` and `status` can call the app. The cluster refuses every other caller. A check proves it: a pod in an unlisted namespace must fail to connect.
