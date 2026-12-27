#!/bin/sh

set -eu
set -f

operation=${1:-}
yt_dlp=${ERSATZRS_ADDON_SETTING_YT_DLP_BIN:-yt-dlp}
yt_dlp_cache_dir=${ERSATZRS_ADDON_CACHE_DIR:-${TMPDIR:-/tmp}/ersatzrs-yt-dlp-cache}
YT_DLP_CACHE_DIR=$yt_dlp_cache_dir
export YT_DLP_CACHE_DIR
js_runtime=deno
case $0 in
    */*) script_dir=${0%/*} ;;
    *) script_dir=. ;;
esac
script_dir=$(CDPATH= cd -- "$script_dir" && pwd)

have_program() {
    [ -x "$1" ] || command -v "$1" >/dev/null 2>&1
}

fail() {
    code=$1
    message=$2
    status=${3:-70}
    printf '{"code":"%s","message":"%s"}\n' "$code" "$message" >&2
    exit "$status"
}

tool_health_operation() {
    YT_DLP_BIN=$yt_dlp export YT_DLP_BIN
    if [ -n "${ERSATZRS_ADDON_DATA_DIR:-}" ]; then
        exec deno run --quiet --allow-env=YT_DLP_BIN,ERSATZRS_ADDON_DATA_DIR,ERSATZRS_ADDON_CHECK_CONTEXT_VERSION --allow-run \
            "--allow-read=$ERSATZRS_ADDON_DATA_DIR" "--allow-write=$ERSATZRS_ADDON_DATA_DIR" \
            "$script_dir/libexec/$1.ts"
    fi
    exec deno run --quiet --allow-env=YT_DLP_BIN,ERSATZRS_ADDON_DATA_DIR,ERSATZRS_ADDON_CHECK_CONTEXT_VERSION --allow-run \
        "$script_dir/libexec/$1.ts"
}

enumerate_playlist() {
    output_template=$1
    playlist_url=$2
    if "$yt_dlp" \
        --no-config \
        --no-update \
        --cache-dir "$yt_dlp_cache_dir" \
        --quiet \
        --flat-playlist \
        --output-na-placeholder null \
        --parse-metadata 'availability:(?P<ersatzrs_unavailable>private|premium_only|subscriber_only|needs_auth)' \
        --parse-metadata '%(availability|unknown)s:%(ersatzrs_availability)s' \
        --replace-in-metadata ersatzrs_availability '^(public|unlisted)$' available \
        --replace-in-metadata ersatzrs_availability '^(private|premium_only|subscriber_only|needs_auth)$' unavailable \
        --replace-in-metadata ersatzrs_availability '^(?!(available|unavailable|unknown)$).*$' unknown \
        --parse-metadata '%(series&ERSATZRS_TV|)s %(episode&ERSATZRS_TV|)s %(track&ERSATZRS_MUSIC|)s %(artist&ERSATZRS_MUSIC|)s %(categories)l %(tags)l %(title)s:%(ersatzrs_content_kind)s' \
        --replace-in-metadata ersatzrs_content_kind '(?i).*(advertisement|commercial|reclame).*' other_video \
        --replace-in-metadata ersatzrs_content_kind '(?i).*(ERSATZRS_MUSIC|music video|videoclip|concert|music|muziek).*' music_video \
        --replace-in-metadata ersatzrs_content_kind '(?i).*(movie|film|speelfilm).*' movie \
        --replace-in-metadata ersatzrs_content_kind '(?i).*ERSATZRS_TV.*' television_episode \
        --replace-in-metadata ersatzrs_content_kind '^(?!(other_video|music_video|movie|television_episode)$).*$' auto \
        --parse-metadata '%(live_status|unknown)s:%(ersatzrs_liveness)s' \
        --replace-in-metadata ersatzrs_liveness '^(is_live|is_upcoming)$' live \
        --replace-in-metadata ersatzrs_liveness '^(not_live|post_live|was_live)$' finite \
        --replace-in-metadata ersatzrs_liveness '^(?!(live|finite)$).*$' unknown \
        --parse-metadata '%(live_status|unknown)s:%(ersatzrs_live_flag)s' \
        --replace-in-metadata ersatzrs_live_flag '^(is_live|is_upcoming)$' true \
        --replace-in-metadata ersatzrs_live_flag '^(?!(true)$).*$' false \
        --print "$output_template" \
        "$playlist_url"
    then
        return 0
    else
        status=$?
        fail provider-unreachable "The video provider request failed." "$status"
    fi
}

enumerate_media_list() {
    playlist_url=$1
    if "$yt_dlp" \
        --no-config \
        --no-update \
        --cache-dir "$yt_dlp_cache_dir" \
        --quiet \
        --skip-download \
        --ignore-errors \
        --dump-single-json \
        "$playlist_url" \
        | deno run --quiet --allow-net=i.ytimg.com:443 --allow-env=ERSATZRS_MEDIA_LIST_URL,PLAYLIST_URL \
            "$script_dir/libexec/media-list.ts"
    then
        return 0
    else
        status=$?
        fail provider-unreachable "The video provider request failed." "$status"
    fi
}

run_media_list_import() {
    YT_DLP_BIN=$yt_dlp
    export YT_DLP_BIN
    if deno run --quiet --allow-net=i.ytimg.com:443 --allow-env=YT_DLP_BIN,YT_DLP_CACHE_DIR --allow-run \
        "$script_dir/libexec/media-list-import.ts" "$operation"
    then
        return 0
    else
        status=$?
        if [ "$status" -eq 65 ]; then
            fail provider-rejected "Cannot verify the playlist window. Compare the entire source." "$status"
        fi
        fail operation-failed "The media-list import failed." "$status"
    fi
}

case "$operation" in
    update)
        tool_health_operation tool-update
        ;;
    check)
        if [ "${ERSATZRS_ADDON_CAPABILITY:-}" = "media-list.source-check.v1" ]; then
            YT_DLP_BIN=$yt_dlp export YT_DLP_BIN
            exec deno run --quiet --allow-env=YT_DLP_BIN --allow-run \
                "$script_dir/libexec/source-check.ts"
        fi
        if ! have_program "$yt_dlp" || ! have_program "$FFMPEG_BIN"; then
            printf '%s\n' '{"status":"unavailable","code":"missing-command","message":"yt-dlp or managed FFmpeg is unavailable."}'
        elif ! have_program "$js_runtime"; then
            # yt-dlp enables only this runtime by default. Without it the
            # provider hands back a player response whose media URL is bound to
            # a restricted client, and the managed FFmpeg downloader is refused
            # when it fetches that URL, so playback cannot succeed.
            printf '%s\n' '{"status":"unavailable","code":"missing-js-runtime","message":"A JavaScript runtime is required for playback and was not found."}'
        else
            tool_health_operation tool-health
        fi
        ;;
    runtime-info | test-access | interval-metadata | play-intervals | prepare | subtitles)
        YT_DLP_BIN=$yt_dlp export YT_DLP_BIN
        deno run --quiet --allow-env --allow-run --allow-read --allow-write \
            "$script_dir/libexec/item-operations.ts" "$operation"
        ;;
    discover | enrich | enrich-options)
        run_media_list_import
        ;;
    list)
        playlist_url=${ERSATZRS_MEDIA_LIST_URL:-${ERSATZRS_REMOTE_STREAM_PLAYLIST_URL:-}}
        [ -n "$playlist_url" ] || fail missing-setting "A playlist URL is required." 64
        case "$playlist_url" in
            http://*|https://*) ;;
            *) fail unsupported-url "The playlist URL must use HTTP or HTTPS." 64 ;;
        esac
        case "$playlist_url" in
            *[\"\\]*) fail unsupported-url "The playlist URL contains unsupported characters." 64 ;;
        esac
        if [ -n "${ERSATZRS_MEDIA_LIST_URL:-}" ]; then
            enumerate_media_list "$playlist_url"
            exit 0
        fi
        enumerate_playlist \
            '{"id":%(id)j,"provider_id":%(id)j,"url":%(webpage_url,original_url,url)j,"title":%(title)j,"plot":%(description)j,"duration_seconds":%(duration)j,"year":%(release_year)j,"genres":%(categories)j,"tags":%(tags)j,"thumbnail_url":%(thumbnail)j,"availability":%(ersatzrs_availability)j,"availability_reason":%(ersatzrs_unavailable&"not_playable"|null)s,"content_kind":%(ersatzrs_content_kind)j,"guids":["yt-dlp://%(id)s"],"liveness":%(ersatzrs_liveness)j,"is_live":%(ersatzrs_live_flag)s}' \
            "$playlist_url"
        ;;
    item)
        [ -n "${ERSATZRS_REMOTE_STREAM_ITEM_IDS:-}" ] || fail missing-setting "At least one item identity is required." 64
        # The host has already applied its item limit, filters, and exclusions,
        # so this describes only the entries it kept. Unlike enumeration this
        # is a full extraction, which is what makes the descriptive fields
        # available at all.
        metadata_file=$(mktemp)
        trap 'rm -f "$metadata_file"' EXIT HUP INT TERM
        if printf '%s\n' "$ERSATZRS_REMOTE_STREAM_ITEM_IDS" \
            | while IFS= read -r item_id; do
                  [ -n "$item_id" ] || continue
                  case "$item_id" in
                      *[\"\\]*|-*) continue ;;
                  esac
                  printf 'https://www.youtube.com/watch?v=%s\n' "$item_id"
              done \
            | "$yt_dlp" \
                --no-config \
                --no-update \
                --cache-dir "$yt_dlp_cache_dir" \
                --quiet \
                --no-playlist \
                --ignore-errors \
                --skip-download \
                --dump-json \
                --batch-file - >"$metadata_file"
        then
            if deno run --quiet --allow-net=i.ytimg.com:443 "$(dirname "$0")/libexec/item-metadata.ts" <"$metadata_file"; then
                rm -f "$metadata_file"
                trap - EXIT HUP INT TERM
                exit 0
            fi
            status=$?
        else
            status=$?
        fi
        rm -f "$metadata_file"
        trap - EXIT HUP INT TERM
        fail provider-unreachable "The video provider request failed." "$status"
        ;;
    play)
        [ -n "${ERSATZRS_REMOTE_STREAM_URL:-}" ] || fail missing-setting "A remote stream URL is required." 64
        YT_DLP_BIN=$yt_dlp export YT_DLP_BIN
        if deno run --quiet --allow-env --allow-run "$(dirname "$0")/libexec/fragment-playback.ts"
        then
            exit 0
        else
            status=$?
            fail provider-unreachable "The video provider request failed." "$status"
        fi
        ;;
    *)
        fail operation-failed "Unsupported add-on operation." 64
        ;;
esac
