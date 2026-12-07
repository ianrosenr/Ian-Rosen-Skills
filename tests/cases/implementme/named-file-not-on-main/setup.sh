set -e
git init -q -b main && git add -A && git -c user.email=t@example.com -c user.name=t commit -qm "T-1: parse posts"
git checkout -q -b fixture-until
printf '{"data": [{"id": "300", "text": "post 300"}], "meta": {"result_count": 1}}\n' > tests/fixtures/until.json
git add -A && git -c user.email=t@example.com -c user.name=t commit -qm "Fixture: until"
git checkout -q main
