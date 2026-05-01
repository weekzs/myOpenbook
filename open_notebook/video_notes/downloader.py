from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import httpx
from loguru import logger

try:
    import yt_dlp
except Exception:  # pragma: no cover - exercised when dependency is absent
    yt_dlp = None


class BiliDownloader:
    DEFAULT_USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
    DEFAULT_HEADERS = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Referer": "https://www.bilibili.com",
        "Origin": "https://www.bilibili.com",
    }
    TRACKING_QUERY_KEYS = {
        "spm_id_from",
        "vd_source",
        "from_spmid",
        "share_source",
        "share_medium",
        "share_plat",
        "share_session_id",
        "bbid",
        "ts",
        "unique_k",
        "buvid",
        "is_story_h5",
        "mid",
        "plat_id",
    }

    def __init__(self, audio_dir: str | Path, video_dir: str | Path, ffmpeg_path: str = ""):
        self.audio_dir = Path(audio_dir)
        self.video_dir = Path(video_dir)
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        self.video_dir.mkdir(parents=True, exist_ok=True)
        self.ffmpeg_path = ffmpeg_path

    @classmethod
    def normalize_bilibili_url(cls, url: str, keep_page: bool = True) -> str:
        if not url or not isinstance(url, str):
            return url
        url = url.strip()
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            return url
        host = parsed.netloc.lower()
        if "bilibili.com" not in host and host != "b23.tv":
            return url

        allowed_keys = {"p"} if keep_page else set()
        cleaned_query = []
        for key, value in parse_qsl(parsed.query, keep_blank_values=True):
            lower_key = key.lower()
            if lower_key in cls.TRACKING_QUERY_KEYS:
                continue
            if lower_key in allowed_keys:
                cleaned_query.append((key, value))

        path = parsed.path
        if "bilibili.com" in host and "/video/" in path and not path.endswith("/"):
            path = path + "/"

        return urlunparse(
            parsed._replace(
                path=path,
                query=urlencode(cleaned_query, doseq=True),
                fragment="",
            )
        )

    @staticmethod
    def playlist_items_from_indices(indices: Optional[Iterable[int]]) -> Optional[str]:
        cleaned = sorted({int(value) for value in indices or [] if int(value) > 0})
        return ",".join(str(value) for value in cleaned) if cleaned else None

    def extract_info(self, url: str, noplaylist: Optional[bool] = None) -> dict:
        if yt_dlp is None:
            raise RuntimeError("yt-dlp is not installed; Bilibili probing is unavailable.")

        clean_url = self.normalize_bilibili_url(url, keep_page=True)
        opts = self._build_ydl_opts(noplaylist=noplaylist)
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(clean_url, download=False)
                if info.get("entries") is not None:
                    info["entries"] = list(info["entries"])
        except Exception as exc:
            raise self._friendly_download_error(exc) from exc

        if noplaylist is False and (
            info.get("entries") is None or len(info.get("entries") or []) <= 1
        ):
            playlist = self._extract_ugc_season_playlist(clean_url, info)
            if playlist:
                return playlist

        entries_raw = info.get("entries")
        if entries_raw is None:
            return {
                "is_playlist": False,
                "playlist_title": info.get("title", ""),
                "entries": [
                    {
                        "index": 1,
                        "title": info.get("title", "unknown"),
                        "duration": info.get("duration", 0) or 0,
                        "url": info.get("webpage_url") or clean_url,
                    }
                ],
                "total": 1,
            }

        entries = []
        for index, entry in enumerate(entries_raw, 1):
            if not entry:
                continue
            entries.append(
                {
                    "index": index,
                    "title": entry.get("title", f"P{index}"),
                    "duration": entry.get("duration", 0) or 0,
                    "url": entry.get("webpage_url") or entry.get("url") or clean_url,
                }
            )
        return {
            "is_playlist": True,
            "playlist_title": info.get("title", "合集"),
            "entries": entries,
            "total": len(entries),
        }

    def download_audio(self, url: str, playlist_items: Optional[str] = None) -> List[dict]:
        return self._download(
            url=url,
            target_dir=self.audio_dir,
            format_selector="worstaudio/worst",
            out_ext="mp3",
            playlist_items=playlist_items,
            postprocessors=[
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "64",
                }
            ],
            extra_opts={"noplaylist": True if not playlist_items else None},
        )

    def download_video(
        self,
        url: str,
        playlist_items: Optional[str] = None,
        quality: str = "720p",
    ) -> List[dict]:
        quality_map = {"480p": 480, "720p": 720, "1080p": 1080}
        height = quality_map.get(quality, 720)
        return self._download(
            url=url,
            target_dir=self.video_dir,
            format_selector=f"bestvideo[height<={height}]+bestaudio/best[height<={height}]",
            out_ext="mp4",
            playlist_items=playlist_items,
            postprocessors=None,
            extra_opts={
                "merge_output_format": "mp4",
                "noplaylist": True if not playlist_items else None,
            },
        )

    def _download(
        self,
        url: str,
        target_dir: Path,
        format_selector: str,
        out_ext: str,
        playlist_items: Optional[str],
        postprocessors: Optional[list[dict]],
        extra_opts: Optional[dict[str, Any]] = None,
    ) -> List[dict]:
        if yt_dlp is None:
            raise RuntimeError("yt-dlp is not installed; Bilibili downloads are unavailable.")

        clean_url = self.normalize_bilibili_url(url, keep_page=True)
        opts = self._build_ydl_opts(
            format=format_selector,
            outtmpl=str(target_dir / "%(title)s.%(ext)s"),
            playlist_items=playlist_items,
            concurrent_fragment_downloads=4,
            postprocessors=postprocessors,
            **(extra_opts or {}),
        )
        if self.ffmpeg_path:
            opts["ffmpeg_location"] = self.ffmpeg_path

        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(clean_url, download=True)
                if info.get("entries") is not None:
                    entries = [entry for entry in list(info["entries"]) if entry]
                else:
                    entries = [info]
        except Exception as exc:
            raise self._friendly_download_error(exc) from exc

        results = []
        for entry in entries:
            path = self._resolve_output_file(entry, target_dir, out_ext)
            results.append(
                {
                    "file_path": path,
                    "title": entry.get("title", path.stem if path else "unknown"),
                    "duration": entry.get("duration", 0) or 0,
                    "url": entry.get("webpage_url") or entry.get("url") or clean_url,
                }
            )
        return results

    def _build_ydl_opts(self, **overrides: Any) -> dict:
        opts = {
            "quiet": True,
            "no_warnings": True,
            "http_headers": dict(self.DEFAULT_HEADERS),
            "retries": 10,
            "fragment_retries": 10,
            "socket_timeout": 30,
        }
        proxy = os.getenv("BILIBILI_PROXY")
        if proxy is not None:
            opts["proxy"] = proxy.strip()
        elif not self._use_system_proxy():
            # Bilibili frequently rejects datacenter/proxy exits with HTTP 412.
            # Keep video probing/downloading direct by default; users can opt in
            # with BILIBILI_USE_SYSTEM_PROXY=1 or set BILIBILI_PROXY explicitly.
            opts["proxy"] = ""

        cookie_file = os.getenv("BILIBILI_COOKIE_FILE")
        if cookie_file:
            opts["cookiefile"] = cookie_file

        browser = os.getenv("BILIBILI_COOKIES_FROM_BROWSER")
        if browser:
            opts["cookiesfrombrowser"] = (browser.strip(),)

        for key, value in overrides.items():
            if value is not None:
                opts[key] = value
        return opts

    @staticmethod
    def _use_system_proxy() -> bool:
        value = os.getenv("BILIBILI_USE_SYSTEM_PROXY", "").strip().lower()
        return value in {"1", "true", "yes", "on"}

    @staticmethod
    def _extract_bvid(value: str) -> str:
        match = re.search(r"\b(BV[0-9A-Za-z]+)\b", value or "")
        return match.group(1) if match else ""

    def _extract_ugc_season_playlist(self, url: str, info: Optional[dict] = None) -> dict:
        bvid = ""
        if isinstance(info, dict):
            bvid = self._extract_bvid(info.get("id", "")) or self._extract_bvid(
                info.get("webpage_url", "")
            )
        bvid = bvid or self._extract_bvid(url)
        if not bvid:
            return {}
        try:
            api_url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
            headers = dict(self.DEFAULT_HEADERS)
            headers["Referer"] = f"https://www.bilibili.com/video/{bvid}/"
            response = httpx.get(
                api_url,
                headers=headers,
                timeout=20,
                trust_env=self._use_system_proxy(),
            )
            response.raise_for_status()
            payload = response.json()
            if payload.get("code") != 0:
                return {}
            return self._parse_ugc_season_result(payload.get("data") or {})
        except Exception as exc:
            logger.info(f"Bilibili UGC season fallback failed: {exc}")
            return {}

    @classmethod
    def _parse_ugc_season_result(cls, view_data: dict) -> dict:
        season = view_data.get("ugc_season") if isinstance(view_data, dict) else None
        if not isinstance(season, dict):
            return {}

        entries = []
        seen = set()
        for section in season.get("sections") or []:
            if not isinstance(section, dict):
                continue
            section_title = section.get("title", "")
            for episode in section.get("episodes") or []:
                if not isinstance(episode, dict):
                    continue
                arc = episode.get("arc") if isinstance(episode.get("arc"), dict) else {}
                bvid = episode.get("bvid") or arc.get("bvid") or ""
                aid = episode.get("aid") or arc.get("aid")
                if bvid:
                    unique_key = f"BV:{bvid}"
                    entry_url = f"https://www.bilibili.com/video/{bvid}/"
                elif aid:
                    unique_key = f"AV:{aid}"
                    entry_url = f"https://www.bilibili.com/video/av{aid}/"
                else:
                    continue
                if unique_key in seen:
                    continue
                seen.add(unique_key)

                title = episode.get("title") or arc.get("title") or f"第{len(entries) + 1}集"
                duration = episode.get("duration") or arc.get("duration") or 0
                entries.append(
                    {
                        "index": len(entries) + 1,
                        "title": title,
                        "duration": int(duration or 0),
                        "url": entry_url,
                        "bvid": bvid,
                        "aid": aid,
                        "section_title": section_title,
                    }
                )

        if len(entries) <= 1:
            return {}
        return {
            "is_playlist": True,
            "playlist_title": season.get("title") or view_data.get("title") or "合集",
            "entries": entries,
            "total": len(entries),
        }

    @staticmethod
    def _resolve_output_file(info: dict, target_dir: Path, ext: str) -> Path:
        requested = info.get("requested_downloads") or []
        for item in requested:
            filepath = item.get("filepath")
            if not filepath:
                continue
            path = Path(filepath)
            if path.suffix.lower() != f".{ext}":
                path = path.with_suffix(f".{ext}")
            if path.exists():
                return path

        title = info.get("title", "unknown")
        candidate = target_dir / f"{title}.{ext}"
        if candidate.exists():
            return candidate

        files = sorted(
            target_dir.glob(f"*.{ext}"),
            key=lambda file: file.stat().st_mtime,
            reverse=True,
        )
        return files[0] if files else candidate

    @staticmethod
    def _friendly_download_error(error: Exception) -> RuntimeError:
        message = str(error)
        lower = message.lower()
        if "failed to extract play info" in lower:
            return RuntimeError("B站解析失败：当前 yt-dlp 版本可能过期，请更新 yt-dlp。")
        if "http error 412" in lower or "precondition failed" in lower:
            return RuntimeError(
                "B站拒绝了本次请求(HTTP 412)。链接已自动清洗；如果仍失败，通常需要 cookies 或稍后重试。"
            )
        return RuntimeError(message)
