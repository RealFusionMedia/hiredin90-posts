# hiredin90-posts

Posts carousels to Instagram **@hiredin90** through Meta's official Graph API (v27.0).
Everything runs in GitHub Actions, so no laptop is needed.

## How to post

1. Make a folder `posts/YYYY-MM-DD/` with:
   - `slide1.png` … `slideN.png` (2–20 slides; PNG, JPG or WEBP; 1080x1350 is best)
   - `caption.txt` (≤ 2,200 characters, ≤ 30 hashtags)
2. Commit and push it to `main`. **Pushing a new folder to `posts/` publishes it.**

Only push to `posts/` after the post has been approved. Work in progress goes in `drafts/`, which never triggers a post.
For a second post on the same day, use `posts/2026-11-29-b/`.

**Manual trigger** (to re-run, or for a folder already in the repo):

```bash
gh workflow run post.yml -R RealFusionMedia/hiredin90-posts -f folder=posts/2026-11-29
# Check everything without publishing:
gh workflow run post.yml -R RealFusionMedia/hiredin90-posts -f folder=drafts/test -f dry_run=true
```

Use either a push or a manual trigger, not both. If both happen anyway, the second run sees `published.json` and skips the folder.

## What the workflow does

1. Converts the slides to 1080x1350 sRGB JPEGs. Slides that aren't 4:5 are padded, never cropped.
2. Deploys them to GitHub Pages (`https://realfusionmedia.github.io/hiredin90-posts/...`) so Instagram can fetch them.
3. Creates one item container per slide (`is_carousel_item=true`), then a `CAROUSEL` container with the caption.
4. Polls each container until it is `FINISHED`.
5. Calls `media_publish`, then writes `posts/<date>/published.json` with the permalink. The permalink is also shown in the run summary.

Any Meta error fails the run with Meta's own message, code and `fbtrace_id`.

## Meta limits (from Meta's docs, checked 2026-11-29)

| Limit | Value |
|---|---|
| Slides per carousel | 20 maximum, 2 minimum |
| API-published posts | 100 per rolling 24 hours for @hiredin90 (live quota from the API, 2026-11-29; some Meta pages still say 50). A carousel counts as 1. |
| Containers created | 400 per rolling 24 hours |
| Image | JPEG, ≤ 8 MB, aspect ratio between 4:5 and 1.91:1 |
| Carousel crop | Every slide is cropped to the first slide's ratio |

Sources: [content publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing/), [IG user media](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/media), [publishing limit](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/content_publishing_limit).

The workflow checks the quota before every post and stops if it is used up.

## Token

The token lives only in the GitHub secret `META_TOKEN`. It is a **System User** token from Meta Business Settings ("Mr Cyber" business) and is set to never expire. The workflow turns it into a Page token at run time.

**Rotate it** (if it leaks or stops working):

1. In [business.facebook.com/settings](https://business.facebook.com/settings), go to **Users → System users**, pick `hiredin90-poster`, then click **Generate new token**.
2. Choose the app `Hiredin90 Posting`, set the expiry to **Never**, and tick only `instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`, `business_management` and `ads_read`.
3. Copy the token, then in a terminal run `gh secret set META_TOKEN -R RealFusionMedia/hiredin90-posts` and paste it when asked.
4. Back in Business Settings, open the system user's **⋯** menu and revoke the old token.
5. Check the new token with a dry run (see above).

## Note

This repo is **public**, because free GitHub Pages needs a public repo. Anything pushed here can be seen before it posts.

## Making the slides

Every slide is rendered from `template/card.html` with `template/render.py`, so the look never changes. The folder also holds `logo.png` and the `Inter.woff2` font.

```bash
pip install playwright Pillow && python -m playwright install chromium
# slides.json is a list of slides; each slide is a list of lines (one paragraph per line)
python template/render.py posts/2026-11-30/slide slides.json
# -> posts/2026-11-30/slide1.png ... plus slide-carousel-preview.png (a grid for review; delete it before pushing)
```
