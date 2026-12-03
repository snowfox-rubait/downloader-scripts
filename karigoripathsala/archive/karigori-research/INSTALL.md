# Installing and using the Karigori Pathsala yt-dlp plugin (research build)

Not submitted upstream. Requires yt-dlp and a Karigori Pathsala
account with course access.

## Install

```bash
python3 -m venv .venv
.venv/bin/pip install yt-dlp requests
```

Plugin discovery: yt-dlp loads plugins from `yt_dlp_plugins`
packages on the Python path. From this directory:

```bash
PYTHONPATH=. .venv/bin/yt-dlp --list-extractors | grep -i karigori
```

Expected: `karigoripathsala` and `karigoripathsala:course`.

For a permanent install, copy `yt_dlp_plugins/` into a directory on
yt-dlp's plugin path (e.g. `~/.config/yt-dlp/plugins/` on Linux, or
install the sample-plugin package layout with pip).

## Authentication

The site requires login. Export a Netscape-format `cookies.txt`
from your logged-in browser (a "cookies.txt" export extension), or
let yt-dlp read your browser profile:

```bash
PYTHONPATH=. .venv/bin/yt-dlp --cookies cookies.txt <lesson-url>
PYTHONPATH=. .venv/bin/yt-dlp --cookies-from-browser chrome <lesson-url>
```

Treat cookies.txt as a credential: never commit or share it.
Expired cookies produce a clear "requires login" error.

## Usage

Metadata only (no download):

```bash
PYTHONPATH=. .venv/bin/yt-dlp --cookies cookies.txt --simulate \
  --print "%(extractor)s %(id)s %(title)s" \
  "https://www.karigoripathsala.com/my-courses/<course>/<lesson>"
```

Course playlist (video items only; non-video items are skipped by
the lesson extractor):

```bash
PYTHONPATH=. .venv/bin/yt-dlp --cookies cookies.txt --simulate \
  --flat-playlist --print "%(playlist_index)s %(title)s" \
  "https://www.karigoripathsala.com/my-courses/<course>"
```

Downloading is standard yt-dlp behaviour once extraction succeeds;
only download material you are authorized to archive.

## Integration tests

```bash
.venv/bin/python integration_test.py                 # unauthenticated + delegation checks
.venv/bin/python integration_test.py --cookies cookies.txt   # + authenticated checks
.venv/bin/python -m unittest discover -s tests -v
```

## Known limitations

- API endpoints behind the client-side page load are unverified;
  extraction parses the fetched page payload. If the video ID only
  arrives via an API call the payload does not contain, extraction
  fails with "No embedded video found".
- One sampled video lesson's player failed to load in the browser;
  its provider is unverified.
- Non-video items (PDF, link, live-icon) are skipped, not extracted.
- Private or removed YouTube videos fail in the Youtube extractor,
  correctly.
- Username/password login inside yt-dlp is not supported; the site
  flow is identifier-first with a possible code step. Use cookies.
