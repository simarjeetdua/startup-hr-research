"""Extract only addresses literally published on a page. Never guesses."""
import re
from urllib.parse import unquote

EMAIL = re.compile(r"(?<![\w.+-])[A-Za-z0-9][A-Za-z0-9._%+-]*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
JUNK = re.compile(r"\.(png|jpe?g|gif|svg|webp|css|js)$|example\.|sentry|wixpress|yourdomain|domain\.com|"
                  r"@email\.|yourname|your-?email|@company\.com|@mail\.com", re.I)


def _cloudflare(hexstr):
    try:
        raw = bytes.fromhex(hexstr)
        return bytes(b ^ raw[0] for b in raw[1:]).decode("utf-8")
    except (ValueError, IndexError, UnicodeDecodeError):
        return ""


def extract_emails(soup):
    chunks = [soup.get_text(" ")]
    chunks += [unquote(a["href"][7:].split("?")[0]) for a in soup.find_all("a", href=True)
               if a["href"].lower().startswith("mailto:")]
    # Cloudflare's display encoding: the browser shows these publicly to every visitor.
    chunks += [_cloudflare(e["data-cfemail"]) for e in soup.select("[data-cfemail]")]
    found = {}
    for c in chunks:
        for m in EMAIL.findall(c):
            e = m.strip(".").lower()
            if not JUNK.search(e):
                found[e] = None
    return list(found)


def categorize(email):
    local = email.split("@")[0]
    if re.search(r"talent|recruit|\bta\b|hiring", local):
        return "Talent Acquisition"
    if re.search(r"(^|[._-])hr|hr($|[._-]|\d)|humanresource|people", local):
        return "HR"
    if re.search(r"career|job|resume|cv|intern|join|work", local):
        return "Careers"
    return "General"
