# Paired client settings

Both clients and the supervisor use one local installation file. From this directory, create it once before staging.

```sh
umask 077
test -e pair.local.json || cp pair.example.json pair.local.json
chmod 600 pair.local.json
```

Replace the example paths with canonical absolute paths to the approved client directory and two distinct matching table files. Set the loopback login port, allowed world ports and exact galaxy name. Only IPv4 loopback is supported. Use distinct ports above 1023. Keep credentials, session data, approvals and release pins out of the file.

The client needs at least 65000 ms to log out. The worker waits the configured logout interval plus worker grace. The supervisor adds parent grace. These deadlines cover cleanup only. They never extend action authority. A cleanup error cannot replace an earlier failure. An unanswered independent reminder can remain open only when the page parser recognizes it and reports no block or transition.

Run `python3 -B check_local_settings.py` with Node available. The offline check covers invalid settings, readiness, cleanup and drift. It opens no connections.

## Host integration

This package stages settings only. Existing launchers require the corresponding local integration before use. It does not install or authorize a launcher.

```python
from qa_launcher.trade1198.local_settings import settings_files

files = settings_files(config_path)
```

Merge these three files into the trusted builder's output before sealing it. Alternatively call `stage_settings(destination)` to create a new private directory under an ignored `.pair-stage/` parent. Keep the binding file local. The supervisor imports the staged adjacent `pair_settings` module and calls `runtime(directory, source)` to verify the installation and obtain the cleanup budget. Supply source keys `root`, `client` and `server` for the client directory and corresponding tables.

Both clients import `settings`, `verifySource`, `ready` and `settle` directly from the staged `./pair_policy.mjs`. Call `verifySource(source)` before loading the client. Use `settings()` for the login endpoint and validate the returned online galaxy and world port against it. Wrap startup with `settle(operation, cleanup)`. Call `ready(pages, independent)` with the host's strict predicate for a validated independent reminder. Without this predicate all pending pages block.

Keep existing authorization, installation checks and evidence requirements. Missing files, symlinks, extra links, changed contents or permissions other than owner-only 0600 stop startup. After edits, stage and review a new release. Never update a running copy in place.
