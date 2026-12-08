# Channels

One directory per YouTube channel: `channels/<id>/channel.json`. Everything brand-specific lives there;
the engine (`collector/`, `writer/`, `voice/`, `clips/`, `render/`, `upload/`) reads it through `channels/load.py`.

| Channel | Directory | Notes |
|---|---|---|
| Wander Tours (`@realwandertours`) | `wander-pr/` | Channel #1. Series `pr` (Puerto Rico, default) and `nz` (New Zealand) |

## Picking the channel

The `CHANNEL` env var names the directory. Unset or empty means `wander-pr`. The pipeline workflows set it
at the top (`env: CHANNEL: wander-pr`).

    python3 channels/load.py dump                    # whole config
    python3 channels/load.py get voice.voice_id      # one value (lists print comma-joined)
    python3 channels/load.py render-env nz           # export CTA_TEXT=… CTA_SUB=… MUSIC=… PLACE=…
    CHANNEL=other python3 upload/meta.py all 01-can-you-swim-in-it   # title, tags, description, link (dry run)

In Python:

    from channels.load import CFG, get, series, secret, repo_path

A missing key is an error. There are no silent fallbacks inside the loader.

## Schema (`channel.json`)

| Key | Type | Used by | Meaning |
|---|---|---|---|
| `id` | string | loader | Must equal the directory name |
| `name` | string | docs | Channel display name |
| `brand_label` | string | `render/render_sample.py` | Brand line on the prototype sample render |
| `default_series` | string | everywhere | Series used when a script has no `series` field |
| **`youtube`** | | | |
| `youtube.handle` | string | docs | Channel handle |
| `youtube.channel_id` | string or null | docs | `UC…` id. Not read by code: uploads go to whichever channel owns the refresh token |
| `youtube.owner_account_hint`, `youtube.oauth_app_name` | string | `upload/auth.py` | Shown in the one-time auth instructions |
| `youtube.category_id` | string | `upload/youtube.py` | Default `--category` (19 = Travel & Events) |
| `youtube.default_privacy` | string | `upload/youtube.py` | Default `--privacy` when no `--publish-at` |
| `youtube.made_for_kids` | bool | every status write | `selfDeclaredMadeForKids` |
| `youtube.contains_synthetic_media` | bool | every status write | `containsSyntheticMedia` (AI-footage disclosure) |
| **`secrets`** | | | **Names only, never values.** Each is the env var / GitHub secret that holds the value |
| `secrets.youtube_client_json`, `secrets.youtube_refresh_token`, `secrets.youtube_auth_code` | string | `upload/*` | OAuth client JSON, refresh token, one-time auth code |
| `secrets.youtube_api_key` | string | `collector/collect.py` | Data API key for comment collection |
| `secrets.elevenlabs_api_key` | string | `voice/*` | ElevenLabs key |
| **`paths`** (repo-relative) | | | |
| `paths.scripts` | string | render, upload, voice | The guarded script queue (JSON) |
| `paths.queue` | string | `publish.yml` | Release order, one script id per line |
| `paths.facts` | string | `writer/guard.py` | Fact sheet: the only claims scripts may use |
| `paths.pronunciation` | string | `voice/tts.py` | ElevenLabs pronunciation rules |
| `paths.collector_seed` | string | `collector/collect.py` | Hand-collected question rows |
| **`voice`** | | | |
| `voice.voice_id`, `voice.label` | string | `voice/tts.py`, workflows | ElevenLabs voice and the file-name label of its MP3s |
| `voice.model` | string | `voice/tts.py` | ElevenLabs model (`ELEVEN_MODEL` env overrides) |
| `voice.speed` | number | `render/render_final.py` | Pitch-preserving speed-up; captions scale with it (`VOICE_SPEED` env overrides) |
| `voice.settings` | object | `voice/tts.py` | Sent as `voice_settings` |
| **`audio`** | | | |
| `audio.music_dir` | string | `render/render_final.py` | Folder on the `clips` branch holding the music bed tracks |
| `audio.music_skip_seconds`, `audio.music_volume`, `audio.bed_volume` | number | `render/render_final.py` | Music intro skip and mix levels (music vs ambient bed) |
| `audio.bed_prompt`, `audio.whoosh_prompt` | string | `voice/sfx.py` | Sound-generation prompts |
| **`style`** | | | |
| `style.font_bold`, `style.font_medium` | string | render | Font files on the runner |
| `style.glow` | [r,g,b] | render | Highlight / accent / CTA pill colour |
| `style.opener` | `hook` or `bubble` | `render/render_final.py` | Frame-one opener (`OPENER` env overrides) |
| `style.hook_top` | int | `render/render_final.py` | Hook card top edge in px (`HOOK_TOP` env overrides) |
| `style.caption_words_per_page`, `style.caption_font_px` | int | `render/render_final.py` | Caption page size and font size |
| `style.bubble_label` | string | render | Label inside the question bubble |
| `style.grade` | string | `render/render_final.py` | ffmpeg colour-grade filter chain |
| **`slots`** | | | |
| `slots.timezone` | IANA tz | `upload/slots.py` | Timezone the slot hours are in |
| `slots.hours` | [int] | `upload/slots.py` | Slot hours when no series is given (`SLOT_HOURS` env overrides) |
| `slots.daily_cap` | int | `upload/slots.py` | Max Shorts per local day in that mode (`DAILY_CAP` env overrides) |
| `slots.lead_minutes` | int | `upload/slots.py` | Never schedule closer than this to now |
| **`claims_check`** | | | The per-channel hook that re-verifies a Short before it airs |
| `claims_check.type` | `price_check` or `none` | `upload/claims_check.py` | Which check runs. `price_check` = spoken prices vs live FareHarbor |
| `claims_check.provider` | string | docs | Where the check looks |
| `claims_check.script_field` | string | `upload/price_check.py` | Script field holding the claim (`"<shortname>/<pk> <label> $X …"`) |
| **`links`** | | | |
| `links.landing_url` | string | docs | Where the profile link / end card sends viewers |
| `links.domain` | string | `upload/backfill_links.py`, sample render | Bare domain |
| `links.book_url_template` | string | `upload/meta.py` | Description link when a script has no `book_url`. `{sid}` = script id |
| `links.comment_template` | string | `upload/backfill_links.py` | Booking comment. `{url}` = the link |
| **`metadata`** | | | |
| `metadata.title_max` | int | `upload/meta.py` | Characters of hook / first sentence kept in the title |
| `metadata.title_suffix` | string | `upload/meta.py` | Appended to every title. `{place}` = the series' place |
| `metadata.description` | [string] | `upload/meta.py` | Paragraphs, joined by a blank line. `{book_url}`, `{hashtags}` |
| `metadata.tags_extra` | [string] | `upload/meta.py` | Appended after a script's own hashtags and the place |
| `metadata.default_tags` | [string] | `upload/meta.py` | Tags for scripts with no `hashtags` |
| **`hashtags`** | | | |
| `hashtags.count` | int | `upload/hashtags.py` | Hashtags per description |
| `hashtags.default_anchors`, `hashtags.default_pool` | [string] | `upload/hashtags.py` | Anchors and rotation pool for scripts with no `hashtags` |
| **`series.<name>`** | | | A content line inside the channel (one release lane each) |
| `series.<name>.place` | string | `upload/meta.py` | Goes into the title suffix and tags |
| `series.<name>.cta_text`, `series.<name>.cta_sub` | string | render (via `render-env`) | End-card pill text and the line under it |
| `series.<name>.music` | `on` or `off` | render (via `render-env`) | Music bed, or the ambient bed |
| `series.<name>.slot_hours` | [int] | `upload/slots.py` | Release hours for this series, in `slots.timezone` |
| `series.<name>.hashtag_pool` | [string] | `upload/hashtags.py` | Rotation pool for scripts that declare `hashtags` |
| `series.<name>.exclusive_hashtags` | [string] | `upload/fix_series_tags.py` | Tags that must not appear on other series |
| **`collector`** | | `collector/collect.py` | |
| `collector.user_agent` | string | | HTTP User-Agent |
| `collector.topic_regex` | regex | | A row must match this to count as on-topic |
| `collector.youtube_queries`, `collector.reddit_subs`, `collector.reddit_query`, `collector.suggest_stems` | | | Where to look for questions |
| `collector.stopwords_extra` | [string] | | Topic words ignored when clustering |
| `collector.intents` | [[key, question, regex]] | | Intent map, first match wins |

## Claims check

`upload/claims_check.py` is what the publish workflow calls, both before an upload and to park scheduled
Shorts whose claim stopped being true. It dispatches on `claims_check.type`:

- `price_check`: `upload/price_check.py`, spoken prices against live FareHarbor.
- `none`: every Short passes.

To add a check, write a `check(sid) -> (status, detail)` function with `status` in `ok | mismatch | skip | error`
and register it in `CHECKS` in `upload/claims_check.py`. Only `mismatch` blocks or parks a Short.

## Adding a channel

1. Copy `channels/wander-pr/` to `channels/<id>/` and set `id`.
2. Give it its own secrets in GitHub and put their **names** under `secrets`. The workflow still has to map each
   secret into the environment under that name (`env: NAME: ${{ secrets.NAME }}`).
3. Point `paths` at its script queue, release order and fact sheet.
4. Run the pipeline workflows with `CHANNEL=<id>`.

Not channel-aware yet: shot lists (`clips/shots/`), the `clips` and `uploaded` branches, and the one-off
maintenance workflows. A second channel needs those split before it can run next to this one.
