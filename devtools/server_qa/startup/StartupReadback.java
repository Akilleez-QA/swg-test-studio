package script.test;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicBoolean;

/** Direct QA startup call only. The caller owns startup and game-thread selection. */
public final class StartupReadback {
    private static final AtomicBoolean attempted = new AtomicBoolean();

    private StartupReadback() {}

    // StartupObservation is a fixed, internal, build-supplied projection.
    // It must return only approved labels and flags, never raw settings.
    public static Optional<Map<String, Map<String, Object>>> capture() {
        if (!attempted.compareAndSet(false, true)) return Optional.empty();
        try {
            Map<String, Map<String, Object>> rows = new LinkedHashMap<>();
            for (Map.Entry<String, Map<String, Object>> entry : StartupObservation.observe().entrySet()) {
                String label = entry.getKey();
                if (rows.size() >= 64 || !identifier(label) || rows.containsKey(label))
                    return Optional.empty();
                Map<String, Object> row = new LinkedHashMap<>();
                for (Map.Entry<String, Object> field : entry.getValue().entrySet()) {
                    String name = field.getKey();
                    Object value = field.getValue();
                    if (row.size() >= 16 || !identifier(name) || row.containsKey(name))
                        return Optional.empty();
                    if (!(value instanceof Boolean) && !(value instanceof String &&
                            ((String) value).matches("[A-Za-z0-9_-]{1,16}")))
                        return Optional.empty();
                    row.put(name, value);
                }
                rows.put(label, Collections.unmodifiableMap(row));
            }
            return rows.isEmpty() ? Optional.empty() : Optional.of(Collections.unmodifiableMap(rows));
        } catch (RuntimeException | LinkageError unavailable) {
            return Optional.empty();
        }
    }

    private static boolean identifier(String name) {
        return name != null && name.matches("[A-Za-z][A-Za-z0-9_.-]{0,95}");
    }
}
