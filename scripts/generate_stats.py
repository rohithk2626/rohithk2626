#!/usr/bin/env python3
"""Generate an animated GitHub profile stats GIF for rohithk2626."""
from __future__ import annotations
import io, json, os, random, sys, urllib.request, urllib.error, zipfile
from pathlib import Path
from collections import Counter
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "github-stats.gif"
FONT_DIR = ROOT / "assets" / "fonts"
FONT_DIR.mkdir(parents=True, exist_ok=True)
OUT.parent.mkdir(parents=True, exist_ok=True)
USERNAME = os.getenv("GITHUB_USERNAME", "rohithk2626")
TOKEN = os.getenv("GITHUB_TOKEN", "")
API = "https://api.github.com"


def request_json(url):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "rohithk2626-profile-stats"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def download_hubot_font():
    """Fetch the official Hubot Sans release and extract a desktop font."""
    existing = list(FONT_DIR.glob("*.ttf")) + list(FONT_DIR.glob("*.otf"))
    if existing:
        return existing[0]
    release = request_json("https://api.github.com/repos/github/hubot-sans/releases/latest")
    assets = release.get("assets", [])
    zip_assets = [a for a in assets if a.get("name", "").lower().endswith(".zip")]
    for asset in zip_assets:
        req = urllib.request.Request(asset["browser_download_url"], headers={"User-Agent": "profile-stats-font-fetch"})
        try:
            with urllib.request.urlopen(req, timeout=60) as response:
                data = response.read()
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                candidates = [n for n in archive.namelist() if n.lower().endswith((".ttf", ".otf")) and "hubot" in n.lower()]
                if candidates:
                    # Prefer a regular/semi-bold font over italic or narrow variants.
                    candidates.sort(key=lambda n: ("italic" in n.lower(), "narrow" in n.lower(), "regular" not in n.lower()))
                    name = candidates[0]
                    target = FONT_DIR / ("HubotSans" + Path(name).suffix.lower())
                    target.write_bytes(archive.read(name))
                    return target
        except Exception as exc:
            print(f"Could not read font asset {asset.get('name')}: {exc}", file=sys.stderr)
    raise RuntimeError("Could not find a TTF/OTF in the official Hubot Sans release assets. Add an official Hubot Sans .ttf/.otf file to assets/fonts and rerun.")


def get_stats():
    user = request_json(f"{API}/users/{USERNAME}")
    repos = []
    page = 1
    while True:
        batch = request_json(f"{API}/users/{USERNAME}/repos?type=owner&per_page=100&page={page}")
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    # Exclude forks from original-project star totals to avoid counting other people's work.
    original_repos = [r for r in repos if not r.get("fork")]
    stars = sum(r.get("stargazers_count", 0) for r in original_repos)
    forks = sum(r.get("forks_count", 0) for r in original_repos)
    language_counts = Counter(r.get("language") for r in original_repos if r.get("language"))
    top_languages = language_counts.most_common(3)
    return {
        "repos": user.get("public_repos", len(repos)),
        "followers": user.get("followers", 0),
        "stars": stars,
        "forks": forks,
        "languages": top_languages,
        "updated": __import__("datetime").datetime.utcnow().strftime("%d %b %Y UTC"),
    }


W, H = 1200, 560
BG = (7, 12, 24)
PANEL = (13, 23, 42)
BORDER = (35, 63, 98)
WHITE = (232, 241, 255)
MUTED = (135, 158, 190)
BLUE = (68, 160, 255)
CYAN = (68, 225, 230)
PURPLE = (148, 115, 255)


def load_font(path, size):
    return ImageFont.truetype(str(path), size=size)


def rounded(draw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def draw_center(draw, xy, text, font, fill):
    draw.text(xy, text, font=font, fill=fill, anchor="mm")


def make_frame(stats, font_path, progress, frame_index, total_frames):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # Subtle grid and decorative orbit points.
    for x in range(0, W, 48):
        d.line((x, 0, x, H), fill=(12, 22, 39), width=1)
    for y in range(0, H, 48):
        d.line((0, y, W, y), fill=(12, 22, 39), width=1)
    glow_x = int(930 + 55 * __import__("math").sin(frame_index * 2 * __import__("math").pi / total_frames))
    d.ellipse((glow_x-190, -170, glow_x+190, 210), fill=(12, 30, 66))
    # Header
    title_font = load_font(font_path, 48)
    sub_font = load_font(font_path, 20)
    label_font = load_font(font_path, 17)
    value_font = load_font(font_path, 48)
    small_font = load_font(font_path, 15)
    d.text((64, 48), "ROHITH KOTTE", font=title_font, fill=WHITE)
    d.text((66, 112), "GITHUB  /  ENGINEERING ACTIVITY", font=sub_font, fill=CYAN)
    d.line((64, 158, 1136, 158), fill=BORDER, width=2)
    # Small live indicator
    d.ellipse((1058, 69, 1072, 83), fill=CYAN)
    d.text((1082, 66), "LIVE PROFILE DATA", font=small_font, fill=MUTED)

    cards = [
        (64, 194, 578, 340, "PUBLIC REPOSITORIES", int(stats["repos"]), BLUE),
        (622, 194, 1136, 340, "FOLLOWERS", int(stats["followers"]), PURPLE),
        (64, 366, 578, 512, "TOTAL STARS", int(stats["stars"]), CYAN),
        (622, 366, 1136, 512, "TOTAL FORKS", int(stats["forks"]), BLUE),
    ]
    for x1, y1, x2, y2, label, value, accent in cards:
        rounded(d, (x1, y1, x2, y2), 22, PANEL, BORDER, 2)
        d.rounded_rectangle((x1+1, y1+1, x1+9, y2-1), radius=4, fill=accent)
        d.text((x1+30, y1+23), label, font=label_font, fill=MUTED)
        shown = int(value * progress)
        d.text((x1+30, y1+63), f"{shown:,}", font=value_font, fill=WHITE)
        # Animated progress underline / sweep.
        bar_left, bar_right = x1+30, x2-30
        d.rounded_rectangle((bar_left, y2-27, bar_right, y2-20), radius=4, fill=(26, 42, 64))
        fill_right = bar_left + int((bar_right-bar_left) * (0.18 + 0.82 * progress))
        d.rounded_rectangle((bar_left, y2-27, fill_right, y2-20), radius=4, fill=accent)
    # Language strip
    langs = stats.get("languages", [])
    language_text = "   •   ".join(f"{name}" for name, _ in langs) if langs else "No public language data yet"
    d.text((66, 526), f"TOP LANGUAGES:  {language_text}", font=small_font, fill=MUTED)
    d.text((1135, 526), stats["updated"], font=small_font, fill=MUTED, anchor="ra")
    # Animated corner pulse
    pulse = 4 + int(3 * (0.5 + 0.5 * __import__("math").sin(frame_index * 2 * __import__("math").pi / total_frames)))
    d.ellipse((1110-pulse, 38-pulse, 1110+pulse, 38+pulse), outline=CYAN, width=2)
    return img


def main():
    font_path = download_hubot_font()
    stats = get_stats()
    frames_n = 24
    frames = []
    for i in range(frames_n):
        # Ease-out count-up, then a subtle looping pulse.
        p = min(1.0, (i + 1) / 15.0)
        p = 1 - (1 - p) ** 3
        frames.append(make_frame(stats, font_path, p, i, frames_n))
    frames[0].save(OUT, save_all=True, append_images=frames[1:], duration=90, loop=0, optimize=True, disposal=2)
    print(f"Created {OUT}")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
