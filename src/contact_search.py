"""Second pass for companies with no usable email: read more of their own public pages.

  python -m src.contact_search      resumable; saves data/contact_pages.json {website: [{url, emails}]}
"""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, wait
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

import config
from src.data_cleaner import _site, build
from src.email_extractor import extract_emails
from src.website_scraper import _robots, host_of

OUT = config.DATA / "contact_pages.json"
HINT = re.compile(r"contact|reach|career|job|hiring|join|life-at|culture|team|privacy|terms|legal|imprint|support|fraud|office", re.I)
GUESS = ["/contact", "/contact-us", "/privacy-policy", "/privacy", "/terms", "/about-us", "/life", "/jobs"]
MAX_PAGES = 10


def search(url, deadline):
    s = requests.Session()
    s.headers["User-Agent"] = config.USER_AGENT
    rp = _robots(s, url)
    read = {p["url"].rstrip("/") for p in _site(url)["pages"]}
    queue, seen, pages, home = [url], set(), [], None
    while queue and len(seen) < MAX_PAGES:
        if time.time() > deadline:
            return None                                  # unfinished, so the next run retries it
        page = queue.pop(0)
        if page.rstrip("/") in seen or not rp.can_fetch(config.USER_AGENT, page):
            continue
        seen.add(page.rstrip("/"))
        try:
            r = s.get(page, timeout=config.TIMEOUT)
        except requests.RequestException:
            continue
        if not r.ok or "html" not in r.headers.get("content-type", ""):
            continue
        soup = BeautifulSoup(r.text, "html.parser")
        found = extract_emails(soup)
        if found:
            pages.append({"url": r.url, "emails": found})
        if home is None:
            home = host_of(r.url)
            links = [urljoin(r.url, a["href"]).split("#")[0] for a in soup.find_all("a", href=True)
                     if HINT.search(a["href"] + " " + a.get_text(" ", strip=True))]
            links = [u for u in dict.fromkeys(links) if u.startswith("http") and host_of(u) == home and u.rstrip("/") not in read]
            links.sort(key=lambda u: 0 if re.search("contact|reach", u, re.I) else 1 if re.search("privacy|terms|legal", u, re.I) else 2)
            queue += links[:6] + [urljoin(r.url, g) for g in GUESS]
        time.sleep(config.HOST_DELAY)
    return pages


def main():
    done = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    sites = [r["Website"] for r in build()[0] if r["HR email"] == "Not Found" or r["_sheet"] == "no contact"]
    todo = [u for u in sites if u not in done and _site(u)["ok"]]
    deadline = time.time() + config.TIME_BUDGET
    ex = ThreadPoolExecutor(12)
    jobs = {ex.submit(search, u, deadline): u for u in todo}
    finished, _ = wait(jobs, timeout=config.TIME_BUDGET + 5)
    for f in finished:
        if not f.exception() and f.result() is not None:
            done[jobs[f]] = f.result()
    OUT.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"searched {sum(u in done for u in todo)}/{len(todo)} sites; re-run to resume", flush=True)
    ex.shutdown(wait=False, cancel_futures=True)
    sys.stdout.flush()
    __import__("os")._exit(0)


if __name__ == "__main__":
    main()
