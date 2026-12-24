# Metadata-driven script backend reload

A running Python backend imports its RPC modules once at startup; `refresh` updates files on disk but cannot reload modules already resident in an existing Python process. The generated script backend now watches a single `meta.json` copied from `generated/python/meta.json` into the active **Build output root**, because `meta.json` includes each module's `source_hash` and is written atomically by `refresh`/`compile`.

Before each RPC call, the generated `Runtime` compares the SHA-256 of `<outputPath>/meta.json` with the hash captured at backend start and restarts the backend when it changes. Polling every `.py` timestamp was rejected because it can reload mid-write and does not account for semantic changes as cleanly. Packaged onefile backends do not use this signal because their Python code is embedded in the executable; host restart is still required after `pack`.
