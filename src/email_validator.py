"""Syntax + MX checks. Neither proves a mailbox exists, and the status text says so."""
import re
from concurrent.futures import ThreadPoolExecutor

import dns.exception
import dns.resolver

SYNTAX = re.compile(r"^[a-z0-9][a-z0-9._%+-]*@[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}$", re.I)


def has_mx(domain):
    """True / False, or None when the lookup itself failed."""
    res = dns.resolver.Resolver()
    res.lifetime = 6
    try:
        return any(str(r.exchange) != "." for r in res.resolve(domain, "MX"))
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
        return False
    except dns.exception.DNSException:
        return None


def mx_map(domains):
    domains = sorted(set(domains))
    with ThreadPoolExecutor(16) as ex:
        return dict(zip(domains, ex.map(has_mx, domains)))


def status(email, site_host, source_host, mx):
    if not SYNTAX.match(email):
        return "Invalid syntax"
    if mx is False:
        return "Invalid - domain has no mail server"
    if mx is None:
        return "Unverified - publicly listed, MX check failed"
    domain = email.split("@")[1]
    official = bool(site_host) and (domain == site_host or domain.endswith("." + site_host)
                                    or site_host.endswith("." + domain))
    on_site = bool(site_host) and (source_host == site_host or source_host.endswith("." + site_host))
    if official and on_site:
        return "Verified source - on official site, company domain, MX OK (mailbox not tested)"
    if on_site:
        return "Unverified - on official site, different email domain, MX OK"
    return "Unverified - third-party listing, MX OK"
