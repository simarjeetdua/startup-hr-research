"""Polite, resumable crawler for official company websites.

Different hosts run in parallel; each host gets one request at a time, robots.txt
is honoured, and each finished site is cached so a re-run only does what is left.
"""
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, wait
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

import config
from src.email_extractor import extract_emails

LINK_HINT = re.compile(r"career|job|hiring|join|work-with|vacanc|opening|contact|about", re.I)
FALLBACK_PATHS = ["/careers", "/career", "/contact-us", "/contact"]


def host_of(url):
    return urlparse(url).netloc.lower().removeprefix("www.")


def _robots(session, base):
    rp = RobotFileParser()
    try:
        r = session.get(urljoin(base, "/robots.txt"), timeout=config.TIMEOUT)
        if r.status_code in (401, 403):
            rp.disallow_all = True
        elif r.ok and "html" not in r.headers.get("content-type", ""):
            rp.parse(r.text.splitlines())
        else:
            rp.allow_all = True
    except requests.RequestException:
        rp.allow_all = True
    return rp


def crawl_site(url, deadline):
    """Return {url, ok, error, complete, pages:[{url,title,text,emails}]}."""
    out = {"url": url, "ok": False, "error": "", "complete": False, "pages": []}
    s = requests.Session()
    s.headers["User-Agent"] = config.USER_AGENT
    rp = _robots(s, url)
    queue, seen = [url], set()
    while queue and len(seen) < config.MAX_PAGES_PER_SITE:
        if time.time() > deadline:
            return out
        page = queue.pop(0)
        if page in seen:
            continue
        seen.add(page)
        if not rp.can_fetch(config.USER_AGENT, page):
            out["error"] = out["error"] or "blocked by robots.txt"
            continue
        try:
            r = s.get(page, timeout=config.TIMEOUT)
        except requests.RequestException as exc:
            out["error"] = out["error"] or type(exc).__name__
            if len(seen) == 1:
                break
            continue
        if not r.ok or "html" not in r.headers.get("content-type", ""):
            out["error"] = out["error"] or f"HTTP {r.status_code}"
            if len(seen) == 1:
                break
            continue
        soup = BeautifulSoup(r.text, "html.parser")
        found = extract_emails(soup)
        first = not out["pages"]
        links = [urljoin(r.url, a["href"]).split("#")[0] for a in soup.find_all("a", href=True)
                 if LINK_HINT.search(a["href"] + " " + a.get_text(" ", strip=True))]
        for t in soup(["script", "style", "noscript"]):
            t.decompose()
        out["pages"].append({"url": r.url, "title": soup.title.get_text(strip=True) if soup.title else "",
                             "text": soup.get_text(" ", strip=True)[:20000], "emails": found})
        out["ok"] = True
        if first:
            home = host_of(r.url)
            same = list(dict.fromkeys(u for u in links if host_of(u) == home and u.startswith("http")))
            same.sort(key=lambda u: 0 if re.search(r"career|job|hiring|join", u, re.I)
                      else 1 if "contact" in u.lower() else 2)
            queue += same or [urljoin(r.url, p) for p in FALLBACK_PATHS]
        time.sleep(config.HOST_DELAY)
    out["complete"] = True
    return out


def crawl_many(urls):
    config.CACHE.mkdir(parents=True, exist_ok=True)
    todo = {}
    for u in urls:
        f = config.CACHE / (re.sub(r"\W+", "_", host_of(u)) + ".json")
        if not f.exists():
            todo[u] = f
    deadline = time.time() + config.TIME_BUDGET

    def job(item):
        u, f = item
        if time.time() > deadline:
            return False
        res = crawl_site(u, deadline)
        if res["complete"]:
            f.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
        return res["complete"]

    # Slow servers can trickle bytes past the read timeout, so stop waiting at a hard cap.
    # Unfinished sites are simply not cached and are picked up by the next run.
    ex = ThreadPoolExecutor(config.WORKERS)
    futures = [ex.submit(job, i) for i in todo.items()]
    finished, _ = wait(futures, timeout=config.TIME_BUDGET + 5)
    ex.shutdown(wait=False, cancel_futures=True)
    done = sum(1 for f in finished if not f.cancelled() and not f.exception() and f.result())
    print(f"crawled {done}/{len(todo)} pending sites; {len(todo) - done} left (re-run to resume)")
    return len(todo) - done
