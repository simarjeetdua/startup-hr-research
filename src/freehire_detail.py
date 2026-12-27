"""Fetch full postings for reviewed freehire slugs: python -m src.freehire_detail slug1 slug2 ..."""
import json, os, re, sys
from concurrent.futures import ThreadPoolExecutor, wait
import requests
from bs4 import BeautifulSoup
import config

OUT = config.DATA / "fh_detail"


def get(slug):
    f = OUT / (slug + ".json")
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    r = requests.get("https://freehire.me/api/v1/jobs/" + slug, headers={"User-Agent": "job-research-bot/1.0"}, timeout=(5, 25))
    r.raise_for_status()
    d = r.json()["data"]
    d["text"] = re.sub(r"\s+", " ", BeautifulSoup(d.get("description") or "", "html.parser").get_text(" "))
    f.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return d


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    ex = ThreadPoolExecutor(6)
    futs = {ex.submit(get, s): s for s in sys.argv[1:]}
    done, pending = wait(futs, timeout=50)
    for f in done:
        if f.exception():
            print("FAILED", futs[f], str(f.exception())[:100]); continue
        d = f.result()
        print("##", futs[f], "|", d["title"], "|", d["company"], "|", d["location"], "|", (d["posted_at"] or "")[:10],
              "| closed:", d.get("closed_at"), "|", {k: v for k, v in (d.get("enrichment") or {}).items() if "salary" in k or "exp" in k or "employ" in k},
              "\n  ", d["text"][:1700], "\n")
    print("pending", [futs[f] for f in pending])
    sys.stdout.flush(); os._exit(0)
