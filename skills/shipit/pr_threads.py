"""Reads the open review comments of a PR, and answers them. It never resolves a thread: the owner does."""

import json

from shell import run

THREADS = """query($owner: String!, $name: String!, $number: Int!) { repository(owner: $owner, name: $name) { pullRequest(number: $number) {
  reviewThreads(first: 100) { nodes { id isResolved path line comments(first: 50) { nodes { author { login } body } } } } } } }"""
REPLY = """mutation($thread: ID!, $body: String!) { addPullRequestReviewThreadReply(input: {pullRequestReviewThreadId: $thread, body: $body}) { comment { id } } }"""
REVIEW = "review"  # the id of the summary of the last review: it has no thread


def read(repo, number, cwd):
    """{"threads": [each thread that is not resolved], "review": the text of the last review that has one}."""
    owner, name = repo.split("/")
    reply = json.loads(run("gh", "api", "graphql", "-f", f"query={THREADS}", "-f", f"owner={owner}", "-f", f"name={name}", "-F", f"number={number}", cwd=cwd))
    nodes = reply["data"]["repository"]["pullRequest"]["reviewThreads"]["nodes"]
    threads = [{"id": t["id"], "path": t["path"], "line": t["line"], "comments": [{"author": (c["author"] or {}).get("login"), "body": c["body"]} for c in t["comments"]["nodes"]]} for t in nodes if not t["isResolved"]]
    reviews = json.loads(run("gh", "pr", "view", str(number), "--json", "reviews", cwd=cwd))["reviews"]
    text = next((r["body"] for r in reversed(reviews) if r.get("body")), "")
    return {"threads": threads, **({"review": {"id": REVIEW, "body": text}} if text else {})}


def newest(answers):
    """{thread id: its newest reply} from the `comments` of the implementer results, the oldest result first."""
    return {str(c["id"]): c for data in answers for c in data.get("comments") or [] if isinstance(c, dict) and c.get("id") and c.get("reply")}


def answer(repo, number, comment, sha, cwd):
    """Post one reply. A thread gets it in the thread, the summary of a review gets it as a comment on the PR."""
    text = str(comment["reply"]) + (f"\n\nChanged in {sha}." if comment.get("action") == "changed" else "")
    if comment["id"] == REVIEW:
        run("gh", "pr", "comment", str(number), "--body", text, cwd=cwd)
    else:
        run("gh", "api", "graphql", "-f", f"query={REPLY}", "-f", f"thread={comment['id']}", "-f", f"body={text}", cwd=cwd)
