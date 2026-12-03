# Karigori Pathsala yt-dlp research

Proof of concept for extracting video URLs from Karigori Pathsala
lessons and delegating downloads to yt-dlp's existing YouTube
extractor. See REPORT.md for findings and evidence.

## Run

```bash
python3 -m venv .venv && .venv/bin/pip install requests yt-dlp
# Export cookies.txt from your logged-in browser session first.
.venv/bin/python discovery.py --cookies cookies.txt \
  "https://www.karigoripathsala.com/my-courses/<course-slug>/<lesson-slug>"
.venv/bin/python discovery.py --cookies cookies.txt --course \
  "https://www.karigoripathsala.com/my-courses/<course-slug>"
.venv/bin/python -m unittest discover -s tests -v
```

`--course` builds a playlist: video items in course order with
titles, plus a `skipped` list (PDF/link/live items, fetch failures)
with reasons. `yt_dlp_plugins/extractor/karigoripathsala.py` is the
upstream-shaped plugin extractor; no PR has been submitted.

The lesson command prints a `url_transparent` JSON result whose `url`
can be passed to yt-dlp directly:

```bash
yt-dlp "https://www.youtube.com/watch?v=<video-id>"
```

Never commit cookies.txt or share it; it is a session credential.
