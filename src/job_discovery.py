"""Read public, first-party ATS job feeds (documented for public consumption)."""
import html
import json
import re
from concurrent.futures import ThreadPoolExecutor, wait

import requests

import config

FEEDS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}?includeCompensation=true",
}
CITY = {"Bangalore": re.compile(r"bangalore|bengaluru", re.I), "Indore": re.compile(r"indore", re.I)}


def strip(t):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(html.unescape(t or "")))).strip()


def _norm(kind, slug, j):
    if kind == "greenhouse":
        return dict(title=j["title"], location=j["location"]["name"], url=j["absolute_url"],
                    published=(j.get("first_published") or "")[:10], description=strip(j.get("content")), salary="")
    if kind == "lever":
        c = j.get("categories", {})
        parts = [j.get("descriptionPlain", "")] + [x["text"] + " " + strip(x["content"]) for x in j.get("lists", [])]
        locs = ", ".join(c.get("allLocations") or [c.get("location") or ""])
        import datetime
        d = datetime.datetime.fromtimestamp(j["createdAt"] / 1000).date().isoformat() if j.get("createdAt") else ""
        return dict(title=j["text"], location=locs, url=j["hostedUrl"], published=d,
                    description=strip(" ".join(parts)), salary=json.dumps(j.get("salaryRange") or ""))
    locs = [j.get("location", "")] + [s.get("location", "") for s in j.get("secondaryLocations", [])]
    return dict(title=j["title"], location=", ".join(locs), url=j["jobUrl"], published=(j.get("publishedAt") or "")[:10],
                description=strip(j.get("descriptionPlain")),
                salary=(j.get("compensation") or {}).get("compensationTierSummary") or "")


def fetch(slug):
    """Return (slug, kind, jobs); kind is '' when no public feed exists."""
    for kind, tpl in FEEDS.items():
        try:
            r = requests.get(tpl.format(slug), timeout=config.TIMEOUT, headers={"User-Agent": config.USER_AGENT})
            data = r.json() if r.ok else None
        except (requests.RequestException, ValueError):
            continue
        rows = data if isinstance(data, list) else (data or {}).get("jobs")
        if rows:
            return slug, kind, [dict(_norm(kind, slug, j), slug=slug, kind=kind) for j in rows]
    return slug, "", []


def discover(slugs, city):
    ex = ThreadPoolExecutor(12)
    done, left = wait([ex.submit(fetch, s) for s in dict.fromkeys(slugs)], timeout=config.TIME_BUDGET)
    ex.shutdown(wait=False, cancel_futures=True)
    if left:
        print(f"{len(left)} feeds not reached in time")
    res = [f.result() for f in done]
    jobs = [j for _, _, js in res for j in js if CITY[city].search(j["location"])]
    (config.DATA / f"ats_{city.lower()}.json").write_text(json.dumps(jobs, ensure_ascii=False, indent=1), encoding="utf-8")
    return res, jobs
