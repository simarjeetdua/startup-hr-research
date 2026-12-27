"""Turn verified evidence into clean, de-duplicated rows, and decide which sheet each company belongs on."""
import json
import re
from datetime import date

import config
from src.city_check import cache_file
from src.company_discovery import verified
from src.email_extractor import categorize
from src.email_validator import mx_map, status
from src.resume_matcher import band, score
from src.resume_parser import TAXONOMY, resume_skills
from src.website_scraper import host_of

COLUMNS = ["Company name", "City", "Website", "LinkedIn company URL", "Startup/company category", "Description",
           "Relevant technical domain", "HR email", "Email category", "Email verification status", "Email source URL",
           "Careers page URL", "Relevant job title", "Job description/summary", "Required skills",
           "Experience requirement", "Salary range (LPA)", "Employment type", "Paid/unpaid status",
           "Job application URL", "Date published", "Date researched", "Resume match score", "Reason resume matches"]
NF = "Not Found"
OTHER = "Other public company email (not for job applications)"
ALL_COLUMNS = ["Company name", "City", "HR email", "Email category", "Email verification status", OTHER, "Hiring status",
               "Relevant job title", "Salary range (LPA)", "Resume match score", "Job application URL", "Careers page URL",
               "Website", "LinkedIn company URL", "Startup/company category", "Relevant technical domain", "Email source URL"]
HIRING = {"main": "Opening with confirmed pay in Rs 3-15 LPA", "salary": "Opening listed - check pay or employer",
          "prospective": "No verified matching opening", "no contact": "No matching opening or careers contact found"}
OFFICE = re.compile(r"^(sales|support|help|care|marketing|partners?|partnerships|ask|press|chat|feedback|admin|growth|techsupport|cloudsupport|speechsupport|contact\.\w+)$")
UNRELATED = re.compile(r"@(lifecell\.in|.*\.gov\.\w+|.*\.us)$")      # third parties named on legal pages

RENAME = json.loads((config.DATA / "company_fixes.json").read_text(encoding="utf-8"))
# Only role addresses are ever used. Named people are skipped for privacy.
GENERIC = re.compile(r"^(info|hello|contact|contactus|contact\.in|mail|connect|enquiry|inquiry|talk|reach|inbox|ops|askus|contact-?us)$")
RECRUIT = re.compile(r"^(hr|hrd|hr\.\w+|career|careers|jobs?|resume|cv|work|joinus|join|talent|ta|ta-team|recruit|recruitment|hiring|campus\.hiring|hrlogicalsofttech)$")
RANK = {"HR": 0, "Talent Acquisition": 1, "Careers": 2, "General": 3}
BAD_CAREERS = re.compile(r"blog|news|/hub/ai|features/hiring|career-roadmap|industry-expertise|/products/|/tool/|find_job|job-?seekers|/capabilities/", re.I)

CATEGORY = [("AI / GenAI startup", r"\bai agents?|agentic|genai|generative|voice ai|\bllm|conversational ai|ai platform|ai-native|ai company"),
            ("Fintech", r"payment|lending|loan|credit|bank|invest|mutual fund|wealth|insur|kyc|accounting|account aggregator"),
            ("HealthTech", r"health|cardiac|cancer|medical|clinical"),
            ("SaaS / product", r"\bsaas\b|platform|software for|suite|\bcrm\b|all-in-one"),
            ("IT services / software development", r"develop(ment|er)|software|engineering|consult|it solutions|digital transformation|technolog")]
DOMAIN = [("AI/LLM", r"\bai\b|\bllm|machine learning|genai"), ("Web/Full stack", r"\bweb|react|node|mern|full.?stack"),
          ("Mobile", r"mobile|flutter|\bapps?\b"), ("Cloud/DevOps", r"cloud|devops|\baws\b"), ("Data", r"data (engineer|science|platform|analytics)|analytics"),
          ("Backend/API", r"\bapis?\b|backend|payment"), ("Security", r"security|pentest|threat")]


def _load(name):
    return json.loads((config.DATA / name).read_text(encoding="utf-8"))


def _site(url):
    f = cache_file(url) if url else None
    return json.loads(f.read_text(encoding="utf-8")) if f and f.exists() else {"ok": False, "pages": []}


def email_candidates(site, website):
    """Publicly listed role addresses, best first: [(email, category, source_url)]."""
    found = []
    host = host_of(website)
    extra = _load("contact_pages.json").get(website, []) if (config.DATA / "contact_pages.json").exists() else []
    for p in site["pages"] + extra:
        for e in p["emails"]:
            local, dom = e.split("@")
            if (RECRUIT.match(local) or GENERIC.match(local)) and not UNRELATED.search(e):
                cat = categorize(e) if RECRUIT.match(local) else "General"
                own = dom == host or host.endswith("." + dom) or dom.split(".")[0] == host.split(".")[-2]
                found.append((RANK[cat], not own, e, cat, p["url"]))
    return [f[2:] for f in sorted(found)]


def official_hosts(website, source):
    """(site host, source host). A page the crawler reached from the official site after a redirect or
    rebrand (infobeans.com -> infobeans.ai) is still the official site; a job-board page is not."""
    src = host_of(source)
    if website == NF or src == "freehire.me":
        return (host_of(website) if website != NF else ""), src
    return src, src


def other_email(website):
    """A published sales/support style inbox on the company's own domain, used only when nothing better exists."""
    if not website:
        return NF
    stem = host_of(website).split(".")[-2]
    extra = _load("contact_pages.json").get(website, [])
    found = [e for p in _site(website)["pages"] + extra for e in p["emails"]
             if OFFICE.match(e.split("@")[0]) and stem in e.split("@")[1]]
    return found[0] if found else NF


def pick_careers(site):
    urls = [p["url"] for p in site["pages"] if re.search(r"career|job|hiring|join|opening|vacanc", p["url"], re.I) and not BAD_CAREERS.search(p["url"])]
    return min(urls, key=len) if urls else ""


def classify(text, rules, many=False):
    hits = [name for name, rx in rules if re.search(rx, text, re.I)]
    return (", ".join(hits[:4]) if many else hits[0]) if hits else ("Software / technology")


def job_text(key):
    for name in ("job_pages.json",):
        d = _load(name)
        if key in d and d[key].get("text"):
            return d[key]["text"]
    for name in ("ats_bangalore.json", "ats_extra.json"):
        for x in _load(name):
            if x["url"] == key:
                return x["description"]
    f = config.DATA / "fh_detail" / (key + ".json")
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))["text"]
    raise KeyError("no saved posting text for " + key)


def job_skills(job):
    if job["auto"]:
        text = job_text(job["auto"])
        return [n for n, (_, rx) in TAXONOMY.items() if re.search(rx, text, re.I)]
    return job["skills"]


def in_band(job):
    """Confirmed only when a source states a band that sits fully inside the target range."""
    return bool(job["confirmed"] and job["lo"] is not None and job["lo"] >= config.SALARY_MIN_LPA
                and (job["hi"] is None or job["hi"] <= config.SALARY_MAX_LPA))


def company_facts(name, website, city, evidence=""):
    site, info = _site(website), _load("enrich.json").get(website, {})
    text = " ".join([info.get("description", ""), info.get("title", "")] + [p["text"][:1500] for p in site["pages"][:2]])
    desc = info.get("description") or info.get("title") or ""
    fix = RENAME.get(name, {})
    return {"Company name": fix.get("name", name), "City": city, "Website": website or NF,
            "LinkedIn company URL": info.get("linkedin") or NF,
            "Startup/company category": fix.get("category") or classify(desc or text, CATEGORY),
            "Description": (fix.get("description") or desc or "No description published on the homepage")[:300],
            "Relevant technical domain": classify(text, DOMAIN, many=True),
            "_emails": email_candidates(site, website) if website else [], "_careers": fix.get("careers", pick_careers(site)),
            "_evidence": evidence}


def build():
    today = date.today().isoformat()
    have = resume_skills(config.RESUME)
    rows, seen = [], set()
    for job in _load("jobs_curated.json"):
        f = company_facts(job["company"], job["website"], job["city"])
        if job.get("email"):
            f["_emails"] = [(job["email"], categorize(job["email"]), job["email_src"])]
        skills = job_skills(job)
        if skills:
            value, why = score({**job, "skills": skills}, have)
        else:
            value, why = None, "Not scored: the posting does not publish required skills, so any score would be a guess."
        if job["note"]:
            why += " " + job["note"]
        sheet = "main" if in_band(job) and value is not None and value >= 50 else "salary"
        if value is not None and value < 50:
            sheet = "prospective"          # below the cut-off, so the role is dropped and only the company is kept
        f.update({"Relevant job title": job["title"], "Job description/summary": job["summary"],
                  "Required skills": ", ".join(skills) if skills else "Not published", "Experience requirement": job["exp_text"],
                  "Salary range (LPA)": job["pay"], "Employment type": job["etype"], "Paid/unpaid status": job["paid"],
                  "Job application URL": job["url"], "Date published": job["date"], "Resume match score": value,
                  "Reason resume matches": why, "_sheet": sheet, "_pay_source": job["pay_source"], "_job": True})
        rows.append(f)
        seen |= {f["Company name"].lower(), host_of(job["website"]) or f["Company name"].lower()}
    for city, name, url, ev, _ in verified():
        fix = RENAME.get(name, {})
        full = fix.get("name", name)
        if fix.get("drop") or full.lower() in seen or host_of(url) in seen:
            continue
        rows.append({**company_facts(name, url, city, ev), "_sheet": "prospective", "_job": False})
        seen |= {full.lower(), host_of(url)}

    out, used_emails, dropped, undeliverable = [], set(), [], set()
    mx = mx_map([e[0].split("@")[1] for r in rows for e in r["_emails"]])
    for r in rows:
        # Skip addresses already used by another company and domains that cannot receive mail.
        usable = []
        for e in r.pop("_emails"):
            if mx.get(e[0].split("@")[1]) is False:
                undeliverable.add(e[0])
            elif e[0] not in used_emails:
                usable.append(e)
        e = usable[0] if usable else None
        if e:
            used_emails.add(e[0])
            r.update({"HR email": e[0], "Email category": e[1], "Email source URL": e[2],
                      "Email verification status": status(e[0], *official_hosts(r["Website"], e[2]), mx.get(e[0].split("@")[1]))})
        else:
            r.update({"HR email": NF, "Email category": NF, "Email source URL": NF, "Email verification status": NF})
        r["Careers page URL"] = r.pop("_careers") or NF
        r[OTHER] = other_email(r["Website"] if r["Website"] != NF else "") if r["HR email"] == NF else "Not needed"
        r["Date researched"] = today
        if r["_sheet"] == "prospective":
            if not r["_job"] and (r["HR email"] == NF and r["Careers page URL"] == NF or (r["Email category"] == "General" and r["Careers page URL"] == NF)):
                dropped.append(r["Company name"])     # no public recruitment contact: All Companies sheet only
                r["_sheet"] = "no contact"
            low = f". One role was reviewed ({r['Relevant job title']}, pay {r['Salary range (LPA)']} LPA) and left out: it scored {r['Resume match score']}, below the 50 cut-off" if r["_job"] else ""
            r.update({"Relevant job title": "No verified matching opening", "Job description/summary": "Not actively confirmed as hiring for a matching role" + low,
                      "Required skills": "N/A", "Experience requirement": "N/A", "Salary range (LPA)": "Not Disclosed", "Employment type": "N/A",
                      "Paid/unpaid status": "N/A", "Job application URL": NF, "Date published": "N/A", "Resume match score": None,
                      "Reason resume matches": "Not scored: no current job to match. Company works in " + r["Relevant technical domain"] + "."})
        r["Hiring status"] = HIRING[r["_sheet"]]
        out.append(r)
    out.sort(key=lambda r: (-(r["Resume match score"] if r["Resume match score"] is not None else -1),
                            RANK.get(r["Email category"], 9), r["Company name"].lower()))
    return out, dropped, sorted(undeliverable)


__all__ = ["build", "COLUMNS", "band"]
