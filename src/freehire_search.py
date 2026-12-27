"""Search freehire.me through its documented public API (personal, non-commercial use).
Usage: python -m src.freehire_search CITY OUTFILE query1 query2 ..."""
import json, os, re, sys
from concurrent.futures import ThreadPoolExecutor, wait
import requests
from bs4 import BeautifulSoup

API = "https://freehire.me/api/v1/jobs/search"
KEEP = ("public_slug", "source", "title", "company", "location", "description", "cities",
        "skills", "posted_at", "closed_at", "enrichment", "apply_url", "url")


def query(city, q):
    r = requests.get(API, params={"q": q, "cities": city, "limit": 50, "open_within_days": 90},
                     headers={"User-Agent": "job-research-bot/1.0"}, timeout=(5, 30))
    r.raise_for_status()
    j = r.json()
    if j["meta"].get("ignored_params") or j["meta"].get("ignored_values"):
        print("ignored:", j["meta"], flush=True)
    return j


if __name__ == "__main__":
    city, out, qs = sys.argv[1], sys.argv[2], sys.argv[3:]
    jobs = {}
    ex = ThreadPoolExecutor(3)
    futs = {ex.submit(query, city, q): q for q in qs}
    done, pending = wait(futs, timeout=50)
    for f in done:
        try:
            j = f.result()
            print(futs[f], j["meta"].get("total"), len(j["data"]))
            for x in j["data"]:
                d = {k: x.get(k) for k in KEEP}
                d["description"] = re.sub(r"\s+", " ", BeautifulSoup(d["description"] or "", "html.parser").get_text(" "))
                jobs[d["public_slug"]] = d
        except Exception as e:
            print(futs[f], type(e).__name__, str(e)[:120])
    print("pending:", [futs[f] for f in pending], "jobs:", len(jobs))
    json.dump(jobs, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    sys.stdout.flush()
    os._exit(0)
