#!/usr/bin/env python3
"""Spirited Pairs site updater.

Pulls the channel's videos from YouTube, keeps a growing archive in
data/videos.json, and writes site/data.json, which the web page renders.

  python3 update.py            # normal run (RSS feed: newest 15 videos)
  YOUTUBE_API_KEY=... python3 update.py   # full sync of every upload

Standard library only: runs on a stock Raspberry Pi OS install.
"""
import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(ROOT, "config.json")
ARCHIVE = os.path.join(ROOT, "data", "videos.json")
OUTPUT = os.path.join(ROOT, "site", "data.json")

UA = "Mozilla/5.0 (compatible; SpiritedPairsSite/1.0)"
NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}


def log(msg):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{stamp}] {msg}", flush=True)


def http_get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def write_if_changed(path, text):
    """Write atomically, and only when the content differs. Returns True if written."""
    try:
        with open(path, encoding="utf-8") as f:
            if f.read() == text:
                return False
    except FileNotFoundError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)
    return True


def resolve_channel_id(cfg, archive):
    yt = cfg.get("youtube", {})
    cid = yt.get("channel_id") or archive.get("channel_id")
    if cid:
        return cid
    handle = yt.get("handle", "").lstrip("@")
    if not handle:
        raise SystemExit("config.json needs youtube.channel_id or youtube.handle")
    html = http_get("https://www.youtube.com/@" + urllib.parse.quote(handle)).decode("utf-8", "replace")
    m = re.search(r'"externalId":"(UC[\w-]{22})"', html) or re.search(r"channel_id=(UC[\w-]{22})", html)
    if not m:
        raise SystemExit(f"Could not find the channel ID for @{handle}; set youtube.channel_id in config.json")
    return m.group(1)


def fetch_rss(cid):
    """Newest 15 uploads, no API key needed."""
    root = ET.fromstring(http_get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"))
    videos = []
    for e in root.findall("atom:entry", NS):
        vid = e.findtext("yt:videoId", default="", namespaces=NS)
        if not vid:
            continue
        link = e.find("atom:link", NS)
        href = link.get("href", "") if link is not None else ""
        desc = e.findtext("media:group/media:description", default="", namespaces=NS)
        videos.append({
            "id": vid,
            "title": e.findtext("atom:title", default="", namespaces=NS).strip(),
            "published": e.findtext("atom:published", default="", namespaces=NS),
            "description": desc.strip(),
            "is_short": "/shorts/" in href,
        })
    return videos


def fetch_api(cid, key):
    """Every public upload, via the YouTube Data API (about 1 quota unit per 50 videos)."""
    playlist = "UU" + cid[2:]
    videos, token = [], None
    while True:
        q = {"part": "snippet,contentDetails", "playlistId": playlist, "maxResults": 50, "key": key}
        if token:
            q["pageToken"] = token
        data = json.loads(http_get("https://www.googleapis.com/youtube/v3/playlistItems?" + urllib.parse.urlencode(q)))
        for item in data.get("items", []):
            s, cd = item.get("snippet", {}), item.get("contentDetails", {})
            published = cd.get("videoPublishedAt")
            if not published:  # private or deleted
                continue
            videos.append({
                "id": cd.get("videoId") or s["resourceId"]["videoId"],
                "title": s.get("title", "").strip(),
                "published": published,
                "description": s.get("description", "").strip(),
            })
        token = data.get("nextPageToken")
        if not token:
            return videos


def merge(archive, fresh, full_sync):
    by_id = {v["id"]: v for v in archive.get("videos", [])}
    if full_sync:
        fresh_ids = {v["id"] for v in fresh}
        for vid in [v for v in by_id if v not in fresh_ids]:
            log(f"removed (no longer public): {vid}")
            del by_id[vid]
    for v in fresh:
        if v["id"] not in by_id:
            log(f"new video: {v['title']}")
        merged = dict(by_id.get(v["id"], {}))
        merged.update({k: val for k, val in v.items() if val is not None})
        by_id[v["id"]] = merged
    return sorted(by_id.values(), key=lambda v: v.get("published", ""), reverse=True)


def categorize(video, cfg):
    text = video.get("title", "").lower()
    for cat in cfg.get("categories", []):
        if any(word.lower() in text for word in cat.get("match", [])):
            return cat["name"]
    return cfg.get("default_category", "Videos")


def build_output(cfg, videos):
    hidden = set(cfg.get("hidden_videos", []))
    overrides = cfg.get("video_overrides", {})
    out = []
    for v in videos:
        if v["id"] in hidden or (cfg.get("hide_shorts") and v.get("is_short")):
            continue
        item = {
            "id": v["id"],
            "title": v.get("title", ""),
            "published": v.get("published", ""),
            "description": v.get("description", "")[:600],
            "is_short": bool(v.get("is_short")),
        }
        item["category"] = categorize(item, cfg)
        item.update(overrides.get(v["id"], {}))
        out.append(item)
    featured = cfg.get("featured_video") or (out[0]["id"] if out else "")

    # Never publish the contact address as plain text: email harvesters scan pages and
    # JSON for anything shaped like an address. The page reassembles it on click.
    site = dict(cfg.get("site", {}))
    email = site.pop("contact_email", "").strip()
    contact = None
    if "@" in email:
        user, domain = email.split("@", 1)
        contact = [domain[::-1], user[::-1]]

    return {
        "site": site,
        "contact": contact,
        "social": cfg.get("social", {}),
        "channel_url": "https://www.youtube.com/" + cfg.get("youtube", {}).get("handle", ""),
        "featured": featured,
        "videos": out,
    }


def main():
    cfg = load_json(CONFIG, None)
    if cfg is None:
        raise SystemExit(f"Missing {CONFIG}")
    archive = load_json(ARCHIVE, {"videos": []})
    cid = resolve_channel_id(cfg, archive)

    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    fresh, full_sync = [], False
    try:
        if key:
            fresh, full_sync = fetch_api(cid, key), True
            log(f"API sync: {len(fresh)} public videos")
        else:
            fresh = fetch_rss(cid)
            log(f"RSS: {len(fresh)} recent videos")
    except (urllib.error.URLError, ET.ParseError, json.JSONDecodeError, OSError) as err:
        # Keep serving what we already have; try again next run.
        log(f"fetch failed, keeping existing data: {err}")

    videos = merge(archive, fresh, full_sync) if fresh else archive.get("videos", [])

    archive_text = json.dumps({"channel_id": cid, "videos": videos}, indent=2, ensure_ascii=False) + "\n"
    if write_if_changed(ARCHIVE, archive_text):
        log(f"archive updated ({len(videos)} videos)")

    site_text = json.dumps(build_output(cfg, videos), indent=1, ensure_ascii=False) + "\n"
    if write_if_changed(OUTPUT, site_text):
        log("site/data.json updated")
    else:
        log("no changes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
