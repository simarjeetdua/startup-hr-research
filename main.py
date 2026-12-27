"""Startup HR and job research for Indore (first) and Bangalore (second).

  python main.py            build the workbook from saved evidence, validate it, print the report
  python main.py --refresh  first re-crawl sites and re-check cities (network, several minutes)
"""
import argparse
import json
import logging
import subprocess
import sys

import config
from src.data_cleaner import build
from src.excel_exporter import SHEETS, export, validate


def refresh():
    """Each stage is its own capped, resumable process. Delete data/cache to force a full re-crawl."""
    seeds = {"Indore": ["seeds_indore.txt", "seeds_indore2.txt", "seeds_indore3.txt"], "Bangalore": ["seeds_bangalore.txt", "seeds_bangalore2.txt"]}
    for city in config.CITIES:
        files = [str(config.DATA / f) for f in seeds[city]]
        steps = [["src.crawl_report", city, f] for f in files]
        steps += [["src.city_check", city, str(config.DATA / f"city_{city.lower()}_part{i}.json"), f] for i, f in enumerate(files)]
        for s in steps:
            logging.info("running %s", " ".join(s))
            subprocess.run([sys.executable, "-m", *s], cwd=config.ROOT, timeout=300, check=False)
    subprocess.run([sys.executable, "-m", "src.company_discovery"], cwd=config.ROOT, timeout=300, check=False)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()
    config.LOGS.mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(config.LOGS / "run.log", encoding="utf-8"), logging.StreamHandler(sys.stdout)])
    if args.refresh:
        refresh()
    rows, dropped, undeliverable = build()
    g = {"Indore Companies": [r for r in rows if r["_sheet"] == "main" and r["City"] == "Indore"],
         "Bangalore Companies": [r for r in rows if r["_sheet"] == "main" and r["City"] == "Bangalore"],
         SHEETS[2]: [r for r in rows if r["_sheet"] == "prospective" and r["City"] == "Indore"],
         SHEETS[3]: [r for r in rows if r["_sheet"] == "prospective" and r["City"] == "Bangalore"],
         "Salary Verification": sorted([r for r in rows if r["_sheet"] == "salary"], key=lambda r: r["City"] != "Indore")}
    main_rows, active = g[SHEETS[0]] + g[SHEETS[1]], [r for r in rows if r["_sheet"] in ("main", "salary")]
    count = lambda xs, f: sum(1 for x in xs if f(x))
    is_recruit = lambda r: r["Email category"] in ("HR", "Talent Acquisition", "Careers")
    ok = lambda r: r["Email verification status"].startswith("Verified source")
    mail = lambda r: "@" in r["HR email"]
    sc = lambda r: r["Resume match score"] or 0
    metrics = [("Company websites read successfully", sum(json.loads(f.read_text(encoding="utf-8"))["ok"] for f in config.CACHE.glob("*.json"))),
               ("Total companies researched and listed", len(rows)),
               ("Indore companies found", count(rows, lambda r: r["City"] == "Indore")),
               ("Bangalore companies found", count(rows, lambda r: r["City"] == "Bangalore")),
               ("Confirmed HR/recruitment emails (official site, company domain, mail server OK; mailbox not tested)", count(rows, lambda r: mail(r) and is_recruit(r) and ok(r))),
               ("Confirmed general company emails (same checks)", count(rows, lambda r: mail(r) and not is_recruit(r) and ok(r))),
               ("Unverified emails", count(rows, lambda r: mail(r) and not ok(r))),
               ("Companies with a listed opening relevant to the resume", len(active)),
               ("Jobs with stated pay fully inside Rs 3-15 LPA (Indore)", len(g[SHEETS[0]])),
               ("Jobs with stated pay fully inside Rs 3-15 LPA (Bangalore)", len(g[SHEETS[1]])),
               ("Openings waiting for salary or employer verification", len(g["Salary Verification"])),
               ("Excellent matches (85-100), all openings", count(active, lambda r: sc(r) >= 85)),
               ("Strong matches (70-84), all openings", count(active, lambda r: 70 <= sc(r) < 85)),
               ("Moderate matches (50-69), all openings", count(active, lambda r: 50 <= sc(r) < 70)),
               ("Prospective companies without a verified matching opening", count(rows, lambda r: r["_sheet"] == "prospective"))]
    metrics += [("Companies with no careers page or recruitment contact (All Companies sheet only)", len(dropped)),
                ("Companies with any usable email in the HR email column", count(rows, mail))]
    notes = ["All Companies lists every company once, with its best public email. The other sheets split most of the same companies by city and hiring status.",
             "'Other public company email' is a sales or support inbox, shown only when no HR or general address is published. Do not send job applications there.",
             "Sheets 1-2 hold only openings whose pay is stated by a source and sits fully inside Rs 3-15 LPA, with a resume score of 50 or more.",
             "Salary Verification holds listed openings whose pay is undisclosed, only partly in range, or whose employer could not be fully verified. None of these is claimed to meet Rs 3-15 LPA.",
             "Prospective sheets hold companies whose own website shows the city and gives a careers page or recruitment email. They are not claimed to be hiring.",
             "No email was guessed. 'Verified source' means the address is on the official site, uses the company domain and the domain accepts mail. No test message was sent.",
             "Scores compare skills named in the posting with skills named in the resume. A missing work-experience requirement lowers the score. See README.md.",
             "Date 'Unknown' means the source does not show a publishing date. Open the job link before applying, since postings can close at any time."]
    export(rows, g, metrics, notes)
    problems = validate()
    print("\n== Research Summary ==")
    for k, v in metrics:
        print(f"{v:>5}  {k}")
    print("\n== Top 15 by resume match ==")
    for r in sorted(active, key=lambda r: -sc(r))[:15]:
        print(f"{sc(r):>4}  {r['City']:<10}{r['Company name']:<30}{r['Relevant job title'][:44]:<46}{r['Salary range (LPA)'][:36]}")
    print("\nLeft out, no public recruitment contact:", ", ".join(dropped))
    print("Published addresses rejected, domain has no mail server:", ", ".join(undeliverable) or "none")
    print("Workbook checks:", "all passed" if not problems else problems)
    logging.info("saved %s (%d companies, %d problems)", config.WORKBOOK.name, len(rows), len(problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
