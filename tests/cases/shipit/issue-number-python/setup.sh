set -e
chmod +x bin/gh
G="git -c user.email=t@example.com -c user.name=t"
git init -q -b main && $G commit -q --allow-empty -m "start"
git checkout -qb t-46-retries-in-place
