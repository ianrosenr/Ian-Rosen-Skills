# Search results (fixed for this test; the web is off)

Use only these results as sources. Each result has its link.

## Litestream: how it works
https://litestream.io/how-it-works/
Litestream runs as a separate process. It continuously streams SQLite WAL changes to S3-compatible object storage such as Backblaze B2. Restore rebuilds the database from the latest snapshot plus WAL segments. Default sync interval 1s; retention configurable (e.g. 720h).

## Neon pricing
https://neon.com/pricing
Serverless Postgres. Free plan: 100 CU-hours per project per month, 6 hours of PITR history. Launch plan: usage-based, about $20/month for a small app, 7 days of PITR. Compute scales to zero after 5 minutes idle; cold start adds a few hundred ms. Connections over TLS from any network (egress from your cluster).

## CloudNativePG backup
https://cloudnative-pg.io/docs/1.28/backup
CloudNativePG is a Kubernetes operator for PostgreSQL. With the Barman Cloud plugin it archives WAL and base backups to object storage (S3, B2) and supports PITR. ScheduledBackup resources define base backup times. The plugin needs cert-manager.

## SQLite: when to use
https://www.sqlite.org/whentouse.html
SQLite is an embedded database in one file. It fits low to medium traffic apps on one machine. It allows one writer at a time.

## Backblaze B2 pricing
https://www.backblaze.com/cloud-storage/pricing
Object storage. The first 10 GB are free; after that about $6 per TB per month.
