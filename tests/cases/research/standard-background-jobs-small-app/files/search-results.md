# Search results (fixed for this test; the web is off)

Use only these results as sources. Each result has its link.

## Kubernetes CronJob
https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/
A CronJob creates a Job on a repeating schedule (cron syntax). Each run is a new pod. Settings: `concurrencyPolicy`, `startingDeadlineSeconds`, history limits. Works on k3s.

## crontab(5)
https://man7.org/linux/man-pages/man5/crontab.5.html
cron runs commands on a schedule on one machine. No retries or run history by default.

## systemd timers
https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html
A timer unit starts a service unit on a calendar schedule. `Persistent=true` runs a missed job after boot. Logs go to the journal.

## APScheduler
https://apscheduler.readthedocs.io/en/3.x/
In-process Python scheduler: cron, interval and date triggers inside the app process. Job stores can persist jobs in a database. With several app processes, each one runs the jobs unless only one process runs the scheduler.

## RQ (Redis Queue)
https://python-rq.org/docs/
Python job queue on Redis. Workers take jobs from the queue. Scheduling needs `rq-scheduler` or `enqueue_at`. Needs a Redis server.

## Celery
https://docs.celeryq.dev/en/stable/
Distributed task queue. Needs a broker (RabbitMQ or Redis) and workers; Celery beat runs periodic tasks. Used for high volume across many machines.
