"""Fetch official job pages/feeds and save status + full text: python -m src.verify_jobs data/job_urls.txt"""
import json, os, re, sys
from concurrent.futures import ThreadPoolExecutor, wait
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup
import config
from src.job_discovery import strip
H = {"User-Agent": config.USER_AGENT}
CLOSED = re.compile(r"no longer (available|accepting|open)|position (has been|is) (filled|closed)|job (has )?expired|not found|page not found", re.I)
def get(u):
    try:
        m = re.match(r"https://apply\.workable\.com/([^/]+)/j/(\w+)", u)
        if m:
            r = requests.get(f"https://apply.workable.com/api/v1/widget/accounts/{m[1]}?details=true", headers=H, timeout=(5, 12))
            j = next((x for x in r.json().get("jobs", []) if x["shortcode"] == m[2]), None)
            return dict(url=u, status=200 if j else 404, date=(j or {}).get("published_on", ""), text=strip((j or {}).get("description")), title=(j or {}).get("title", ""))
        m = re.match(r"https://jobs\.lever\.co/([^/]+)/([\w-]+)", u)
        if m:
            r = requests.get(f"https://api.lever.co/v0/postings/{m[1]}/{m[2]}", headers=H, timeout=(5, 12))
            if not r.ok: return dict(url=u, status=r.status_code, date="", text="", title="")
            j = r.json(); import datetime
            return dict(url=u, status=200, title=j["text"], date=datetime.datetime.fromtimestamp(j["createdAt"]/1000).date().isoformat(),
                        text=strip(j.get("descriptionPlain", "") + " " + " ".join(x["text"] + " " + x["content"] for x in j.get("lists", [])) + " " + (j.get("additionalPlain") or "")) + " SALARY " + json.dumps(j.get("salaryRange")))
        r = requests.get(u, headers=H, timeout=(5, 12)); b = BeautifulSoup(r.text, "html.parser")
        date, ld = "", ""
        for s in b.find_all("script", type="application/ld+json"):
            if "JobPosting" in (s.string or ""):
                d = re.search(r'"datePosted"\s*:\s*"([^"]{10})', s.string); date = d[1] if d else ""
                bs = re.search(r'"baseSalary"\s*:\s*\{.*?\}\s*\}', s.string, re.S); ld = (" SALARY " + bs[0]) if bs else ""
                dd = re.search(r'"description"\s*:\s*"((?:[^"\\]|\\.)*)"', s.string); ld += " " + strip(json.loads('"' + dd[1] + '"', strict=False)) if dd else ""
        title = b.title.get_text(strip=True) if b.title else ""
        [x.decompose() for x in b(["script", "style", "nav"])]
        t = re.sub(r"\s+", " ", b.get_text(" ", strip=True)) + ld
        return dict(url=u, status="closed?" if r.ok and CLOSED.search(t[:1500]) else r.status_code, date=date, text=t, title=title)
    except Exception as e: return dict(url=u, status=type(e).__name__, date="", text="", title="")
def run(urls, cap=55):
    ex = ThreadPoolExecutor(16); fs = {ex.submit(get, u): u for u in dict.fromkeys(urls)}
    done, left = wait(fs, timeout=cap); ex.shutdown(wait=False, cancel_futures=True)
    return [f.result() for f in done] + [dict(url=fs[f], status="timeout", date="", text="", title="") for f in left]
if __name__ == "__main__":
    f = config.DATA / "job_pages.json"; old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    for r in run([l.strip() for l in open(sys.argv[1], encoding="utf-8") if l.startswith("http")]): old[r["url"]] = r
    f.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")
    for l in open(sys.argv[1], encoding="utf-8"):
        if not l.startswith("http"): continue
        r = old[l.strip()]; t = r["text"]
        ev = [t[max(0, m.start()-70):m.end()+90] for m in re.finditer(r"₹|\bLPA\b|\bINR\b|lakh|stipend|salary|CTC|(?<!\d)\d\s*(?:-|–|to|\+)\s*\d?\s*(?:years|yrs)|2027|fresher", t, re.I)]
        print("##", r["url"][:110], "|", r["status"], "|", r["date"], "|", r["title"][:80], "|", len(t))
        for e in ev[:5]: print("   ~", e)
    sys.stdout.flush(); os._exit(0)
