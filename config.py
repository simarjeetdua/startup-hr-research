"""Central settings. No API key is needed; if you add one, read it from the environment."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "input"
DATA = ROOT / "data"
OUTPUT = ROOT / "output"
LOGS = ROOT / "logs"
CACHE = DATA / "cache"
RESUME = INPUT / "resume.pdf"
WORKBOOK = OUTPUT / "Simarjeet_Dua_Startup_HR_Job_Database.xlsx"

CITIES = ["Indore", "Bangalore"]  # strict order
SALARY_MIN_LPA = 3.0
SALARY_MAX_LPA = 15.0

USER_AGENT = "Mozilla/5.0 (compatible; job-research-bot/1.0)"
TIMEOUT = (5, 10)          # connect, read (seconds)
WORKERS = 16               # different hosts in parallel; one request at a time per host
HOST_DELAY = 0.5           # pause between requests to the same host
MAX_PAGES_PER_SITE = 6
TIME_BUDGET = 55           # seconds per run; re-run to resume from cache
