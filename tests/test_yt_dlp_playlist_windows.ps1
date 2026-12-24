# Native Windows Remote Stream listing fixture; never contacts a provider.
param([string]$Package = (Join-Path $PSScriptRoot '../addons/org.ersatzrs.addon.yt-dlp'))
$ErrorActionPreference = 'Stop'
$stage = Join-Path $env:TEMP ('ersatzrs-playlist-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $stage | Out-Null
try {
    $candidate = Join-Path $stage 'youtube-list.ps1'
    Copy-Item -LiteralPath (Join-Path $Package 'libexec/youtube-list.ps1') -Destination $candidate
    $fake = Join-Path $stage 'fixture.exe'
    Add-Type -OutputAssembly $fake -OutputType ConsoleApplication -TypeDefinition @'
using System;
using System.IO;
public class PlaylistFixture {
    public static int Main(string[] args) {
        Console.Write(File.ReadAllText(Environment.GetEnvironmentVariable("PLAYLIST_FIXTURE_DATA")));
        return 0;
    }
}
'@
    $env:YT_DLP_BIN = $fake
    $env:YT_DLP_CACHE_DIR = Join-Path $stage 'cache'
    $env:PLAYLIST_URL = 'https://www.youtube.com/playlist?list=fixture'
    $env:MEDIA_LIST_MODE = '0'
    $env:PLAYLIST_FIXTURE_DATA = Join-Path $stage 'data.json'
    $entries = @(
        @{id='named';url='https://media.example.test/named';title='Named video';availability='public';duration=60},
        @{id='missing';url='https://media.example.test/missing';availability='unknown'},
        @{id='null';url='https://media.example.test/null';title=$null;availability='private'},
        @{id='blank';url='https://media.example.test/blank';title='  ';availability='unlisted';duration=120},
        @{id='live';url='https://media.example.test/live';title='Live fixture';availability='public';is_live=$true}
    )
    [IO.File]::WriteAllText($env:PLAYLIST_FIXTURE_DATA, (@{entries=$entries}|ConvertTo-Json -Depth 4 -Compress))
    $lines = @(& $candidate)
    if ($LASTEXITCODE -ne 0) { throw 'listing failed' }
    $rows = @($lines | ForEach-Object { $_ | ConvertFrom-Json })
    if ($rows.Count -ne 5) { throw 'listing dropped an addressable entry' }
    if (($rows.id -join ',') -ne 'named,missing,null,blank,live') { throw 'identity/order changed' }
    if ($rows[0].title -ne 'Named video') { throw 'known title changed' }
    foreach ($index in @(1,2,3)) {
        if ($rows[$index].title -ne ('Untitled video (' + $entries[$index].id + ')')) { throw 'missing fallback title' }
    }
    if (($rows.availability -join ',') -ne 'available,unknown,unavailable,available,available') { throw 'availability changed' }
    if ($rows[2].availability_reason -ne 'not_playable') { throw 'restriction lost' }
    if ($rows[0].duration_seconds -ne 60 -or $rows[3].duration_seconds -ne 120) { throw 'duration changed' }
    if ($rows[1].PSObject.Properties.Name -contains 'duration_seconds') { throw 'unknown duration invented' }
    if (($rows.liveness -join ',') -ne 'finite,unknown,unknown,finite,live') { throw 'liveness changed' }
    foreach ($index in @(1,2)) {
        if ($rows[$index].PSObject.Properties.Name -contains 'is_live') { throw 'unknown liveness contradicts legacy is_live' }
    }
    foreach ($index in @(0,3)) {
        if ($rows[$index].is_live -ne $false) { throw 'finite legacy liveness changed' }
    }
    if ($rows[4].is_live -ne $true) { throw 'live legacy liveness changed' }
    $single = @{id='singleton';webpage_url='https://media.example.test/watch';url='https://stream.example.test/transient';title='Single';duration=42;availability='public'}
    [IO.File]::WriteAllText($env:PLAYLIST_FIXTURE_DATA, ($single | ConvertTo-Json -Compress))
    $rows = @(& $candidate | ForEach-Object { $_ | ConvertFrom-Json })
    if ($LASTEXITCODE -ne 0 -or $rows.Count -ne 1 -or $rows[0].provider_id -ne 'singleton' -or
        $rows[0].url -ne $single.webpage_url -or $rows[0].duration_seconds -ne 42) {
        throw 'single video missing or changed'
    }
    $single.Remove('webpage_url')
    [IO.File]::WriteAllText($env:PLAYLIST_FIXTURE_DATA, ($single | ConvertTo-Json -Compress))
    $rows = @(& $candidate | ForEach-Object { $_ | ConvertFrom-Json })
    if ($LASTEXITCODE -ne 0 -or $rows.Count -ne 1 -or $rows[0].url -ne $env:PLAYLIST_URL) {
        throw 'transient single-video URL persisted'
    }
    $single.entries = @()
    [IO.File]::WriteAllText($env:PLAYLIST_FIXTURE_DATA, ($single | ConvertTo-Json -Compress))
    $rows = @(& $candidate)
    if ($LASTEXITCODE -ne 0 -or $rows.Count -ne 0) { throw 'empty playlist became a video' }
    $single.Remove('entries')
    $single._type = 'playlist'
    [IO.File]::WriteAllText($env:PLAYLIST_FIXTURE_DATA, ($single | ConvertTo-Json -Compress))
    $rows = @(& $candidate)
    if ($LASTEXITCODE -ne 0 -or $rows.Count -ne 0) { throw 'incomplete playlist became a video' }
    # Exercise the native stdout pipe. In-process calls cannot catch a lossy
    # Windows code page turning typographic quotes into JSON delimiters.
    $plot = ([string][char]0x201c) + 'Film' + [char]0x201d + ' ' + [char]0x25ba + ' ' + [char]0x96ea
    $json = '{"id":"utf8","title":"Test","description":"\u201cFilm\u201d \u25ba \u96ea","duration":60}'
    [IO.File]::WriteAllText($env:PLAYLIST_FIXTURE_DATA, $json)
    $info = New-Object System.Diagnostics.ProcessStartInfo
    $info.FileName = 'powershell.exe'
    $probe = Join-Path $stage 'probe.ps1'
    [IO.File]::WriteAllText($probe, '[Console]::OutputEncoding = [Text.Encoding]::GetEncoding(437)' + [Environment]::NewLine + '& (Join-Path $PSScriptRoot ''youtube-list.ps1'')')
    $info.Arguments = '-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + $probe + '"'
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $info.StandardOutputEncoding = [System.Text.UTF8Encoding]::new($false, $true)
    $process = [System.Diagnostics.Process]::Start($info)
    try {
        $raw = $process.StandardOutput.ReadToEnd()
        $process.WaitForExit()
        if ($process.ExitCode -ne 0 -or ($raw | ConvertFrom-Json).plot -cne $plot) {
            throw 'Windows listing did not preserve Unicode metadata on stdout'
        }
    } finally { $process.Dispose() }

    Write-Output 'PASS: native Windows listing retains named/missing/null/blank titles, order, identities, availability, restrictions, durations and consistent unknown/finite/live wire liveness.'
} finally {
    Remove-Item -LiteralPath $stage -Recurse -Force
}
