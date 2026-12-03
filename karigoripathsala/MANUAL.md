# Karigori Pathsala yt-dlp plugin manual

This plugin lets yt-dlp accept Karigori Pathsala course and lesson URLs
directly. It reads the course outline from the public Karigori API,
reads lesson details from the authenticated Karigori API, and delegates
playback/download to the provider extractor (YouTube verified; Vimeo is
recognized defensively).

## Requirements

- yt-dlp
- ffmpeg, recommended because YouTube often serves separate audio and
  video streams that yt-dlp merges
- A Karigori Pathsala account enrolled in the course
- A Netscape-format `cookies.txt` exported from a logged-in browser
  session for `karigoripathsala.com`

Keep `cookies.txt` private. Do not commit it to git.

## Run from this repository

From the repository root:

```bash
PYTHONPATH="$PWD/karigoripathsala" yt-dlp --list-extractors | grep -i karigori
```

You should see `KarigoriPathsala` and `KarigoriPathsalaCourse`.

For permanent installation, put the `karigoripathsala/yt_dlp_plugins`
package on `PYTHONPATH` or in a yt-dlp plugin directory.

## Cookies

Export cookies for `karigoripathsala.com` from a browser where you are
logged in. The important cookie is named `token`. Browser exports may
percent-encode the token separator as `%7C`; the plugin decodes it
before sending the API `Authorization: Bearer ...` header.

If yt-dlp reports that Karigori returned no lesson data, export fresh
cookies. A new browser login can rotate the site token and invalidate
an older export.

If your cookie export is compressed, extract it first and pass the
extracted text file to `--cookies`.

## Check a lesson without downloading

```bash
PYTHONPATH="$PWD/karigoripathsala" yt-dlp \
  --simulate \
  --cookies cookies.txt \
  --print "%(extractor)s %(id)s %(title)s" \
  "https://www.karigoripathsala.com/my-courses/COURSE-SLUG/LESSON-SLUG"
```

## Download one lesson

```bash
PYTHONPATH="$PWD/karigoripathsala" yt-dlp \
  --cookies cookies.txt \
  "https://www.karigoripathsala.com/my-courses/COURSE-SLUG/LESSON-SLUG"
```

Smaller merged download example:

```bash
PYTHONPATH="$PWD/karigoripathsala" yt-dlp \
  --cookies cookies.txt \
  -f "bv*[height<=480]+ba/b[height<=480]" \
  --merge-output-format mp4 \
  "https://www.karigoripathsala.com/my-courses/COURSE-SLUG/LESSON-SLUG"
```

## List a course

```bash
PYTHONPATH="$PWD/karigoripathsala" yt-dlp \
  --simulate \
  --flat-playlist \
  --cookies cookies.txt \
  --print "%(id)s %(title)s" \
  "https://www.karigoripathsala.com/my-courses/COURSE-SLUG"
```

## Download a course

Use `--ignore-errors` for courses: a few Karigori items are broken on
the site itself and should be skipped instead of stopping the playlist.

```bash
PYTHONPATH="$PWD/karigoripathsala" yt-dlp \
  --cookies cookies.txt \
  --ignore-errors \
  -o "%(playlist_index)03d - %(title)s.%(ext)s" \
  "https://www.karigoripathsala.com/my-courses/COURSE-SLUG"
```

## Troubleshooting

- `Karigori Pathsala returned no lesson data`: cookies are missing,
  expired, rotated, or the account is not subscribed to the course.
  Export fresh cookies from a logged-in browser.
- `Requested format is not available`: list formats with `-F` and pick
  an available split format, for example `-f "133+139-1"`, with ffmpeg
  installed for merging.
- YouTube JavaScript runtime warning: install Deno if YouTube formats
  are missing in your environment.
- One lesson fails while neighbors work: the lesson may be broken on
  Karigori itself. For course downloads, keep `--ignore-errors` enabled.

## Notes

Karigori cookies only authenticate to Karigori's API. They do not make
private or restricted provider videos downloadable if YouTube or Vimeo
refuses to serve them to yt-dlp.
