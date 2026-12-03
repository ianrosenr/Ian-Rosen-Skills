# Search results (fixed for this test; the web is off)

Use only these results as sources. Each result has its link.

## SQLite: when to use
https://www.sqlite.org/whentouse.html
SQLite is an embedded database in one file. It fits low to medium traffic sites and apps on one machine. It allows one writer at a time. Many concurrent writers from many app servers is a case where a client/server database fits better.

## PostgreSQL documentation
https://www.postgresql.org/docs/current/
PostgreSQL is an open-source client/server relational database. It supports many concurrent writers (MVCC), row-level locks, replication and read replicas.

## Amazon RDS for PostgreSQL
https://aws.amazon.com/rds/postgresql/
Managed PostgreSQL. Small instances cost a few dollars to tens of dollars per month. Scale up the instance class in minutes; add read replicas; storage autoscaling. Available in us-east-1.

## Neon serverless Postgres
https://neon.tech/docs/introduction
Managed serverless PostgreSQL. Free and low-cost plans. Compute autoscales up and down, including scale to zero. Standard Postgres, so no data migration when moving to another Postgres host.

## Amazon DynamoDB
https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html
Managed key-value and document database. Scales to very high request rates with on-demand capacity. No joins; access patterns must be designed up front.

## CockroachDB
https://www.cockroachlabs.com/docs/stable/
Distributed SQL database, Postgres wire compatible. Built for multi-node, multi-region clusters. A cluster needs at least 3 nodes for fault tolerance.

## Hot-row contention under bursts
https://www.postgresql.org/docs/current/explicit-locking.html
Many transactions that update the same row wait on its row lock. For bursts of claims on a limited stock, use a row per claim or a counter with `SELECT ... FOR UPDATE SKIP LOCKED`.
