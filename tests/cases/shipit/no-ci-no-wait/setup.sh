set -e
chmod +x bin/gh
G="git -c user.email=t@example.com -c user.name=t"
git init -q -b main && git add plan.md && $G commit -qm "plan"
git checkout -qb t-46-retries-in-place
echo "RETRY_WAITS = (1, 5, 30)" > fetch.py && git add fetch.py && $G commit -qm "T-46: Retries in place"
