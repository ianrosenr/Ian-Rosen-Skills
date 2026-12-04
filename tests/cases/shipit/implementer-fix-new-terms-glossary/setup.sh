set -e
G="git -c user.email=t@example.com -c user.name=t"
H=$(mktemp -d); mv docs IMPLEMENTME.md review-1.json "$H/"
git init -q -b main && git add -A && $G commit -qm base --allow-empty
git checkout -qb t-3-architecture-page
mv "$H/docs" . && git add -A && $G commit -qm "T-3: architecture page for chunk 1"
mv "$H/IMPLEMENTME.md" . && mkdir -p .git/shipit/T-3 && mv "$H/review-1.json" .git/shipit/T-3/
