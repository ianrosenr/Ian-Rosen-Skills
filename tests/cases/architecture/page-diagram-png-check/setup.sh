set -e
G="git -c user.email=t@example.com -c user.name=t"
git init -q -b main && git add -A -- . ':!IMPLEMENTME.md' && $G commit -qm "T-30: architecture page for chunk 2"
git checkout -qb t-33-architecture-page-chunk-3
