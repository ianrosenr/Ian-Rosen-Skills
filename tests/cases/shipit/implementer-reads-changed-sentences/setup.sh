set -e
G="git -c user.email=t@example.com -c user.name=t"
H=$(mktemp -d); mv IMPLEMENTME.md review-1.json "$H/"; mv docs/architecture "$H/"
git init -q -b main && git add -A && $G commit -qm base --allow-empty
git checkout -qb t-12-architecture-page
mkdir -p docs && mv "$H/architecture" docs/ && git add -A && $G commit -qm "T-12: architecture page"
mv "$H/IMPLEMENTME.md" . && mkdir -p .git/shipit/T-12 && mv "$H/review-1.json" .git/shipit/T-12/
