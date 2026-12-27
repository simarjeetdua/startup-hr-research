"""Company stage: load city-verified companies and enrich them from their own homepages.
python -m src.company_discovery   -> data/enrich.json (description + LinkedIn URL published on the site)"""
import glob
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor, wait
import requests
from bs4 import BeautifulSoup
import config
from src.website_scraper import host_of

LINKEDIN = re.compile(r"https?://(?:[a-z]{2,3}\.)?linkedin\.com/(?:company|school|showcase)/([^/?#\"'\s]+)", re.I)


def verified():
    """[(city, name, url, evidence_url, evidence_text)] for companies whose own site shows the city."""
    rows = []
    for city in config.CITIES:
        for f in sorted(glob.glob(str(config.DATA / f"city_{city.lower()}*.json"))):
            rows += [(city, *r) for r in json.load(open(f, encoding="utf-8"))]
    return rows


def crawled_ok(url):
    f = config.CACHE / (re.sub(r"\W+", "_", host_of(url)) + ".json")
    return f.exists() and json.loads(f.read_text(encoding="utf-8"))["ok"]


def enrich(url):
    r = requests.get(url, headers={"User-Agent": config.USER_AGENT}, timeout=(5, 12))
    s = BeautifulSoup(r.content, "html.parser")
    meta = s.find("meta", attrs={"name": re.compile("^description$", re.I)}) or s.find("meta", property="og:description")
    m = LINKEDIN.search(str(s))
    return {"description": re.sub(r"\s+", " ", (meta or {}).get("content", "") or "").strip()[:400],
            "title": s.title.get_text(strip=True)[:150] if s.title else "",
            "linkedin": "https://www.linkedin.com/company/" + m.group(1) if m else ""}


def main():
    """Resumable: each run fetches only homepages not yet in data/enrich.json, for about 45 seconds."""
    path = config.DATA / "enrich.json"
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    seeds = [l.strip().split("|")[1] for f in ("seeds_leads.txt", "seeds_jobs.txt")
             for l in open(config.DATA / f, encoding="utf-8") if "|" in l]
    urls = {u for u in {r[2] for r in verified()} | set(seeds) if crawled_ok(u)}   # skips robots.txt refusals
    todo = sorted(urls - set(out))
    ex = ThreadPoolExecutor(8)
    futs = {ex.submit(enrich, u): u for u in todo}
    done, left = wait(futs, timeout=45)
    failed = [futs[f] for f in done if f.exception()]
    out.update({futs[f]: f.result() for f in done if not f.exception()})
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"have {len(out)}/{len(urls)}; failed {len(failed)}; not reached {len(left)}", failed[:20], flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
