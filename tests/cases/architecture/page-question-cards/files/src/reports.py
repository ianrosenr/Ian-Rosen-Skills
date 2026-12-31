"""The web part puts a report job in a queue. The worker takes one job at a time and writes the report."""

import os
from pathlib import Path

REPORTS = Path("reports")


def request_report(queue, report_id):
    queue.put(report_id)


def work(queue, mail):
    key = os.environ["MAIL_API_KEY"]
    while True:
        report_id = queue.get()
        out = REPORTS / f"{report_id}.txt"
        if not out.exists():  # A job that comes a second time does nothing.
            mail.send(key, report_id)
            out.write_text("sent")
