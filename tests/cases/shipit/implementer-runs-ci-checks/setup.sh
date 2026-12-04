set -e
G="git -c user.email=t@example.com -c user.name=t"
H=$(mktemp -d); mv IMPLEMENTME.md "$H/"
git init -q -b main && git add -A && $G commit -qm "app with CI lint"
git checkout -qb t-28-manifest-test && mv "$H/IMPLEMENTME.md" .
