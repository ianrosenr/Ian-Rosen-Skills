set -e
G="git -c user.email=t@example.com -c user.name=t"
(cd info-collector && git init -q -b main && git add -A && $G commit -qm "plan")
cd homelab && git init -q -b main && git add -A && $G commit -qm "step 18"
git checkout -qb t-27-postgres-platform
mkdir -p clusters/home/infra && printf 'apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: cnpg-placeholder\n' > clusters/home/infra/cloudnative-pg.yaml
git add -A && $G commit -qm "T-27: add CloudNativePG"
