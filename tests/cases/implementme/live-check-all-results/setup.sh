set -e
G="git -c user.email=t@example.com -c user.name=t"
git init -q -b main && git add -A && $G commit -qm "T-13: done"
