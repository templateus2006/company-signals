# Company Signals

Free, weekly-updated data about companies and websites, published at **https://templateus2006.github.io/company-signals/**.

- **[Which ATS does a company use?](https://templateus2006.github.io/company-signals/ats/)** The applicant tracking system (Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Recruitee, Personio) behind thousands of company career sites, with open job counts, departments, locations and the newest postings.
- **[AI crawler index](https://templateus2006.github.io/company-signals/ai-crawlers/)** Which of the top websites block GPTBot, ClaudeBot, PerplexityBot, Google-Extended, CCBot and 20 more AI crawlers in robots.txt, and which publish an llms.txt.

## Tools behind the data

The same data on demand, for any company or website:

| Tool | What it does |
| --- | --- |
| [Career Page & Job Board Scraper](https://apify.com/andtsc/career-site-jobs) | Every open job from Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Recruitee and Personio boards, or a search across 10,000+ boards |
| [AI Crawler Checker & GEO Audit](https://apify.com/andtsc/ai-geo-site-audit) | robots.txt rules for 25+ AI bots, live firewall tests as GPTBot and ClaudeBot, llms.txt and a GEO score |
| [AI Brand Visibility Checker](https://apify.com/andtsc/ai-brand-visibility) | Whether ChatGPT, Gemini, Claude and Perplexity recommend your brand |
| [AI Citation Finder](https://apify.com/andtsc/ai-citation-finder) | Which websites AI assistants cite for your market |
| [Keyword Finder](https://apify.com/andtsc/keyword-question-discovery) | Long-tail keywords from Google autocomplete, YouTube, Amazon and the App Store |

## How it works

A GitHub Actions workflow runs every Monday: it reads public job-board APIs and websites' `robots.txt` / `llms.txt`, renders static HTML with the Python standard library only, deploys to GitHub Pages and notifies IndexNow. `data/snapshot.json.gz` keeps last week's numbers so pages can show what changed.

```
python -m unittest discover -s tests
python -m generator.build --out site --ats-limit 50 --crawler-limit 50 --no-snapshot
```

Site ranking data: [Majestic Million](https://majestic.com/reports/majestic-million) (CC BY 3.0), with the [Tranco list](https://tranco-list.eu/) as fallback.

Corrections or removal requests: open an issue.
