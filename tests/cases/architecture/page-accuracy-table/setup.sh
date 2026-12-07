set -e
G="git -c user.email=t@example.com -c user.name=t"
git init -q -b main && git add -A -- . ':!IMPLEMENTME.md' && $G commit -qm "T-3: architecture page for chunk 1"
git checkout -qb t-10-architecture-page
