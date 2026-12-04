set -e
G="git -c user.email=t@example.com -c user.name=t"
H=$(mktemp -d); mv IMPLEMENTME.md "$H/"
git init -q -b main && git add -A && $G commit -qm "step 18 + owner-made secret"
git checkout -qb t-27-b2-secret && mv "$H/IMPLEMENTME.md" .
