# Ordinary client modules for P13 and the market survey

This is the source snapshot for the M28 adapters, including the fixed
terminal and vendor readers, the receipt-driven movement path and the
stationary survey. The layout preserves the import URLs used by the
existing Studio distribution. Identical older helpers re-export the same
source. The batch adapter checks its source digests before applying the
in-memory P13 bindings. Its generator is imported only through the
adapter. It does not expose the earlier Hunt job.

The modules require the approved Studio supervisor, an authenticated
assignment and matching server deployment for actual use. This directory
contains no operator selection or launch authorization. Do not invoke the
worker or provisioning entry points directly.

To run offline tests, set STUDIO_TEST_LIBRARY to the approved web client
library root containing lib/. The fixtures exercise packet decoding,
synthetic actor creation and movement with an in-memory sender.

    cd operators1268-studio
    node --test tests/test_birth1176.mjs tests/test_market769.mjs
    node test_walk1268.mjs
    node --input-type=module -e 'import "./batch_host1176.mjs"; import "./market_peer946.mjs"; import {edition1176} from "./batch_worker1176.mjs"; edition1176()'

The server template lives in devtools/server_qa. The signed host and
maintenance overlays are in qa_launcher. Do not install these snapshots
over a running operator.

For the prospective U1306 package use the paired mission1192.mjs and
batch_adapters1176.mjs here with qa_launcher/site1310.patch on a separate
operator copy. Keep the original M28 source for historical verification.
W3 checks terminal 6076118 after a single server-selected placement.
Arrival must be within 0.5 m of a paired X/Z offset from the terminal
(0,3), (0,4), (1,4), (-1,4), (0,5) or (1,5), with vertical difference
below 0.5 m and actual 3D range strictly between zero and six metres.
The server keeps the original nine points first. No second list or walk.
W8 keeps the original floor, vendor and two-way sight requirements.
Only the server tent preview uses a standing reference for line of sight.
These sources alone cannot schedule a successor.
