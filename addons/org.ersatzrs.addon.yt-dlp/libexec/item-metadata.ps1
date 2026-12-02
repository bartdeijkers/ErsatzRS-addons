$ErrorActionPreference = 'Stop'
# Windows PowerShell otherwise encodes native pipelines with a legacy code page.
$OutputEncoding = [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$transformer = Join-Path $PSScriptRoot 'item-metadata.ts'
& {
    foreach ($itemId in @($env:ERSATZRS_REMOTE_STREAM_ITEM_IDS -split "`r?`n")) {
        if (-not $itemId -or $itemId -match '["\\]' -or $itemId.StartsWith('-')) { continue }
        $json = & $env:YT_DLP_BIN --no-config --no-update --cache-dir $env:YT_DLP_CACHE_DIR --quiet --no-playlist --skip-download --dump-single-json ('https://www.youtube.com/watch?v=' + $itemId)
        if ($LASTEXITCODE -ne 0) { continue }
        $json
    }
} | & deno.exe run --quiet --allow-net=i.ytimg.com:443 $transformer
exit $LASTEXITCODE
