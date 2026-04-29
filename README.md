# Influencer Finder AI

Score a YouTube creator on reach, engagement, and brand value. Combines hard
metrics from the YouTube Data API with qualitative analysis from Claude Opus 4.7.

## How it works

```
YouTube Data API  ──►  raw metrics (subs, views, likes, comments, upload dates)
                          │
                          ├─►  Deterministic scorer  ──►  reach / engagement / view_health / consistency (0-100 each)
                          │
                          └─►  Claude Opus 4.7
                                  ├─ niche classification
                                  ├─ sponsorship detection (per video)
                                  └─ final grade  ◄── (also takes the deterministic scores)
```

The LLM is called at three specific points where deterministic code fails. Everything
else is pure math on numbers from the YouTube API.

## Setup

1. **Python 3.10+** — verify with `python --version`
2. Install deps:
   ```
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in:
   - `YOUTUBE_API_KEY` — Google Cloud → APIs & Services → Credentials → Create API key, then enable "YouTube Data API v3"
   - `ANTHROPIC_API_KEY` — console.anthropic.com → Settings → API Keys

## Run

```
python analyze.py @MrBeast
python analyze.py UCX6OQ3DkcsbYNE6H8uQQuVA
```

Both `@handle` form and raw `UC...` channel IDs are accepted.

## Output

A single JSON report with:
- `metrics` — sub-scores and tier (nano/micro/mid/macro/mega)
- `niche` — what kind of creator this is and who watches them
- `brand_activity` — sponsored videos detected in the last 20 uploads, with brand names
- `grade` — final score, strengths, weaknesses, brand-fit categories, red flags

## Cost notes

- **YouTube API** — free up to 10,000 quota units/day. One creator analysis costs ~5 units.
- **Claude API** — three Opus 4.7 calls per analysis, roughly $0.05-0.15 per creator depending on how chatty the channel descriptions and video captions are.

## Roadmap

- TikTok and Instagram (will need a third-party scraper API — costs money, not free like YouTube)
- Cache analyses (right now every run hits both APIs fresh)
- Web UI / API server instead of CLI
