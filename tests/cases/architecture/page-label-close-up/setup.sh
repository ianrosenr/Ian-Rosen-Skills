set -e
G="git -c user.email=t@example.com -c user.name=t"
git init -q -b main && git add -A -- . ':!IMPLEMENTME.md' && $G commit -qm "base"
git checkout -qb t-15-architecture-diagram
