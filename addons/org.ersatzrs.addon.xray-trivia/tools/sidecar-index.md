# Index sidecars for the active library

Run this command with Python 3.9 or later on the host or inside the container where the add-on reads its media. Set `ERSATZRS_ADDON_DATA_DIR` to the add-on's persistent data directory, or pass `--data-dir` explicitly.

```sh
python tools/index_sidecars.py --database /config/ErsatzRS.db --data-dir /addon-data
```

The tool opens one read-only SQLite snapshot. It follows each media file through its version to the exact item ID, including alternate versions. For example, a movie file named `Example.final.mkv` contributes the path `Example.final.xray.json` in the same directory. The index includes this path even before you create the sidecar. You can edit the sidecar or add it later. The tool only writes inside `sidecar-index` in the data directory.

Run the command again after a scan adds, moves, or removes media files, or after changing mount points. Each run covers the entire library. It keeps unchanged pointers, atomically replaces changed ones and removes stale numeric JSON pointers. Reserve `sidecar-index/<positive-item-id>.json` for these generated files. An interrupted update can be rerun. A database, mapping or size error during the scan preserves the previous pointers.

## Map media paths

The indexer applies the owning library's Plex, Jellyfin or Emby path replacements in configured ID order. It then applies the first matching `--map FROM TO` root, if supplied. Write roots as absolute directories and quote paths containing spaces. The destination must use the add-on host's native absolute path syntax. Put a more specific override before a broader one.

For example, a Linux container can access files catalogued on Windows through a mounted media directory:

```sh
python tools/index_sidecars.py --database /config/ErsatzRS.db --data-dir /addon-data --map 'D:\Media' /media
```

If a provider's stored replacement already converts `/library/movies` to `D:\Media\Movies`, apply the container mount to `D:\Media`. A native absolute path without a matching replacement is assumed to name the same file in both environments. Relative paths, URLs and unmapped paths belonging to another operating system are skipped and counted. The indexer does not open the media or test whether a sidecar is present.

Each item may reference up to 128 distinct sidecar paths, subject to 4,096 UTF-16 code units per path and 64 KiB for the complete index entry. The report gives indexed items, updated pointers, stale pointers removed and skipped file rows.
