# Karigori Pathsala yt-dlp extractor

A yt-dlp extractor plugin for [Karigori Pathsala](https://www.karigoripathsala.com/)
course lessons, plus the research archive used to reverse-engineer the
site's delivery API.

## How it works

- Course outline: `GET https://api.karigoripathsala.com/api/courses/{slug}`
  (public) returns sections with typed contents (`video`, `pdf`, `link`,
  `live`) but no video data.
- Lesson detail: `GET .../api/content/{slug}` requires auth and returns
  `video: {source, link, embedded}`. The extractor delegates to the
  provider's own yt-dlp extractor (YouTube verified; Vimeo recognized
  defensively) via a transparent URL result.
- Auth: the site keeps its API token in a cookie named `token` and sends
  it as `Authorization: Bearer <token>`. Export cookies from a logged-in
  browser and pass them with `--cookies`. Browser exports percent-encode
  the token's `|` separator as `%7C`; the extractor URL-decodes it.

## Manual

See [`MANUAL.md`](MANUAL.md) for installation, cookie export, lesson
and course commands, and troubleshooting.

## Usage (plugin)

```bash
PYTHONPATH=karigoripathsala yt-dlp --cookies cookies.txt \
  "https://www.karigoripathsala.com/my-courses/{course}/{lesson}"
PYTHONPATH=karigoripathsala yt-dlp --cookies cookies.txt --flat-playlist \
  "https://www.karigoripathsala.com/my-courses/{course}"
```

## Layout

- `yt_dlp_plugins/extractor/karigoripathsala.py` — the extractor plugin.
- `archive/karigori-research/` — research scripts, API probes, report,
  and tests. Cookies and resolved-link outputs are intentionally excluded.

## Status

Verified against the live site on 2026-12-03: course playlist extraction,
unauthenticated error handling, authenticated lesson resolution
(154 of 157 enrolled videos resolved; 3 items are broken on the site
itself and are skipped per-item), and final authenticated plugin
verification (lesson extraction delegates to YouTube, course playlist
lists 148 video entries, integration checks pass 8/8), and an actual
yt-dlp media download test. This is distributed as a yt-dlp plugin.
