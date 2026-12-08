set -e
mv tests/fixtures/page1.json /tmp/page1.$$ 
git init -q -b main && git add -A && git -c user.email=t@example.com -c user.name=t commit -qm "Start"
mv /tmp/page1.$$ tests/fixtures/page1.json
