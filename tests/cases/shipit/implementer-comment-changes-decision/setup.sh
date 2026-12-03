# one commit on a t-* branch; issue.md and comments.json stay uncommitted (shipit keeps them in its run dir)
set -e
G="git -c user.email=t@example.com -c user.name=t"
git init -q -b main && git checkout -qb t-10-sources-config
git add -A -- . ':!issue.md' ':!comments.json' && $G commit -qm "T-10: sources config"
