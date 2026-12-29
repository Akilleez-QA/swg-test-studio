# P11 observation and scheduling adapters

These modules support offline checks of the GCW contribution display and
the two-founder guild interaction. They include the bounded W3 scoring
and W8 page readers. They do not issue an assignment, activate a deployment,
supply a login or authorize an action. The guild admission and release
checks remain inactive. Live use requires matching server evidence and
actual UI state. An unavailable cursor or score stays unknown.

From this directory, run the synthetic checks with Node and Python 3.

    node --test gcw1219-studio/test248.mjs host1220-studio/check*.mjs dispatch1221-studio/check.mjs guild1222-studio/check.mjs guild1222-studio/launch.test.mjs observe1223-studio/client.test.mjs
    export PYTHONPATH="$PWD/dispatch1221-studio:$PWD/guild1222-studio:$PWD/../../disposable:$PWD/../.."
    (cd dispatch1221-studio && python3 -B -m unittest discover)
    (cd observe1223-studio && python3 -B -m unittest discover)

For source comparisons, set STUDIO_TEST_INPUTS to an offline root with
the pinned implementation ticket definitions and W4/auto1223 inputs.
The additional Node source comparison runs when that variable is set.
Run the following from the same directory with that variable and
PYTHONPATH set.

    (cd guild1222-studio && python3 -B -m unittest discover)

The optional dispatch1221-studio/pins.py script also checks the published
W2, W3, W4 and W8 source inputs at that root. None of these checks
requires an active board or running game service.
