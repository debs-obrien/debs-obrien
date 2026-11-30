#!/usr/bin/env python3
"""Refresh the README blog list, skipping posts that already appear as videos.

A post is omitted when its URL contains 'coffee-with-debbie' (show notes
for a video episode) or when its title matches a YouTube long-form title
after normalization. blog-post-workflow v1.9.8 has no exclude-by-title
option, so this script owns the blog list.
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
README = Path("README.md")
START = "<!-- BLOG-POST-LIST:START -->"
END = "<!-- BLOG-POST-LIST:END -->"
ATOM = {"atom": "http://www.w3.org/2005/Atom"}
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


def youtube_titles(payload: bytes) -> set[str]:
    root = ET.fromstring(payload)
    titles = set()
    for entry in root.findall("atom:entry", ATOM):
        title_el = entry.find("atom:title", ATOM)
        if title_el is not None and title_el.text:
            titles.add(normalize(title_el.text))
    if not titles:
        raise SystemExit("no YouTube titles found in the long-form feed")
    return titles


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


def should_skip(title: str, link: str, video_titles: set[str]) -> bool:
    if "coffee-with-debbie" in link.casefold():
        return True
    return normalize(title) in video_titles


def render(posts: list[tuple[str, str]]) -> str:
    lines = [START]
    for title, link in posts:
        lines.append(f"- [{html.escape(title, quote=False)}]({html.escape(link, quote=True)})")
    lines.append(END)
    return "\n".join(lines)


def main() -> int:
    video_titles = youtube_titles(fetch(YOUTUBE_FEED))
    chosen: list[tuple[str, str]] = []
    for title, link in blog_items(fetch(BLOG_FEED)):
        if should_skip(title, link, video_titles):
            print(f"skip: {title} ({link})", file=sys.stderr)
            continue
        chosen.append((title, link))
        if len(chosen) >= MAX_POSTS:
            break
    if len(chosen) < MAX_POSTS:
        raise SystemExit(f"only found {len(chosen)} unique blog posts, wanted {MAX_POSTS}")

    text = README.read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise SystemExit("BLOG-POST-LIST markers missing or unbalanced in README.md")
    updated = text[: text.index(START)] + render(chosen) + text[text.index(END) + len(END) :]
    if updated == text:
        print("No blog list change")
        return 0
    README.write_text(updated, encoding="utf-8")
    print("Updated blog list:")
    for title, link in chosen:
        print(f"- {title} ({link})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
