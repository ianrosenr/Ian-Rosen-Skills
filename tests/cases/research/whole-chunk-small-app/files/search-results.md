# Search results (fixed for this test; the web is off)

Use only these results as sources. Each result has its link.

## Tailscale: share a node with another user
https://tailscale.com/kb/1084/sharing
Share one machine with people outside your tailnet. They accept an invite and reach only that machine. Free plan supports sharing.

## Tailscale Serve
https://tailscale.com/kb/1312/serve
Serve a local web app to your tailnet over HTTPS with a tailnet name. Not public.

## Tailscale Funnel
https://tailscale.com/kb/1223/funnel
Expose a local service to the public internet through Tailscale. Anyone with the URL can reach it.

## Tailscale identity headers
https://tailscale.com/kb/1312/serve#identity-headers
With Serve, requests carry `Tailscale-User-Login` and `Tailscale-User-Name` headers. The app can use them as the signed-in user, with no passwords.

## FastAPI security: OAuth2 with password and JWT
https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/
Own user accounts: hashed passwords, a token endpoint, and a current-user dependency.

## FastAPI Users
https://fastapi-users.github.io/fastapi-users/latest/
Library for FastAPI: registration, login, password reset, OAuth providers, SQLAlchemy backend.

## Authelia
https://www.authelia.com/overview/prologue/introduction/
Self-hosted single sign-on and 2FA portal in front of apps via a reverse proxy. Needs its own config, storage and session store.

## Keycloak
https://www.keycloak.org/documentation
Open-source identity and access management server. Realms, OIDC, SAML, user federation. Made for organizations.

## Sharing permissions: a share table
https://docs.sqlalchemy.org/en/20/orm/basic_relationships.html#many-to-many
A many-to-many association table (recipe_id, user_id) records who may see which recipe. One join answers "recipes shared with me".

## Row-level security (PostgreSQL)
https://www.postgresql.org/docs/current/ddl-rowsecurity.html
Database policies limit which rows a user can see. Needs Postgres and a database role or setting per user.

## Relationship-based access control (OpenFGA)
https://openfga.dev/docs/fga
Authorization service for fine-grained, relationship-based permissions. Runs as a separate service with its own store.
