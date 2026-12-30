"""The order in which the owner must merge the open PRs: a card comes below the cards of the PRs that it needs, and says which to merge first."""

import re
from functools import partial

from plan_md import parse_plan
from pr_body import marked

LINE = re.compile(r"(?:- )?Merge after: #([0-9]+)(?!\w)")


def url_of(pr):
    return pr["url"].lower()


def stacked_and_named(prs, default):
    """{url: URLs} of one GitHub repo, from the base branch and from the text of each PR. default() is called only when a base is the branch of a PR."""
    heads, numbers = {}, {str(p["number"]): url_of(p) for p in prs}
    for p in prs:
        if not p.get("isCrossRepository", True):
            heads.setdefault(p["headRefName"], []).append(url_of(p))
    out = {}
    for p in prs:
        base = p.get("baseRefName")
        need = set(heads[base]) if base in heads and base != default() else set()
        need |= {numbers[m[1].lstrip("0")] for line, kind in marked(p["body"]) if kind == "text" and (m := LINE.match(line)) and m[1].lstrip("0") in numbers}
        out[url_of(p)] = need
    return out


def planned(items, plan):
    """{url: URLs} from the plan. items: {url: its item}. An item with no open PR passes on what it depends on."""
    deps = {i["id"]: i["deps"] for c in parse_plan(plan) for i in c["items"]}
    prs = {}
    for url, tid in items.items():
        prs.setdefault(tid, set()).add(url)
    out = {}
    for url, tid in items.items():
        need, seen, todo = set(), {tid}, list(deps.get(tid, []))
        while todo:
            if (dep := todo.pop()) not in seen:
                seen.add(dep)
                if dep in prs:
                    need |= prs[dep]
                else:
                    todo += deps.get(dep, [])
        out[url] = need
    return out


def reach(url, edges):
    """Each PR that must be merged before this one, directly or through others."""
    seen, todo = set(), list(edges.get(url, ()))
    while todo:
        if (next_ := todo.pop()) not in seen:
            seen.add(next_)
            todo += edges.get(next_, ())
    return seen


def sort(cards, before):
    """Stable: only a card that must wait moves down. In a circle, the card that was first stays first."""
    left, out = list(cards), []
    while left:
        here = {c["url"].lower() for c in left if c["pr"]}
        # Each PR that it still waits for also waits for it: it waits for nothing, or only for its own circle.
        card = next(c for c in left if not c["pr"] or all(c["url"].lower() in before[p] for p in before.get(c["url"].lower(), set()) & here if p != c["url"].lower()))
        left.remove(card)
        out.append(card)
    return out


def prepare(looks, repos, item_branch, default_branch):
    """Find PR dependencies before conflict corrections change the cards."""
    lists = [repo.prs or [] for repo in repos]  # one read: another thread can give a repo a new list at each moment
    prs = {url_of(p): (repo, p) for repo, found in zip(repos, lists) for p in found}
    claimed = {c["url"].lower() for look in looks for c in look["cards"] if c["pr"]}
    edges = {url: set() for url in prs}
    for look, repo, found in zip(looks, repos, lists):
        for url, need in stacked_and_named(found, partial(default_branch, repo)).items():
            edges[url] |= need
        if not look["plan"]:
            continue
        items = {url_of(p): f"T-{m[1]}" for p in found if url_of(p) not in claimed and not p.get("isCrossRepository", True) and (m := item_branch.match(p["headRefName"])) and m[1]}
        items |= {c["url"].lower(): c["item"] for c in look["cards"] if c["pr"] and c["url"].lower() in prs}
        if len(items) > 1:
            for url, need in planned(items, repo.plan()).items():
                edges[url] |= need
    before = {url: reach(url, edges) for url in prs}
    return prs, edges, before


def apply(looks, prepared):
    """Sort the final cards and add the PRs to merge first. A card of a PR that prepare() did not see has no order."""
    prs, edges, before = prepared
    for look in looks:
        look["cards"] = sort(look["cards"], before)
        for c in look["cards"]:
            url = c["url"].lower()
            direct = edges.get(url, set()) - {url} if c["pr"] else set()
            # The nearest ones: not a PR that another one of them needs already.
            near = [p for p in direct if not any(p in before[q] and q not in before[p] for q in direct - {p})]
            if near:
                near.sort(key=lambda p: (prs[p][0].name, prs[p][1]["number"]))
                c["first"] = [{"label": f"{'' if prs[p][0].github == prs[url][0].github else prs[p][0].name + ' '}#{prs[p][1]['number']}", "url": prs[p][1]["url"]} for p in near]
                c["order"] = f"Merge {' and '.join(x['label'] for x in c['first'])} first"
    return looks
