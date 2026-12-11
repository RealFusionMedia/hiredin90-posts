"""Publish one prepared post folder to Instagram as a carousel (Meta Graph API).

Usage: python scripts/publish.py posts/2026-11-29 [--dry-run]
Env:   META_TOKEN (secret), IG_USER_ID, FB_PAGE_ID, PAGES_BASE_URL, GRAPH_VERSION

Steps: carousel item containers -> CAROUSEL container -> poll FINISHED ->
media_publish -> permalink -> posts/<date>/published.json.
--dry-run does everything except media_publish (nothing goes live).
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

GRAPH = f"https://graph.facebook.com/{os.environ.get('GRAPH_VERSION', 'v27.0')}"
IG_USER_ID = os.environ["IG_USER_ID"]
PAGE_ID = os.environ["FB_PAGE_ID"]
BASE_URL = os.environ["PAGES_BASE_URL"].rstrip("/")
TOKEN = os.environ.get("META_TOKEN", "").strip()


class GraphError(Exception):
    pass


def fail(msg):
    print(f"::error::{msg}")
    sys.exit(1)


def call(method, path, token, **params):
    params["access_token"] = token
    data = urllib.parse.urlencode(params).encode()
    url = f"{GRAPH}/{path}"
    if method == "GET":
        req = urllib.request.Request(f"{url}?{data.decode()}")
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        try:
            err = json.loads(body).get("error", {})
            msg = (f"Meta API error on {method} /{path.split('?')[0]}: "
                   f"{err.get('message')} | type={err.get('type')} code={err.get('code')} "
                   f"subcode={err.get('error_subcode')} | "
                   f"{err.get('error_user_title') or ''} {err.get('error_user_msg') or ''} | "
                   f"fbtrace_id={err.get('fbtrace_id')}")
        except ValueError:
            msg = f"Meta API HTTP {e.code} on {method} /{path}: {body[:500]}"
        raise GraphError(msg) from None


def wait_for_urls(urls, timeout=300):
    """GitHub Pages can take a minute to serve a new deploy."""
    deadline = time.time() + timeout
    pending = list(urls)
    while pending and time.time() < deadline:
        still = []
        for u in pending:
            try:
                req = urllib.request.Request(u, method="HEAD")
                with urllib.request.urlopen(req, timeout=20) as r:
                    if r.status != 200 or "image/jpeg" not in r.headers.get("Content-Type", ""):
                        still.append(u)
            except Exception:
                still.append(u)
        pending = still
        if pending:
            time.sleep(10)
    if pending:
        fail(f"Slide images are not publicly reachable yet: {pending[0]}")
    print(f"All {len(urls)} slide URLs are live on GitHub Pages")


def wait_finished(container_id, token, label, timeout=300, every=10):
    deadline = time.time() + timeout
    while True:
        r = call("GET", container_id, token, fields="status_code,status")
        code = r.get("status_code")
        if code in ("FINISHED", "PUBLISHED"):
            return
        if code in ("ERROR", "EXPIRED"):
            raise GraphError(f"{label} container {container_id} is {code}: {r.get('status')}")
        if time.time() > deadline:
            raise GraphError(f"{label} container {container_id} still {code} after {timeout}s")
        time.sleep(every)


def page_token(user_token):
    """Use the Page token derived from the System User token (never expires either)."""
    try:
        r = call("GET", PAGE_ID, user_token, fields="access_token,name")
        tok = r.get("access_token")
        if tok:
            print(f"::add-mask::{tok}")
            print(f"Using Page token for '{r.get('name')}'")
            return tok
    except GraphError as e:
        print(f"::warning::Could not get a Page token, using the System User token. {e}")
    return user_token


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    if len(args) != 1:
        fail("usage: publish.py <folder> [--dry-run]")
    if not TOKEN:
        fail("META_TOKEN secret is not set. Add it under Settings > Secrets and variables > Actions.")
    folder = Path(args[0].strip("/"))
    out = folder / "published.json"
    if out.exists() and not dry:
        print(f"::notice::{folder} was already published ({json.loads(out.read_text()).get('permalink')}). Skipping.")
        return

    caption = (folder / "caption.txt").read_text(encoding="utf-8").strip()
    slides = sorted((Path("_site") / folder).glob("slide*.jpg"),
                    key=lambda p: int(p.stem.replace("slide", "")))
    urls = [f"{BASE_URL}/{folder.as_posix()}/{p.name}" for p in slides]

    try:
        token = page_token(TOKEN)
        acct = call("GET", IG_USER_ID, token, fields="username,media_count")
        print(f"Instagram account: @{acct.get('username')} ({acct.get('media_count')} posts)")
        quota = call("GET", f"{IG_USER_ID}/content_publishing_limit", token,
                     fields="quota_usage,config")
        q = (quota.get("data") or [{}])[0]
        used, total = q.get("quota_usage"), (q.get("config") or {}).get("quota_total")
        print(f"Publishing quota used in last 24h: {used}/{total}")
        if used is not None and total and used >= total:
            fail(f"Daily publishing limit reached ({used}/{total}). Try again later.")

        wait_for_urls(urls)

        children = []
        if len(urls) == 1:  # single-image post (e.g. the $100K vs $200K comparison): no carousel wrapper
            r = call("POST", f"{IG_USER_ID}/media", token, image_url=urls[0], caption=caption)
            children.append(r["id"])
            carousel = r["id"]
            wait_finished(carousel, token, "Image")
            print(f"Single image container {carousel} FINISHED")
        for i, u in enumerate(urls if len(urls) > 1 else [], 1):
            r = call("POST", f"{IG_USER_ID}/media", token, image_url=u, is_carousel_item="true")
            children.append(r["id"])
            print(f"Slide {i}: item container {r['id']}")
        for i, c in enumerate(children, 1):
            wait_finished(c, token, f"Slide {i}")
        if len(urls) > 1:
            print("All slide containers FINISHED")
            r = call("POST", f"{IG_USER_ID}/media", token, media_type="CAROUSEL",
                     children=",".join(children), caption=caption)
            carousel = r["id"]
            print(f"Carousel container {carousel}")
            wait_finished(carousel, token, "Carousel")
            print("Carousel container FINISHED")

        if dry:
            print("::notice::DRY RUN passed: token, account, images and containers all OK. Nothing was published.")
            return

        r = call("POST", f"{IG_USER_ID}/media_publish", token, creation_id=carousel)
        media_id = r["id"]
        result = {"media_id": media_id, "permalink": None,
                  "published_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  "slides": len(children)}
        out.write_text(json.dumps(result, indent=2) + "\n")  # write first: guards against double posts
        try:
            result["permalink"] = call("GET", media_id, token, fields="permalink").get("permalink")
            out.write_text(json.dumps(result, indent=2) + "\n")
        except GraphError as e:
            print(f"::warning::Published, but could not read the permalink: {e}")
        print(f"::notice::PUBLISHED {result['permalink'] or media_id}")
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a") as f:
                f.write(f"### Posted to Instagram\n{folder}: {result['permalink'] or media_id}\n")
    except GraphError as e:
        fail(str(e))


if __name__ == "__main__":
    main()
