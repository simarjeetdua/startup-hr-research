"""Transparent 0-100 score. Weights follow the brief and are rescaled to what each job actually asks for."""
from src.resume_parser import TAXONOMY

WEIGHTS = {"stack": 25, "backend": 25, "ai": 25, "cloud": 15}
EDU_EXP = 10
DISCIPLINE = {"Classical ML", "Deep Learning", "Computer Vision"}   # whole fields, so a gap here counts double
MIN_SKILLS = 5                                                       # fewer recognised skills = weak evidence


def band(score):
    return "Excellent" if score >= 85 else "Strong" if score >= 70 else "Moderate" if score >= 50 else "Exclude"


def score(job, have):
    """job needs: skills (taxonomy names from the posting), exp_min (years or None), thin (bool), senior (bool)."""
    unknown = [s for s in job["skills"] if s not in TAXONOMY]
    if unknown:
        raise ValueError(f"{job['company']}: unknown skills {unknown}")
    got = total = 0.0
    hits, gaps = [], []
    for bucket, w in WEIGHTS.items():
        asked = [s for s in job["skills"] if TAXONOMY[s][0] == bucket]
        if not asked:
            continue                      # not required by this job, so its weight is shared by the others
        ok = [s for s in asked if s in have]
        # a single keyword is weak evidence for a whole bucket, so its weight is halved
        w = w * (0.5 if len(asked) == 1 else 1)
        size = lambda xs: sum(2 if s in DISCIPLINE else 1 for s in xs)
        got += w * size(ok) / size(asked)
        total += w
        hits += ok
        gaps += [s for s in asked if s not in have]
    exp = job.get("exp_min")
    fit = 0.6 if exp is None else {0: 1.0, 1: 0.6, 2: 0.3}.get(int(exp + 0.5) if exp else 0, 0.0)
    skill_part = got / total if total else 0
    value = 100 * (skill_part * (100 - EDU_EXP) + fit * EDU_EXP) / 100
    notes = []
    if exp and exp >= 1 and job.get("projects_count"):
        cut = 0 if exp < 2 else 7
        value -= cut
        notes.append("posting accepts strong projects as experience" + (f", but asks {exp:g}+ yr (-{cut})" if cut else ""))
    elif exp and exp >= 1:                # the resume lists projects but no work experience
        cut = 6 if exp < 2 else 14 if exp < 3 else 28
        value -= cut
        notes.append(f"asks {exp:g}+ yr; resume shows projects, no work experience (-{cut})")
    if job.get("senior"):
        value -= 10
        notes.append("senior/SDE-2 level wording (-10)")
    if job.get("thin") or len(job["skills"]) < MIN_SKILLS:
        value = min(value, 65)
        notes.append("posting names few skills, so score is capped at 65")
    value = max(0, round(value))
    why = f"{band(value)} match. Has: {', '.join(hits) or 'none of the listed skills'}."
    if gaps:
        why += f" Not on resume: {', '.join(gaps)}."
    if notes:
        why += " Note: " + "; ".join(notes) + "."
    return value, why
