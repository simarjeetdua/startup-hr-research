"""Confirm a company's city from the text of its own home/contact/about/careers pages.
python -m src.city_check CITY OUTFILE seedfile...   (split seed files to run in parts)"""
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, wait

import requests
from bs4 import BeautifulSoup

import config
from src.website_scraper import host_of

PAT = {"Indore": r"indore", "Bangalore": r"bangalore|bengaluru"}


def cache_file(url):
    return config.CACHE / (re.sub(r"\W+", "_", host_of(url)) + ".json")


def check(city, line, deadline):
    """Return (name, url, evidence_url, evidence_text) or None."""
    name, url = line.strip().split("|")[:2]
    rx = re.compile(r".{0,70}(?:%s).{0,40}" % PAT[city], re.I)
    f = cache_file(url)
    if not f.exists():
        return None
    site = json.loads(f.read_text(encoding="utf-8"))
    if not site["ok"]:
        return None
    for p in site["pages"]:
        m = rx.search(p["text"])
        if m:
            return name, url, p["url"], m.group(0)
    for p in site["pages"][:3]:           # cached text is trimmed, so re-read the full page
        if time.time() > deadline:
            return None
        try:
            r = requests.get(p["url"], headers={"User-Agent": config.USER_AGENT}, timeout=(4, 8))
        except requests.RequestException:
            continue
        soup = BeautifulSoup(r.text, "html.parser")
        for x in soup(["script", "style"]):
            x.decompose()
        m = rx.search(soup.get_text(" ", strip=True))
        if m:
            return name, url, p["url"], m.group(0)
        time.sleep(config.HOST_DELAY)
    return None


def main():
    city, out, files = sys.argv[1], sys.argv[2], sys.argv[3:]
    lines = [l for f in files for l in open(f, encoding="utf-8") if "|" in l]
    deadline = time.time() + 40
    ex = ThreadPoolExecutor(8)
    futs = [ex.submit(check, city, l, deadline) for l in lines]
    done, left = wait(futs, timeout=48)
    res = [f.result() for f in done if not f.exception() and f.result()]
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    print(f"{city}: verified {len(res)}/{len(lines)}, unfinished {len(left)}", [r[0] for r in res], flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
