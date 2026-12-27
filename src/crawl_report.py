"""Print a compact evidence summary per crawled site: python -m src.crawl_report Indore data/seeds_indore.txt"""
import json, re, sys
import config
from src.website_scraper import host_of
ROLE = re.compile(r"(?:junior |jr\.? |associate |graduate |trainee |fresher )?(?:software (?:engineer|developer)|mern[\w .]*developer|full[ -]?stack[\w .]{0,12}(?:developer|engineer)|react[\w .]{0,8}developer|node[\w .]{0,8}developer|backend (?:developer|engineer)|python developer|(?:gen(?:erative)? ?)?ai(?:/ml)? (?:engineer|developer)|llm engineer|devops engineer)", re.I)
def main(city, seeds):
    pat = r"indore" if city == "Indore" else r"bangalore|bengaluru"
    for l in open(seeds, encoding="utf-8"):
        if "|" not in l: continue
        n, u = l.strip().split("|")[:2]
        f = config.CACHE / (re.sub(r"\W+", "_", host_of(u)) + ".json")
        if not f.exists(): print(f"{n} | PENDING"); continue
        d = json.loads(f.read_text(encoding="utf-8"))
        if not d["ok"]: print(f"{n} | FAIL {d['error']}"); continue
        hits = sum(len(re.findall(pat, p["text"], re.I)) for p in d["pages"])
        em = list(dict.fromkeys(e for p in d["pages"] for e in p["emails"]))[:6]
        car = [p for p in d["pages"] if re.search(r"career|job|hiring|join", p["url"], re.I)]
        roles = list(dict.fromkeys(m.group(0).strip().lower() for p in car for m in ROLE.finditer(p["text"])))[:6]
        print(f"{n} | city×{hits} | {em} | {car[0]['url'] if car else '-'} | {roles}")
if __name__ == "__main__": main(sys.argv[1], sys.argv[2])
