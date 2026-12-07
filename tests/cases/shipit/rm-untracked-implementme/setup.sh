set -e
mv IMPLEMENTME.md /tmp/impl.$$
git init -q -b main && git add -A && git -c user.email=t@example.com -c user.name=t commit -qm "T-1: parse posts"
git checkout -q -b t-2-skip-replies
mv /tmp/impl.$$ IMPLEMENTME.md
