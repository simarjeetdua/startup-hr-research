# Startup HR and Job Research: Indore and Bangalore

A Python pipeline that finds tech companies in Indore and Bangalore, collects the recruitment emails they publish, checks openings and stated pay, scores each role against a resume, and exports it all to a formatted Excel workbook.

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-3.1-150458?logo=pandas&logoColor=white)
![Excel](https://img.shields.io/badge/Output-Excel-217346)

## The Excel workbook

**[Download Simarjeet_Dua_Startup_HR_Job_Database.xlsx](output/Simarjeet_Dua_Startup_HR_Job_Database.xlsx)** (open the link, then choose "Download raw file")

[![All Companies sheet, shown in the project's browser view](docs/all-companies.png)](output/Simarjeet_Dua_Startup_HR_Job_Database.xlsx)

*The All Companies sheet in the project's browser view. The Excel file holds the same data, with filters, frozen headers, clickable links and colour-coded match scores.*

### Results (27 December 2026)

| Metric | Indore | Bangalore | Total |
|---|---:|---:|---:|
| Companies listed | 67 | 128 | **195** |
| Openings with stated pay fully inside ₹3–15 LPA | 2 | 4 | **6** |
| Openings needing a pay or employer check | 10 | 28 | **38** |

| Emails | Companies |
|---|---:|
| HR, careers or general address | 133 |
| Only a sales, support or similar address | 30 |
| No usable public address found | 32 |

### Openings with confirmed pay

| Company | City | Role | Pay (LPA) | Match |
|---|---|---|---|---:|
| Quixta | Bangalore | Junior Backend & Data Developer | 8–11 | 85 |
| Kulfi | Bangalore | Software Engineer I, Product / Full-Stack | 9–15 | 73 |
| GoSuper AI Tech | Bangalore | Junior Fullstack Developer | 3–4 | 67 |
| Covlant | Bangalore | Software Engineer Intern (paid) | 3–6 annualised | 65 |
| IBR Infotech | Indore | Senior MERN Stack Developer | 4–10 | 65 |
| Alphanext | Indore | AI Fullstack Engineer | 4–5 | 63 |

Postings close at any time, so open the job link before applying.

## How it works

```mermaid
flowchart LR
  A[Company seed lists] --> B[Polite crawler]
  B --> C[City check]
  B --> D[Email extraction and MX check]
  E[Public job feeds] --> F[Hand-reviewed openings]
  R[Resume skills] --> G[Match scoring]
  F --> G
  C --> H[Clean and de-duplicate]
  D --> H
  G --> H
  H --> I[Excel workbook]
  I --> J[Browser view]
```

| Path | Purpose |
|---|---|
| `main.py` | Builds the workbook, reopens it to validate it, prints the report |
| `src/website_scraper.py`, `src/contact_search.py` | Crawl company sites, honouring robots.txt |
| `src/email_extractor.py`, `src/email_validator.py` | Collect published addresses, check mail servers |
| `src/resume_parser.py`, `src/resume_matcher.py` | Read resume skills, score each role |
| `src/data_cleaner.py`, `src/excel_exporter.py` | De-duplicate, sort into sheets, write and validate Excel |
| `src/html_view.py` | Searchable browser page made from the workbook |
| `data/` | Seed lists, city evidence and reviewed openings |

## Setup (Windows PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Browse the results in your web browser. This works on a fresh clone:

```powershell
.venv\Scripts\python.exe -m src.html_view
```

Rebuild the workbook. Close it in Excel first, or Windows will block the save:

```powershell
.venv\Scripts\python.exe main.py
```

**Rebuilding needs files that are not in this repository.** The resume (`input/resume.pdf`) is personal, and the raw crawl cache and saved job postings are third-party content, so both are left out. `main.py` works on the original machine; on a fresh clone, use the workbook and browser view.

`main.py --refresh` re-checks company sites and cities before building. It resumes from `data/cache`.

## The sheets

| Sheet | What is in it |
|---|---|
| All Companies | Every company once, with its best public email and hiring status |
| Indore Companies, Bangalore Companies | A listed opening, pay stated by a source and fully inside ₹3–15 LPA, score 50+ |
| Indore — Prospective Companies, Bangalore — Prospective Cos. | City and recruitment contact confirmed, **no** verified matching opening |
| Salary Verification | Listed openings with undisclosed or partly out-of-range pay, or an employer that could not be fully verified |
| Research Summary | Counts and reading notes |

Excel limits sheet names to 31 characters, so "Bangalore — Prospective Companies" (33) is shortened.

## Job data is reviewed by hand

`data/jobs_curated.json` holds the openings. Each was read before being added; jobs are **not** added automatically.
To add one, copy an entry and set:

- `lo`, `hi`, `pay`, `pay_source`: only what a source states. Leave `null` and "Not Disclosed" otherwise.
- `confirmed`: `true` only when the employer is verified and a source states the pay.
- `skills`: names from `TAXONOMY` in `src/resume_parser.py`, or set `auto` to a saved posting's key.

Finding leads: `python -m src.freehire_search Indore data/fh/new.json "mern developer"`, then `python -m src.salary_leads`, then `python -m src.freehire_detail <slug>`.

`python -m src.contact_search` looks for emails on more pages of companies that have none.

## Scoring

Weights: MERN/full stack 25, backend/API 25, AI/LLM 25, cloud 15, education/experience 10. Areas a job does not mention are left out and the rest rescaled.

- An area named by one skill only counts half. Classical ML, deep learning and computer vision gaps count double.
- The resume lists projects but no work experience: 1+ year asked costs 6 points, 2+ costs 14, 3+ costs 28. Less if the posting accepts projects.
- Senior or SDE-2 wording costs 10. Postings that name few skills are capped at 65.
- 85+ Excellent, 70+ Strong, 50+ Moderate, below 50 left out. No published skills means "Not scored".

These penalties are judgement calls. Change them in `src/resume_matcher.py`.

## Emails

Only role addresses (hr@, careers@, info@) literally published on a page are used; none is guessed and named people are skipped.
"Verified source" means official site, company domain, and the domain accepts mail. No message was sent, so a mailbox may still not exist.

## Sources

Used: company websites (robots.txt respected), public Greenhouse/Lever/Ashby/Dover feeds, and the freehire.me public API, which is free for personal, non-commercial use only. Some of its listings originate on other job boards.
Not scraped, because their terms or access rules do not allow it: Internshala, Instahyre, Wellfound, Cutshort, foundit, and login-only listings.
