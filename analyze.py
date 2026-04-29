"""CLI entry point.

Usage:
    python analyze.py @MrBeast
    python analyze.py UCX6OQ3DkcsbYNE6H8uQQuVA
"""

from __future__ import annotations

import json
import os
import sys

from dotenv import load_dotenv

from src.ai_analyzer import AIAnalyzer
from src.scorer import score_creator
from src.youtube_client import YouTubeClient


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python analyze.py <@handle | channel_id>", file=sys.stderr)
        return 1

    load_dotenv()
    yt_key = os.getenv("YOUTUBE_API_KEY")
    anthropic_key = os.getenv("ANTHROPIC_API_KEY")
    if not yt_key or not anthropic_key:
        print("Missing YOUTUBE_API_KEY or ANTHROPIC_API_KEY in .env", file=sys.stderr)
        return 1

    handle = sys.argv[1]

    print(f"Fetching YouTube data for {handle}...")
    yt = YouTubeClient(yt_key)
    creator = yt.fetch_creator(handle)
    print(f"  Got {creator['title']} ({creator['subscribers']:,} subs, {len(creator['videos'])} recent videos)")

    print("Scoring deterministic metrics...")
    breakdown = score_creator(creator)

    print("Running AI analysis (Claude Opus 4.7)...")
    ai = AIAnalyzer(anthropic_key)
    print("  - classifying niche")
    niche = ai.analyze_niche(creator)
    print("  - detecting sponsorships")
    sponsorships = ai.detect_sponsorships(creator)
    print("  - synthesizing final grade")
    grade = ai.final_grade(creator, breakdown, niche, sponsorships)

    sponsored_count = sum(1 for v in sponsorships.sponsored_videos if v.is_sponsored)
    brands = sorted({v.brand for v in sponsorships.sponsored_videos if v.is_sponsored and v.brand})

    report = {
        "creator": {
            "title": creator["title"],
            "channel_id": creator["channel_id"],
            "handle": creator["handle"],
            "subscribers": creator["subscribers"],
            "total_views": creator["total_views"],
            "video_count": creator["video_count"],
        },
        "metrics": breakdown,
        "niche": niche.model_dump(),
        "brand_activity": {
            "sponsored_in_last_20": sponsored_count,
            "brands_detected": brands,
            "details": [v.model_dump() for v in sponsorships.sponsored_videos],
        },
        "grade": grade.model_dump(),
    }

    print("\n" + "=" * 60)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
