"""YouTube Data API v3 client.

Fetches channel stats and recent videos for a creator. Returns plain dicts so the
rest of the pipeline (scorer, AI analyzer) doesn't depend on Google's response shape.
"""

from __future__ import annotations

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


class YouTubeClient:
    def __init__(self, api_key: str):
        self._yt = build("youtube", "v3", developerKey=api_key, cache_discovery=False)

    def fetch_creator(self, handle_or_id: str, recent_video_count: int = 30) -> dict:
        channel = self._resolve_channel(handle_or_id)
        uploads_playlist = channel["contentDetails"]["relatedPlaylists"]["uploads"]
        video_ids = self._recent_video_ids(uploads_playlist, recent_video_count)
        videos = self._fetch_videos(video_ids) if video_ids else []

        stats = channel["statistics"]
        snippet = channel["snippet"]
        return {
            "channel_id": channel["id"],
            "title": snippet["title"],
            "handle": snippet.get("customUrl"),
            "description": snippet.get("description", ""),
            "country": snippet.get("country"),
            "published_at": snippet["publishedAt"],
            "subscribers": int(stats.get("subscriberCount", 0)),
            "total_views": int(stats.get("viewCount", 0)),
            "video_count": int(stats.get("videoCount", 0)),
            "videos": videos,
        }

    def _resolve_channel(self, handle_or_id: str) -> dict:
        # Handles like "@MrBeast" or "MrBeast" use forHandle; raw UC... IDs use id.
        normalized = handle_or_id.lstrip("@")
        parts = "snippet,statistics,contentDetails"

        if handle_or_id.startswith("UC") and len(handle_or_id) == 24:
            request = self._yt.channels().list(part=parts, id=handle_or_id)
        else:
            request = self._yt.channels().list(part=parts, forHandle=normalized)

        try:
            response = request.execute()
        except HttpError as e:
            raise RuntimeError(f"YouTube API error: {e}") from e

        items = response.get("items") or []
        if not items:
            raise ValueError(f"No channel found for '{handle_or_id}'")
        return items[0]

    def _recent_video_ids(self, uploads_playlist_id: str, limit: int) -> list[str]:
        ids: list[str] = []
        page_token = None
        while len(ids) < limit:
            page_size = min(50, limit - len(ids))
            response = self._yt.playlistItems().list(
                part="contentDetails",
                playlistId=uploads_playlist_id,
                maxResults=page_size,
                pageToken=page_token,
            ).execute()
            for item in response.get("items", []):
                ids.append(item["contentDetails"]["videoId"])
            page_token = response.get("nextPageToken")
            if not page_token:
                break
        return ids

    def _fetch_videos(self, video_ids: list[str]) -> list[dict]:
        # videos.list accepts up to 50 IDs per call.
        videos: list[dict] = []
        for i in range(0, len(video_ids), 50):
            batch = video_ids[i : i + 50]
            response = self._yt.videos().list(
                part="snippet,statistics",
                id=",".join(batch),
            ).execute()
            for item in response.get("items", []):
                stats = item.get("statistics", {})
                snippet = item["snippet"]
                videos.append({
                    "id": item["id"],
                    "title": snippet["title"],
                    "description": snippet.get("description", ""),
                    "published_at": snippet["publishedAt"],
                    "tags": snippet.get("tags", []),
                    "views": int(stats.get("viewCount", 0)),
                    "likes": int(stats.get("likeCount", 0)),
                    "comments": int(stats.get("commentCount", 0)),
                })
        return videos
