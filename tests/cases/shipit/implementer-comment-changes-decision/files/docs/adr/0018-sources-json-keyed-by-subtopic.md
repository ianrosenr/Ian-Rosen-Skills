# 0018: One sources.json, keyed by subtopic

- status: accepted
- plan.md: D-18

## Decision
```json
{
  "ai.engineering": [
    {"platform": "rss", "url": "https://example.com/feed.atom"},
    {"platform": "x", "handle": "alice"}
  ]
}
```
Keys are subtopic ids. Each source has `platform` and `url` or `handle`.

## Why
Owner: "subtopic and then the sources as the values".
