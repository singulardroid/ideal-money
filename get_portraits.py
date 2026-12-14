#!/usr/bin/env python3
"""Fetch the lead picture of each person's Wikipedia article into portraits/.

Run it from the ideal-money folder:

    python3 get_portraits.py

It asks Wikipedia for each article's main picture (free-licensed pictures only),
saves it as portraits/<name>.jpg, and writes portraits/CREDITS.md with the
author and licence of every picture, which most licences require you to show.

Uses only the Python standard library. If Pillow is installed
(pip install pillow) the pictures are also cropped square and shrunk to 400 px.
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request

PEOPLE = [
    # file name, Wikipedia article title
    ("newton", "Isaac Newton"),
    ("ricardo", "David Ricardo"),
    ("keynes", "John Maynard Keynes"),
    ("hayek", "Friedrich Hayek"),
    ("nash", "John Forbes Nash Jr."),
    ("back", "Adam Back"),
]

API = "https://en.wikipedia.org/w/api.php"
AGENT = "ideal-money-portraits/1.0 (personal project; one-off fetch)"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "portraits")
SIZE = 400


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def api(**params):
    params.update(format="json", formatversion="2", redirects="1")
    return json.loads(get(API + "?" + urllib.parse.urlencode(params)))


def strip_tags(text):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text or "")).strip()


def lead_image(title):
    """Name of the article's main picture. pilicense=free skips non-free ones."""
    data = api(action="query", titles=title, prop="pageimages",
               piprop="name", pilicense="free")
    pages = data.get("query", {}).get("pages", [])
    return pages[0].get("pageimage") if pages else None


def image_info(filename):
    data = api(action="query", titles="File:" + filename, prop="imageinfo",
               iiprop="url|extmetadata|mime", iiurlwidth="800")
    pages = data.get("query", {}).get("pages", [])
    info = (pages[0].get("imageinfo") or [None])[0] if pages else None
    if not info:
        return None
    meta = info.get("extmetadata", {})
    field = lambda k: strip_tags(meta.get(k, {}).get("value", ""))
    return {
        "thumb": info.get("thumburl") or info.get("url"),
        "page": info.get("descriptionurl", ""),
        "mime": info.get("mime", ""),
        "author": field("Artist") or "unknown",
        "licence": field("LicenseShortName") or "not stated",
        "licence_url": field("LicenseUrl"),
        "credit": field("Credit"),
    }


def save(raw, path):
    """Save as a square JPEG when Pillow is available, otherwise as downloaded."""
    try:
        from PIL import Image
        import io
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        w, h = im.size
        side = min(w, h)
        left = (w - side) // 2
        top = max(0, int((h - side) * 0.2))  # keep the head: crop nearer the top
        im = im.crop((left, top, left + side, top + side)).resize((SIZE, SIZE))
        im.save(path, "JPEG", quality=88)
        return "cropped to %d px" % SIZE
    except ImportError:
        if raw[:3] != b"\xff\xd8\xff":  # not a JPEG, and nothing here can convert it
            raise RuntimeError("picture is not a JPEG; run: pip3 install pillow")
        with open(path, "wb") as f:
            f.write(raw)
        return "saved as downloaded (install Pillow for square crops)"


def main():
    os.makedirs(OUT, exist_ok=True)
    credits = ["# Portrait credits", "",
               "Pictures fetched from Wikipedia / Wikimedia Commons.", ""]
    failed = []
    only = sys.argv[1:]  # optional: python3 get_portraits.py back
    for name, title in PEOPLE:
        if only and name not in only:
            continue
        try:
            filename = lead_image(title)
            if not filename:
                raise RuntimeError("no free main picture on the article")
            info = image_info(filename)
            if not info or not info["thumb"]:
                raise RuntimeError("no download address for " + filename)
            if not info["mime"].startswith("image/"):
                raise RuntimeError("unsupported file type " + info["mime"])
            raw = get(info["thumb"])
            how = save(raw, os.path.join(OUT, name + ".jpg"))
            print("ok   %-8s %s  [%s]  %s" % (name, filename, info["licence"], how))
            credits.append("- **%s** (`%s.jpg`): [%s](%s). Author: %s. Licence: %s%s" % (
                title, name, filename.replace("_", " "), info["page"], info["author"],
                info["licence"], " (%s)" % info["licence_url"] if info["licence_url"] else ""))
        except Exception as e:  # keep going so one failure does not stop the rest
            failed.append(name)
            print("FAIL %-8s %s: %s" % (name, title, e))
    path = os.path.join(OUT, "CREDITS.md")
    if only and os.path.exists(path):  # partial run: add to the existing credits
        with open(path, "a", encoding="utf-8") as f:
            f.write("\n".join(credits[4:]) + "\n")
    else:
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(credits) + "\n")
    print("\nCredits written to portraits/CREDITS.md")
    if failed:
        print("Not fetched: " + ", ".join(failed) +
              ". Those badges keep their initials; add a picture by hand if you have one.")
        sys.exit(1)


if __name__ == "__main__":
    main()
