# Decisions in force

| Area | Decision | The full rule | Replaces / amends / builds on |
|---|---|---|---|
| Hosting | D-1 | The app runs with Docker Compose on one rented server. Only the owner's Tailscale devices reach it. No port is open to the internet. | - |
| Data | D-2 | Ideas are in one SQLite file on the server. Litestream copies it to a storage bucket each minute, and copies stay for 30 days. | - |
| Security | D-3 | The worker reads outside text. It reaches only the Claude address and the job endpoints of the web app. Its token is a Compose secret file, never in an image or a log. | - |
