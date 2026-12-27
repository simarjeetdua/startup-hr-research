"""Show career-page text windows: python -m src.show_pages REGEX_HOST REGEX_TEXT WIDTH MAX"""
import json, re, sys
import config
h, pat, w, mx = re.compile(sys.argv[1]), re.compile(sys.argv[2], re.I), int(sys.argv[3]), int(sys.argv[4])
for f in sorted(config.CACHE.glob("*.json")):
    if not h.search(f.name): continue
    for p in json.loads(f.read_text(encoding="utf-8"))["pages"]:
        if not re.search(r"career|job|hiring|join|apply", p["url"], re.I): continue
        t, last, n = re.sub(r"\s+", " ", p["text"]), -10**9, 0
        print("##", p["url"], len(t))
        for m in pat.finditer(t):
            if m.start() < last + w or n >= mx: continue
            last, n = m.start(), n + 1
            print("  ~", t[max(0, m.start() - 60):m.start() + w])
