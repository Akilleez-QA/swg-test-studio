# Optional startup readback

Compile `StartupReadback.java` for Java 11 only in the QA build, together
with the tester's package-private `script.test.StartupObservation`. Its
static `Map<String, Map<String, Object>> observe()` must make only local,
read-only game-thread queries. Use fixed, reviewed labels and project values
to flags or finite literal choices before returning. Never copy raw settings,
identifiers of players, free text or exception messages. The shape checks
bound size and types. They cannot determine the origin of a token.

The existing `script.planet.planet_base.OnUniverseComplete(obj_id self)`
runs on the game thread for multiple objects. In the QA build only, inside
the host's already identified normal startup after effective settings load,
on the selected authoritative object, use this expression once and pass
the optional result directly to the host's existing startup reporting code.

```java
var projection = script.test.StartupReadback.capture();
```

The callback by itself cannot identify startup. In the matching game source
`ServerUniverse::updateAndValidateData` triggers it on authority acquisition
and subsequent updates. Skip the call if startup or owner selection is
unknown. Never call it from a later update, login, command or readiness poll.
The normal trigger must continue regardless of observation availability.
No script attachment, startup scheduling, reporting destination or new game
interface is installed by compiling this class.

The first call consumes the opportunity before invoking the fixed observer.
Repeated and recursive calls, unavailable linkage, runtime errors, an empty
projection or invalid data return an empty optional. The guard lasts for
one loaded class. The host must exclude reloads and other workers from the
same startup. There is no wait or retry. The immutable ordered copy allows
64 rows of up to 16 fields each. Labels are ASCII identifiers up to 96
characters. Values are booleans or single ASCII tokens up to 16 characters.
Missing fields remain absent. This result establishes neither readiness
nor the provenance of a setting.

For offline verification only, compile the hook with
`tests/StartupReadbackTest.java` in an isolated output directory. Run
`script.test.StartupReadbackTest` in a fresh JVM for each of `valid`,
`invalid`, `excess`, `missing`, and `exception`. Exclude the entire tests
directory from game builds.
