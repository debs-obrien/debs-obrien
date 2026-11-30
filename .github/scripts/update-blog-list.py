#!/usr/bin/env python3
"""Refresh the README blog and YouTube lists, without showing the same thing twice.

YouTube: five long-form videos from the UULF uploads playlist, excluding
titles that contain "Coffee with Debbie" (case-insensitive). Those episodes
belong on the podcast, not in the video table.

Blog: three posts. A post is omitted when its URL contains
'coffee-with-debbie' or when its title matches a listed video title after
normalization. blog-post-workflow v1.9.8 has no exclude-by-title option,
so this script owns both lists.
"""

from __future__ import annotations

import html
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BLOG_FEED = "https://debbie.codes/feed.xml"
YOUTUBE_FEED = (
    "https://www.youtube.com/feeds/videos.xml?playlist_id=UULFrNvYFsT1L3WczE8AizDQ6g"
)
MAX_POSTS = 3
MAX_VIDEOS = 5
BLOCKED_VIDEO_IDS = {"A8Gu-ayw6dM", "yi8b55MLLlg"}
README = Path("README.md")
BLOG_START = "<!-- BLOG-POST-LIST:START -->"
BLOG_END = "<!-- BLOG-POST-LIST:END -->"
YT_START = "<!-- YOUTUBE-VIDEOS-LIST:START -->"
YT_END = "<!-- YOUTUBE-VIDEOS-LIST:END -->"
ATOM = {"atom": "http://www.w3.org/2005/Atom"}
YT = {"yt": "http://www.youtube.com/xml/schemas/2015"}
USER_AGENT = "debs-obrien-profile-readme-feeds/1.0"


def normalize(text: str) -> str:
    text = html.unescape(text or "")
    text = text.casefold()
    text = re.sub(r"[^\w\s]+", " ", text, flags=re.UNICODE)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def replace_block(text: str, start: str, end: str, inner: str) -> str:
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
        raise SystemExit(f"{start} markers missing or unbalanced in README.md")
    return text[: text.index(start)] + inner + text[text.index(end) + len(end) :]


def youtube_videos(payload: bytes) -> list[tuple[str, str, str]]:
    root = ET.fromstring(payload)
    videos: list[tuple[str, str, str]] = []
    for entry in root.findall("atom:entry", ATOM):
        title_el = entry.find("atom:title", ATOM)
        id_el = entry.find("yt:videoId", YT)
        title = (title_el.text or "").strip() if title_el is not None else ""
        video_id = (id_el.text or "").strip() if id_el is not None else ""
        if not title or not video_id:
            continue
        if video_id in BLOCKED_VIDEO_IDS:
            print(f"skip blocked video: {video_id}", file=sys.stderr)
            continue
        if "coffee with debbie" in title.casefold():
            print(f"skip podcast video: {title}", file=sys.stderr)
            continue
        link = f"https://www.youtube.com/watch?v={video_id}"
        videos.append((title, video_id, link))
        if len(videos) >= MAX_VIDEOS:
            break
    if len(videos) < MAX_VIDEOS:
        raise SystemExit(f"only found {len(videos)} long-form videos, wanted {MAX_VIDEOS}")
    return videos


def blog_items(payload: bytes) -> list[tuple[str, str]]:
    root = ET.fromstring(payload)
    items = []
    for item in root.findall("./channel/item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if title and link:
            items.append((title, link))
    if not items:
        raise SystemExit("no blog posts found in the RSS feed")
    return items


def should_skip_post(title: str, link: str, video_titles: set[str]) -> bool:
    if "coffee-with-debbie" in link.casefold():
        return True
    return normalize(title) in video_titles


def render_blog(posts: list[tuple[str, str]]) -> str:
    lines = [BLOG_START]
    for title, link in posts:
        lines.append(f"- [{html.escape(title, quote=False)}]({html.escape(link, quote=True)})")
    lines.append(BLOG_END)
    return "\n".join(lines)


def render_videos(videos: list[tuple[str, str, str]]) -> str:
    rows = [YT_START]
    for title, video_id, link in videos:
        safe_title = html.escape(title, quote=True)
        safe_link = html.escape(link, quote=True)
        rows.append(
            f'<tr><td width="30%"><a href="{safe_link}">'
            f'<img width="140px" src="https://i.ytimg.com/vi/{html.escape(video_id, quote=True)}/mqdefault.jpg" '
            f'alt="{safe_title}"></a></td>\n'
            f'<td><a href="{safe_link}">{html.escape(title, quote=False)}</a></td></tr>'
        )
    rows.append(YT_END)
    return "\n".join(rows)


def main() -> int:
    videos = youtube_videos(fetch(YOUTUBE_FEED))
    video_titles = {normalize(title) for title, _, _ in videos}

    posts: list[tuple[str, str]] = []
    for title, link in blog_items(fetch(BLOG_FEED)):
        if should_skip_post(title, link, video_titles):
            print(f"skip post: {title} ({link})", file=sys.stderr)
            continue
        posts.append((title, link))
        if len(posts) >= MAX_POSTS:
            break
    if len(posts) < MAX_POSTS:
        raise SystemExit(f"only found {len(posts)} unique blog posts, wanted {MAX_POSTS}")

    text = README.read_text(encoding="utf-8")
    updated = replace_block(text, YT_START, YT_END, render_videos(videos))
    updated = replace_block(updated, BLOG_START, BLOG_END, render_blog(posts))
    if updated == text:
        print("No feed list change")
        return 0
    README.write_text(updated, encoding="utf-8")
    print("Updated videos:")
    for title, video_id, link in videos:
        print(f"- {title} ({video_id}) {link}")
    print("Updated blog posts:")
    for title, link in posts:
        print(f"- {title} ({link})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
