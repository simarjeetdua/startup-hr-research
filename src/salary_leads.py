"""List salary-stated, early-career leads from data/fh/*.json for review (never auto-accepts them)."""
import glob, json, re

CITY = {"Indore": r"indore", "Bangalore": r"bangalore|bengaluru"}
BAD = re.compile(r"senior|\bsr\b|lead|manager|architect|principal|staff|sales|\.net|php|flutter|android|\bios\b|director|head|"
                 r"unpaid|teacher|trainer|marketing|recruit|\bhr\b|civil|mechanic|account|bpo|voice|seo|graphic|wordpress|"
                 r"support|data entry|secretary|risk|qa |test", re.I)
RANGE = re.compile(r"Salary:\s*(?:Up to )?([\d.,KLl ]+)\s*(a|per) (month|year)")


def load():
    jobs = {}
    for f in glob.glob("data/fh/*.json"):
        jobs.update(json.load(open(f, encoding="utf-8")))
    return jobs


def annual_lpa(e):
    """(low, high) in LPA from structured fields, or None. No currency guess: INR only."""
    lo, hi = e.get("salary_min"), e.get("salary_max")
    if not (lo or hi) or e.get("salary_currency", "INR") != "INR":
        return None
    lo, hi = lo or hi, hi or lo
    period = e.get("salary_period") or ("month" if hi < 100000 else "year")
    k = {"month": 12, "year": 1}.get(period)
    return (round(lo * k / 1e5, 2), round(hi * k / 1e5, 2)) if k else None


if __name__ == "__main__":
    for city, pat in CITY.items():
        print("==", city)
        for slug, x in load().items():
            loc = (x["location"] or "") + " " + " ".join(x["cities"] or [])
            e = x["enrichment"] or {}
            if not re.search(pat, loc, re.I) or BAD.search(x["title"]) or (e.get("experience_years_min") or 0) > 2:
                continue
            pay, m = annual_lpa(e), RANGE.search(x["description"])
            if pay or m:
                print(slug, "|", x["source"], "|", x["title"][:55], "|", x["company"], "|", (x["posted_at"] or "")[:10],
                      "|", e.get("experience_years_min"), "|", pay, "|", m and m.group(0)[:50])
