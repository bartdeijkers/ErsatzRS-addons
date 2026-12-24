$ErrorActionPreference = 'Stop'

function Availability([object]$entry) {
    switch ([string]$entry.availability) {
        { $_ -in @('public', 'unlisted') } { return 'available' }
        { $_ -in @('private', 'premium_only', 'subscriber_only', 'needs_auth') } { return 'unavailable' }
        default { return 'unknown' }
    }
}

function ContentKind([object]$entry) {
    $text = (@($entry.categories) + @($entry.tags) + @([string]$entry.title) -join ' ').ToLowerInvariant()
    if ($text -match 'advertisement|commercial|reclame') { return 'other_video' }
    if ($text -match 'music video|videoclip|concert|music|muziek') { return 'music_video' }
    if ($text -match 'movie|film|speelfilm') { return 'movie' }
    if ($entry.episode -or $entry.series -or $entry.season_number) { return 'television_episode' }
    return 'auto'
}

function AvailabilityReason([object]$entry) {
    if ([string]$entry.availability -in @(
        'private', 'premium_only', 'subscriber_only', 'needs_auth'
    )) { return 'not_playable' }
    return $null
}

function Liveness([object]$entry) {
    if ($entry.is_live -eq $true -or [string]$entry.live_status -in @('is_live', 'is_upcoming')) {
        return 'live'
    }
    if ($entry.is_live -eq $false -or [string]$entry.live_status -in @(
        'not_live', 'post_live', 'was_live'
    ) -or [double]$entry.duration -gt 0) {
        return 'finite'
    }
    return 'unknown'
}

try {
    $uri = [Uri]$env:PLAYLIST_URL
    if ($uri.Scheme -notin @('http', 'https')) { throw 'playlist URL must use HTTP or HTTPS' }
    if ($env:MEDIA_LIST_MODE -eq '1') {
        $json = & $env:YT_DLP_BIN --no-config --no-update --cache-dir $env:YT_DLP_CACHE_DIR --quiet --skip-download --ignore-errors --dump-single-json $env:PLAYLIST_URL
        if ($LASTEXITCODE -ne 0) { throw 'yt-dlp could not extract the playlist metadata' }
        $transformer = Join-Path $PSScriptRoot 'media-list.ts'
        $json | & deno.exe run --quiet --allow-net=i.ytimg.com:443 --allow-env=ERSATZRS_MEDIA_LIST_URL,PLAYLIST_URL $transformer
        if ($LASTEXITCODE -ne 0) { throw 'yt-dlp playlist metadata was invalid' }
        exit 0
    }
    # Windows PowerShell can turn typographic quotes into unescaped JSON
    # delimiters when it writes a listing through a legacy console code page.
    [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
    $json = & $env:YT_DLP_BIN --no-config --no-update --cache-dir $env:YT_DLP_CACHE_DIR --quiet --flat-playlist --dump-single-json $env:PLAYLIST_URL
    if ($LASTEXITCODE -ne 0) { throw 'yt-dlp could not enumerate the playlist' }
    $playlist = $json | ConvertFrom-Json
    # A single video is the root object. An explicit empty playlist stays empty.
    $singleVideo = $playlist.PSObject.Properties.Name -notcontains 'entries' -and
        $playlist._type -notin @('playlist', 'multi_video') -and
        -not [string]::IsNullOrWhiteSpace([string]$playlist.id)
    $entries = if ($singleVideo) { @($playlist) } else { @($playlist.entries) }
    foreach ($entry in $entries) {
        $url = if ($entry.webpage_url) {
            [string]$entry.webpage_url
        } elseif ($singleVideo) {
            $env:PLAYLIST_URL
        } elseif ($entry.url) {
            [string]$entry.url
        } else { continue }
        $genres = @($entry.categories | Where-Object { $null -ne $_ })
        $tags = @($entry.tags | Where-Object { $null -ne $_ })
        $liveness = Liveness $entry
        $title = [string]$entry.title
        if ([string]::IsNullOrWhiteSpace($title)) {
            $title = 'Untitled video (' + [string]$entry.id + ')'
        }
        $row = [ordered]@{
            id = [string]$entry.id
            provider_id = [string]$entry.id
            url = $url
            title = $title
            plot = if ($entry.description) { [string]$entry.description } else { $null }
            genres = $genres
            tags = $tags
            thumbnail_url = if ($entry.thumbnail) { [string]$entry.thumbnail } else { $null }
            availability = Availability $entry
            content_kind = ContentKind $entry
            guids = @('yt-dlp://' + [string]$entry.id)
            liveness = $liveness
        }
        if ($liveness -ne 'unknown') { $row.is_live = $liveness -eq 'live' }
        $reason = AvailabilityReason $entry
        if ($reason) { $row.availability_reason = $reason }
        if ($null -ne $entry.duration) { $row.duration_seconds = [uint64]$entry.duration }
        $row | ConvertTo-Json -Compress
    }
} catch {
    [Console]::Error.WriteLine('youtube-list.ps1: ' + $_.Exception.Message)
    exit 1
}
