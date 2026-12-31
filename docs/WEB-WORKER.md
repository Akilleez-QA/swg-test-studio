# Web client workers

Studio can run a login check on the coordinator or delegate a cohort to an operator-approved Linux host. Each remote host runs one installed probe against its **own loopback gateway**. No browser profile, credentials, scripts, test fixtures or game files cross the worker interface.

Use a dedicated deployment outside the [shared worker board](../PULL.md). Never repurpose a shared service, credential or actor slot for a fleet. Workers refuse a launch in the shared board environment.

## Set up a worker

1. Choose a dedicated unprivileged account. Install the same reviewed Studio build on both machines. The remote installation needs Python 3.10+, the packaged `login_probe.mjs` and `multi_probe.mjs`, Node 22+ and the `swg-test-web-worker` console entry. Verify the noninteractive account resolves the approved console and Node executables on an absolute, owner-controlled PATH.
2. Use the site's normal host admission controls. If the host requires a job queue, resource scope, display reservation or additional checks, the operator must arrange them around the worker before enabling access. Keep the checks and the entire process tree in the same allocation. Send wrapper diagnostics to stderr and keep stdin and stdout for the worker. A machine without the required controls should stay disabled.
3. Install the local operator's Chromium admission wrapper as the regular executable file `~/.local/bin/chromium-automation`. It must preserve the probe's private browser pipes and sandbox. The remote console always selects this wrapper. It rejects a missing, nonexecutable, symlinked or group/world-writable file. An inherited `SWG_CHROMIUM` cannot replace it.
4. Start the authorized Cekis Source gateway on loopback. Verify the exact approved private galaxy address and port independently. Put its canonical IPv4 address and port in the policy as `server`. The worker compares it to the coordinator’s `SWG_WEB_TEST_SERVER` pin in the request and supplies its own verified value to the probe. Obtain the approved WASM digest independently from the reviewed build. Measure the safe width for the machine, selected build and scene. Allow capacity for the rest of the host. Start with a single client.
5. Put a UTF-8 policy on a local filesystem with advisory locking. Keep the policy and every parent directory under the operator's control. Use a regular file of at most 4,096 bytes, owned by the worker account or root, with no group or world write access. Mode 0600 is appropriate for an account-owned file. Set `SWG_WEB_WORKER_POLICY` to its absolute path in the **worker's trusted launch environment**. Never accept worker policy, PATH, HOME, shell or runtime settings from the coordinator over SSH.

For an offline install, use the reviewed Studio source root and an activated, dedicated environment with pip, setuptools 61+ and wheel already present. Keep the environment's executables on the worker’s noninteractive PATH. These checks inspect installation without starting a browser.

```sh
python3 -m pip install --no-index --no-deps --no-build-isolation .
command -v swg-test-web-worker
node --version
python3 -I -c 'from swg_test_studio.web_fleet.transport import command; print(command("login", "local"), command("multi", "local"))'
```

The following example leaves the worker disabled. Replace the example server, gateway port, digest and limits with verified values before setting `enabled` to true. The server address must be an RFC 1918, loopback or shared address (100.64.0.0/10) with a port from 1024 to 65535.

```json
{
  "enabled": false,
  "server": "10.23.0.7:45001",
  "modes": {
    "login": {
      "port": 48001,
      "wasm_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
      "slots": 1,
      "max_seconds": 30,
      "max_timeout_s": 160,
      "min_stagger_ms": 2100,
      "min_reserve_mib": 4096,
      "min_rss_per_client_mib": 1536
    }
  }
}
```

Include a `multi` entry only for a separately verified shared-GPU build and its gateway. Both modes use the same fields. Every policy must explicitly enable at least one mode. The worker validates the entire policy on every request. It requires an exact port and digest match. Slots, hold time and timeout act as upper bounds. Launch spacing is a minimum. Every count must be an integer. Ports range from 1024 to 65535. Slots range from 1 to 128, hold time from 1 to 1500 seconds, timeout from 2 to 1740 seconds and spacing from 0 to 60000 milliseconds. Startup and hold together must fit strictly inside the timeout.

The optional policy fields `min_reserve_mib` and `min_rss_per_client_mib` set a minimum host reserve and estimated memory per client for that mode. Set them together using measured limits. With both floors installed, requests that omit a budget or understate either value are refused before launch. Policies without the pair still accept older requests. Reserve values must be integers from 2,048 through 2,147,483,647 MiB and per-client values from 1 through 2,147,483,647 MiB. These checks validate the declared budget. Host safeguards and runtime memory checks remain necessary.

All invocations on one host must use the same policy file. The process holds an exclusive lock on that file through the probe. Drain the host before editing or replacing it. Replacing the file while a job runs would create a new lock. The coordinator's claims and the host's resource controls still apply.

### Multi-rig GPU admission thresholds

Conservative default GPU queue start fractions (for example, a 60% VRAM start gate) can stall later 6-client rigs even when 6+ GiB VRAM remains free and GPU temperatures stay under 35°C. When scaling verified multi-rig hosts, raise explicit environment thresholds (such as `GPU_QUEUE_VRAM_FRAC`, `GPU_QUEUE_BAR1_FRAC` and `GPU_QUEUE_MAX_LOAD`, or your site queue's equivalents) based on measured per-rig headroom while keeping thermal limits, GPU fault latches and host memory reserves active. See [Scaling sustained live fleets to 30–42 clients](WEB-FLEET-OPERATIONS.md#scaling-sustained-live-fleets-to-3042-clients).

## Protect profile space

Both login and MULTI workers measure the available blocks on the temporary profile volume before gateway verification, again before browser startup, before each client and during the hold. The worker sets aside 2,048 MiB for the host and budgets 64 MiB of startup writes per client by default. These are starting limits. Measure peak profile growth on the intended host before raising the width.

Set `SWG_WEB_DISK_RESERVE_MIB` and `SWG_WEB_DISK_PER_CLIENT_MIB` in the worker environment to tune the limits independently. Use whole MiB from 2,048 and 1 respectively, up to 2,147,483,647. Include teardown space and competing workloads in the host reserve. If swap, reports or other workers use another volume, protect that volume separately. Plans and client requests cannot override these limits.

A launch needs room for the entire remaining cohort. A loading slot may use its startup budget once. After its first presentation, the latest free-space measurement accounts for its files. The worker measures declines in the remaining margin over intervals of at least one second. It stops if that rate would use up the margin in less than ten seconds. Missing measurements, invalid limits and reserve violations also stop the run. Check the reported reason and cleanup receipt before retrying at a smaller width. These checks leave existing files intact.

## Bind hosts

Use a preconfigured SSH alias with a verified host key and a noninteractive identity. Restrict the account to the two approved worker commands and disable forwarding at the server. A forced-command wrapper should match the complete original command against those two exact strings and dispatch a fixed executable. Never evaluate the received string as shell code.

For example, map the plan ID `worker_01` to `local` and `worker_02` to `lab-west` by supplying `worker_01=local` and `worker_02=lab-west` as separate operator bindings. Each host and each target must appear exactly once. Alias names start with a lowercase letter and contain up to 63 lowercase letters, digits, hyphens or underscores. Avoid multiple aliases for the same hardware. The reserved name `local` starts the bundled probe directly under the coordinator's existing launch controls. Local execution does not read the remote policy.

SSH uses batch mode, strict host verification, no terminal, no agent or X11 forwarding and no shared control socket. The plan cannot change a host alias, command or path. Both remote command forms are fixed.

```text
swg-test-web-worker login
swg-test-web-worker multi
```

## Wire format and failure handling

Send exactly one UTF-8 JSON line ending in LF and close stdin. The limit is 4,096 bytes and the input deadline is 15 seconds. Supply the fields `port`, `wasm_sha256`, `server`, `seconds`, `clients`, `stagger_ms` and `timeout_s`. Current Studio plans also supply the paired integer fields `reserve_mib` and `rss_per_client_mib` using the same ranges as the policy floors. The worker forwards both values unchanged. A partial pair always fails. Studio constructs this request from the approved cohort. Duplicate keys, extra fields, malformed numbers, additional lines and missing EOF are rejected before launch.

The probe inherits the worker process ID, signals, stdout and exit status. Stdout carries one JSON event per line. Require a verified build, advancing per-client frame evidence, a valid terminal `complete` record and a matching process exit. A login pass covers the login page. MULTI checks responsiveness while panels take foreground turns. Neither demonstrates authenticated gameplay.

A busy worker returns exit 75. Invalid input or missing setup returns exit 78. These pre-launch refusals emit one sanitized `complete` with an empty results array, a guard exit and `clean` set to true. The browser guard may also return 75 or 78 after gateway verification. Treat a silent exit, broken connection, unconfirmed teardown or missing final event as uncertain. Keep the affected reservations quarantined until an operator checks the remote scope, browser children and profile cleanup. Losing SSH does not prove a remote process stopped.

Run the offline transport tests from the Studio source root. They exercise the process handoff, admission lock and malformed messages with a disposable stand-in executable.

```sh
python3 -B -m unittest discover -s tests -p test_web_fleet_transport.py
```
