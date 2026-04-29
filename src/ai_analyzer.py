"""AI analysis layer using Claude Opus 4.7.

Three calls, each doing what code can't do well:
  1. niche classification  - what kind of creator is this
  2. sponsorship detection - find brand collabs in titles/descriptions/captions
  3. final grade           - synthesize raw metrics + AI findings into a verdict

Numbers come from the deterministic scorer; the LLM doesn't count anything.
"""

from __future__ import annotations

import anthropic
from pydantic import BaseModel, Field

MODEL = "claude-opus-4-7"


class NicheAnalysis(BaseModel):
    niche: str = Field(description="Primary content category (e.g. 'tech reviews', 'fitness', 'gaming')")
    sub_niches: list[str] = Field(description="More specific sub-categories (1-4 items)")
    target_audience: str = Field(description="Who watches this creator (1-2 sentences)")


class SponsoredVideo(BaseModel):
    video_id: str
    is_sponsored: bool
    brand: str | None = Field(description="Brand name if sponsored, else null")
    sponsorship_type: str | None = Field(description="One of: paid_promo, gifted, affiliate, brand_owned, or null")
    confidence: float = Field(description="0.0 to 1.0 confidence in the detection")


class SponsorshipReport(BaseModel):
    sponsored_videos: list[SponsoredVideo]


class FinalGrade(BaseModel):
    score: int = Field(description="Overall creator value score, 0-100")
    tier: str = Field(description="One of: nano, micro, mid, macro, mega")
    strengths: list[str] = Field(description="2-4 bullet points on what this creator does well")
    weaknesses: list[str] = Field(description="2-4 bullet points on weak signals or risks")
    brand_fit_categories: list[str] = Field(description="Industries/product categories this creator suits (3-6 items)")
    red_flags: list[str] = Field(description="Anything brands should know before engaging (empty list if none)")
    summary: str = Field(description="2-3 sentence verdict suitable for a brand decision-maker")


class AIAnalyzer:
    def __init__(self, api_key: str):
        self._client = anthropic.Anthropic(api_key=api_key)

    def analyze_niche(self, creator: dict) -> NicheAnalysis:
        recent_titles = [v["title"] for v in creator["videos"][:20]]
        prompt = (
            f"Channel name: {creator['title']}\n"
            f"Channel description:\n{creator['description'][:2000]}\n\n"
            f"Recent video titles:\n" + "\n".join(f"- {t}" for t in recent_titles)
        )
        response = self._client.messages.parse(
            model=MODEL,
            max_tokens=2000,
            thinking={"type": "adaptive"},
            output_config={"effort": "medium"},
            system="You classify YouTube creators by content category and audience. Be specific (not 'lifestyle' but 'minimalist home design').",
            messages=[{"role": "user", "content": prompt}],
            output_format=NicheAnalysis,
        )
        return response.parsed_output

    def detect_sponsorships(self, creator: dict) -> SponsorshipReport:
        # Batch all recent videos in one call. The LLM is cheap relative to making
        # N HTTP round-trips, and it can spot patterns across videos (e.g. recurring brand).
        videos_text = "\n\n---\n\n".join(
            f"video_id: {v['id']}\n"
            f"title: {v['title']}\n"
            f"description (first 1500 chars):\n{v['description'][:1500]}"
            for v in creator["videos"][:20]
        )
        prompt = (
            "For each video below, decide if it contains a brand sponsorship. "
            "Look for: explicit '#ad' or 'sponsored by', discount codes, affiliate links, "
            "'thanks to ___ for sending these', or product placements. "
            "Return one entry per video.\n\n"
            f"{videos_text}"
        )
        response = self._client.messages.parse(
            model=MODEL,
            max_tokens=8000,
            thinking={"type": "adaptive"},
            output_config={"effort": "medium"},
            system="You detect brand sponsorships in YouTube content. Be conservative: if you're not sure it's a sponsorship, mark is_sponsored=false.",
            messages=[{"role": "user", "content": prompt}],
            output_format=SponsorshipReport,
        )
        return response.parsed_output

    def final_grade(self, creator: dict, score_breakdown: dict, niche: NicheAnalysis, sponsorships: SponsorshipReport) -> FinalGrade:
        sponsored_count = sum(1 for v in sponsorships.sponsored_videos if v.is_sponsored)
        brands = sorted({v.brand for v in sponsorships.sponsored_videos if v.is_sponsored and v.brand})
        prompt = (
            f"Creator: {creator['title']}\n"
            f"Niche: {niche.niche} ({', '.join(niche.sub_niches)})\n"
            f"Audience: {niche.target_audience}\n\n"
            f"Hard metrics:\n"
            f"  Subscribers: {creator['subscribers']:,}\n"
            f"  Total channel views: {creator['total_views']:,}\n"
            f"  Total uploads: {creator['video_count']:,}\n"
            f"  Average views per recent video: {score_breakdown['avg_views']:,}\n"
            f"  Average engagement rate: {score_breakdown['avg_engagement_rate']:.2%}\n\n"
            f"Computed sub-scores (0-100):\n"
            f"  Reach:        {score_breakdown['scores']['reach']}\n"
            f"  Engagement:   {score_breakdown['scores']['engagement']}\n"
            f"  View health:  {score_breakdown['scores']['view_health']}\n"
            f"  Consistency:  {score_breakdown['scores']['consistency']}\n"
            f"  Weighted total: {score_breakdown['scores']['total']}\n\n"
            f"Brand activity (last 20 videos):\n"
            f"  Sponsored videos: {sponsored_count}/20\n"
            f"  Brands detected: {', '.join(brands) if brands else 'none'}\n\n"
            "Produce a final grade for this creator from a brand/marketing perspective. "
            "Use the weighted total as your starting point but adjust for qualitative factors "
            "(strong niche fit, healthy engagement, brand-friendly content) up or down."
        )
        response = self._client.messages.parse(
            model=MODEL,
            max_tokens=4000,
            thinking={"type": "adaptive"},
            output_config={"effort": "high"},
            system="You evaluate YouTube creators for brand partnership value. Your audience is a marketing decision-maker.",
            messages=[{"role": "user", "content": prompt}],
            output_format=FinalGrade,
        )
        return response.parsed_output
