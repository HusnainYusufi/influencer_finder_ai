"""Deterministic scoring.

Turns raw YouTube metrics into 0-100 sub-scores and a weighted total. No AI here
on purpose — these are auditable numbers. The AI layer adds qualitative analysis
on top of this.

Weights and thresholds are starting points; tune as you collect real data.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from statistics import mean, pstdev


WEIGHTS = {
    "reach": 0.35,
    "engagement": 0.35,
    "view_health": 0.20,
    "consistency": 0.10,
}


def score_creator(creator: dict) -> dict:
    videos = creator["videos"]
    subs = creator["subscribers"]

    reach = _reach_score(subs)
    engagement = _engagement_score(videos)
    view_health = _view_health_score(videos, subs)
    consistency = _consistency_score(videos)

    total = (
        reach * WEIGHTS["reach"]
        + engagement * WEIGHTS["engagement"]
        + view_health * WEIGHTS["view_health"]
        + consistency * WEIGHTS["consistency"]
    )

    return {
        "subscribers": subs,
        "tier": _tier(subs),
        "avg_views": int(mean(v["views"] for v in videos)) if videos else 0,
        "avg_engagement_rate": _avg_engagement_rate(videos),
        "scores": {
            "reach": round(reach, 1),
            "engagement": round(engagement, 1),
            "view_health": round(view_health, 1),
            "consistency": round(consistency, 1),
            "total": round(total, 1),
        },
    }


def _tier(subs: int) -> str:
    if subs >= 1_000_000: return "mega"
    if subs >= 500_000:   return "macro"
    if subs >= 100_000:   return "mid"
    if subs >= 10_000:    return "micro"
    return "nano"


def _reach_score(subs: int) -> float:
    # log10(1K) = 3, log10(10M) = 7. Map [3, 7] -> [0, 100].
    if subs < 1000:
        return 0.0
    return min(100.0, max(0.0, (math.log10(subs) - 3) / 4 * 100))


def _engagement_score(videos: list[dict]) -> float:
    rate = _avg_engagement_rate(videos)
    # 1% engagement is solid; 5%+ is excellent. Map [0%, 5%] -> [0, 100].
    return min(100.0, rate * 100 * 20)


def _avg_engagement_rate(videos: list[dict]) -> float:
    rates = [
        (v["likes"] + v["comments"]) / v["views"]
        for v in videos
        if v["views"] > 0
    ]
    return mean(rates) if rates else 0.0


def _view_health_score(videos: list[dict], subs: int) -> float:
    # What fraction of subscribers actually watch a typical video?
    # Healthy creators see 5-20% of subs view recent uploads. Map [0, 20%] -> [0, 100].
    if not videos or subs == 0:
        return 0.0
    avg_views = mean(v["views"] for v in videos)
    ratio = avg_views / subs
    return min(100.0, ratio * 100 * 5)


def _consistency_score(videos: list[dict]) -> float:
    # Lower std-dev of upload gaps = more consistent. Use coefficient of variation
    # so a creator who uploads weekly scores the same as one who uploads daily.
    if len(videos) < 3:
        return 0.0
    timestamps = sorted(_parse_iso(v["published_at"]) for v in videos)
    gaps_days = [(timestamps[i] - timestamps[i - 1]).total_seconds() / 86400 for i in range(1, len(timestamps))]
    avg = mean(gaps_days)
    if avg == 0:
        return 0.0
    cv = pstdev(gaps_days) / avg
    # CV of 0 -> 100; CV of 2+ -> 0.
    return max(0.0, min(100.0, (1 - cv / 2) * 100))


def _parse_iso(s: str) -> datetime:
    # YouTube returns ISO 8601 with trailing 'Z'.
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)
