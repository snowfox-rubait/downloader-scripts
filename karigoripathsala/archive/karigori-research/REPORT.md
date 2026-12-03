# Karigori Pathsala course delivery: findings for a yt-dlp extractor

Date: 2026-12-03. Method: authorized browser session on one enrolled
lesson; no video downloaded, no access controls bypassed, no
credentials recorded.

## Verdict

1. **Verdict:** Conditional accept. Build `KarigoriPathsalaIE` as a
   thin delegating extractor to yt-dlp's `Youtube` extractor. Reject
   the Vimeo hypothesis and any Vimeo delegation.
2. **Why:** The lesson player is a YouTube embed inside a custom
   wrapper; there is no Vimeo, Bunny, Spaces, HLS, DASH, or MP4
   evidence on the site layer. Failure modes for a naive extractor:
   (a) the page loads client-side, so raw HTML may not contain the
   embed until the data payload arrives; (b) course items mix video,
   PDF, link, and live types under one URL pattern, so a playlist
   extractor must probe each item; (c) unauthenticated requests
   redirect to login, so the extractor must surface a clear
   cookies-required error instead of a parse failure.
3. **Established alternative:** yt-dlp's `Youtube` extractor already
   handles formats, captions, and download for the delegated URL.
   Reimplementing YouTube extraction inside a site extractor would
   duplicate maintained code and break on YouTube changes.
   Tradeoff: delegation inherits YouTube's availability rules (a
   video made private or region-blocked fails in the Youtube
   extractor, correctly).
4. **What would change the verdict:** Evidence that some lessons use
   a different provider (per-lesson provider field), or that the
   embed requires a signed/referrer-restricted URL the Youtube
   extractor cannot resolve from the bare video ID.

## Findings

### Video hosting: YouTube

- The player area contains an iframe whose content is a "YouTube
  Video Player" with "Watch on YouTube", a "Copy link" button, and
  channel "Dream EduCare" (youtube.com/@dreameducare-bd).
- Example lesson video ID: `NhhwoTlhAa0`
  (`https://www.youtube.com/watch?v=NhhwoTlhAa0`), duration 1:16:28;
  playback advanced normally inside the embed.
- The iframe src is
  `https://www.youtube-nocookie.com/embed/NhhwoTlhAa0` with native
  controls disabled (`controls=0`, `disablekb=1`), the iframe JS API
  enabled (`enablejsapi=1`), and `customControls=true` /
  `noCookie=true` parameters. A custom wrapper adds Play/Pause,
  Seek, Mute/Volume, Settings, fullscreen, and previous/next
  controls around it. Inference: the parameter style matches a
  Plyr-style YouTube provider wrapper driven via the iframe API;
  this is inferred from the embed, not read from bundle code.
- No `<video>` element, `.m3u8`, `.mpd`, or `.mp4` URL exists in the
  lesson page DOM. Delivery format inside YouTube's cross-origin
  player was not observed and does not need to be: the Youtube
  extractor owns that layer.
- IDM "Vimeo" detections: no Vimeo URL of any kind (embed, player
  asset, manifest, segment) appeared. The Vimeo hypothesis is
  rejected for this lesson; IDM was likely matching generic player
  assets or another page. Nothing Vimeo-shaped exists to pass to
  yt-dlp's Vimeo extractor.

### Authentication

- Unauthenticated lesson requests redirect to
  `/auth/login?next=/my-courses/...` (phone or email, then
  password/code step). After sign-in the site returns via `next`.
- Session is browser-cookie based from the user's perspective;
  cookie names, CSRF presence, and any Authorization scheme are
  **unverified** (inspection tools had no cookie/header access).
- For yt-dlp this maps to standard cookie support
  (`--cookies` / `--cookies-from-browser`); the extractor should
  detect the login redirect and raise an error telling the user to
  supply cookies. Username/password login inside the extractor is
  not recommended: the flow is identifier-first with a possible
  code step, which yt-dlp's `_perform_login` handles poorly.

### Course structure

- URL pattern: `/my-courses/{course-slug}` for the course,
  `/my-courses/{course-slug}/{item-slug}` for items.
- The course page shows a 1:34 intro video and a "Course content"
  panel: 19 collapsible sections, scrollable, no pagination
  observed. One section ("DC Machine - New Class(2025)") holds 17
  ordered items mixing video lessons, PDFs, link items, and live
  items, distinguished only by icon.
- Item type is therefore not derivable from the URL. A playlist
  extractor must fetch each item and keep only those exposing a
  YouTube embed, or use an API type field if one is confirmed.

### Lesson-to-video mechanism

Lesson page (authenticated) → client-side data load → YouTube embed
iframe with video ID → playback inside YouTube's player. The only
video URL the site exposes is the YouTube reference. Extraction is
thus: fetch lesson with session cookies, find the YouTube ID
(embed/watch/youtu.be/`videoId` patterns, including embedded JSON
payloads), return a transparent URL result to `Youtube`.

### Multi-lesson verification (2026-12-03, second pass)

Five video lessons across four sections loaded successfully; every
one used YouTube via `www.youtube-nocookie.com/embed/{id}` with
`controls=0` and `enablejsapi=1`:

| Item slug | Section | Video ID |
|---|---|---|
| odhzay-prthmpart-2dwiteey | DC Machine | NhhwoTlhAa0 |
| odhzay-trriteey-cturth-pncm | DC Machine | Gp0yEd5XKSc |
| odhzay-prthm-ebng-dwiteeypart-1-1 | Digital Electronics | PDFpbUpzsMU |
| odhzay-dwiteeypart-1-1 | Applied Mechanics | 9AFE-iWJiKM |
| odhzay-trriteeypart-1-1 | Electrical Installation | Qooaywqd0bM |

Minor parameter differences after player init (extra
`forigin`/`aoriginsup`/`vf`) are inferred to be the YouTube player
rewriting its own iframe src, not different site configuration.

Non-video items verified: a PDF item renders an inline paged
document viewer (13 pages); a link item shows a Resource Link card
to a Google Drive file; a live-icon item actually renders the same
document viewer (7 pages of notes), not a stream. No alternative
provider or unusual embed appeared in any sampled item.

Failing lesson (`odhzay-prthmpart-1`): re-checked with ~3 minutes
of waits plus a reload. The outline marks it as a video item, but
the whole lesson-content area stays blank — even the title never
renders, and no error text, document viewer, or link card appears.
Neighbors in the same section load normally at the same time. This
is a persistent, item-specific failure of the lesson-detail data
itself, not a different content type and not a brief transient
(three identical failures over ~15 minutes). Whether the cause is
a temporary server-side problem or permanently broken video data
for this item is indeterminate without network visibility; its
provider and video ID remain unverified. Extractor implication:
treat a lesson page with no video and no title as a per-item
failure to skip/report, not a playlist-fatal error.

### API/data flow: partially verified

The lesson page renders a shell with a loading spinner, then the
course outline, then the player — separate client-side data steps.
On a second lesson the outline loaded while the player area stayed
a skeleton for over 60 seconds across a reload, evidencing that
lesson/video data is fetched separately from the outline and that
this lesson-detail load was stalled at the time. Course thumbnails
and avatars live on DigitalOcean Spaces (sgp1, `courses/` and
`users/` paths) — image storage only.

Exact endpoint paths, methods, and response shapes were initially
unverified because the inspection browser could not reach page
source, bundles, or network traffic. That gap was closed on
2026-12-03 from test LXC 260 on snowfox by fetching the public
Nuxt bundles directly (probe scripts `api_probe*.py`):

- Frontend: Nuxt (Vue), `/_nuxt/` assets, `__NUXT_DATA__` payload;
  runtime config `apiBaseUrl: https://api.karigoripathsala.com/api/`.
  The player is Plyr (bundle includes `cdn.plyr.io` and Plyr's
  YouTube/Vimeo/HTML5 providers) over a youtube-nocookie iframe.
- API client: ofetch `$fetch` with `Authorization: Bearer <token>`
  and `Accept: application/json`. The token lives in a cookie named
  `token` (7-day, secure), so a browser cookies.txt export carries
  it. Auth endpoints: `GET check-user?email=|phone=`,
  `POST login`, `POST send-phone-otp`, `POST login-with-otp`,
  `POST register`.
- `GET courses/{course-slug}` (public): returns `sections[]` with
  nested `sections[]` and `contents[]` of
  `{id, course_id, section_id, slug, title, type, paid,
  available_from}`; types are `video`, `pdf`, `link`, `live`
  (example course: 19 sections, 233 contents, 148 videos). The
  outline carries no video data.
- `GET content/{content-slug}` (auth required; unauthenticated
  returns 403 "Not subscribed"): lesson object with
  `video: {source, link, embedded}` — source `youtube` carries the
  YouTube link in `link`, source `embedded` carries embed HTML in
  `embedded`.
- The POC and plugin now use this API as the primary path, with
  HTML parsing kept as fallback. Integration results on LXC 260:
  13 unit tests pass; unauthenticated/empty-cookie rejection,
  public outline, YouTube metadata, and plugin delegation all
  pass. Authenticated checks still await a user-exported
  cookies.txt.

## Proof of concept

`discovery.py` fetches a lesson with a user-exported cookies file,
extracts the YouTube ID, and prints:

```json
{"_type": "url_transparent", "url": "https://www.youtube.com/watch?v=NhhwoTlhAa0", "ie_key": "Youtube", "id": "NhhwoTlhAa0", ...}
```

Run instructions are in README.md. The POC now includes course
playlist discovery (`playlist.py`): it probes each item, keeps
video items in course order with titles, and reports skipped
non-video items with reasons. Provider detection is data-driven
(YouTube verified; Vimeo recognized defensively). 12 tests pass,
covering parsers, playlist filtering, fetch failures, missing
video IDs, and delegation.

yt-dlp delegation test: yt-dlp 2026.11.23 was installed in the
research venv. A live `--simulate` run on the extracted watch URL
selected the Youtube extractor (`[youtube]` in its output) but
metadata retrieval failed in this sandbox with a certificate
verification error, then a read timeout on retry — an environment
egress limitation, not an extractor failure. Offline, the plugin
extractor in `yt_dlp_plugins/extractor/karigoripathsala.py`
produces a `url_transparent` result from a fixture lesson page and
yt-dlp's `YoutubeIE.suitable()` accepts the emitted URL; both are
covered by tests. No course material was downloaded.

Remaining limit: the live authenticated fetch was not executed
from the POC, because session cookies live in the browser/vault
and are not exportable to the script. The POC needs a
user-exported cookies file, and if the video ID only arrives via
the unverified API call, the HTML parse will miss it — that is the
first thing to check when running it.

## yt-dlp integration recommendation

- `KarigoriPathsalaIE`: `_VALID_URL` for
  `/my-courses/{course}/{item}`; `_real_extract` downloads the
  webpage (yt-dlp cookie machinery supplies the session), detects
  the `/auth/login` redirect and raises `ExtractorError` with a
  cookies hint, extracts the YouTube ID, returns
  `url_transparent` with `ie_key: "Youtube"` and the lesson title.
- `KarigoriPathsalaCourseIE`: `_VALID_URL` for `/my-courses/{course}`;
  returns a playlist of `url_result` entries pointing at item URLs,
  letting the lesson extractor filter non-video items, unless a
  confirmed API type field allows pre-filtering.
- Tests: `_TESTS` with `only_matching` for URL patterns plus one
  recorded lesson test; upstream submission will need a test video
  that stays public.
- Edge cases: private/removed YouTube videos, lessons whose embed
  is referrer-restricted, non-video items in playlists, expired
  cookies, and future provider changes (keep provider detection
  data-driven, not hardcoded to YouTube forever).

## Remaining uncertainties

- Authenticated `content/{slug}` response verified only through
  bundle code paths so far; live confirmation awaits a
  user-exported cookies.txt (token cookie) on LXC 260.
- Whether every video lesson uses YouTube (verified for 5 lessons
  across 4 sections; one further video lesson's player failed to
  load across retries, and other courses were not sampled). The
  API `video.source` field also allows `embedded`, which the
  extractor handles by parsing the embed HTML.
- Backend framework (Laravel-style endpoints such as `_method`
  PUT are consistent with the portfolio claim, but the backend
  itself was not directly verified).
- Whether course intro video should be playlist entry zero.
