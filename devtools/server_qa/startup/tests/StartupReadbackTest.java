package script.test;

import java.util.LinkedHashMap;
import java.util.Map;

// Synthetic compile partner only. Never include this source in a QA build.
final class StartupObservation {
    static int calls;
    static final Map<String, Object> row = new LinkedHashMap<>();
    static String mode;

    static Map<String, Map<String, Object>> observe() {
        calls++;
        if (StartupReadback.capture().isPresent()) throw new AssertionError();
        if ("missing".equals(mode)) throw new NoClassDefFoundError();
        if ("exception".equals(mode)) throw new IllegalStateException();
        row.put("present", true);
        row.put("label", "ok");
        if ("invalid".equals(mode)) row.put("label", "unprojected text");
        Map<String, Map<String, Object>> rows = new LinkedHashMap<>();
        rows.put("Example.field", row);
        if ("excess".equals(mode))
            for (int i = 0; i < 64; i++) rows.put("Extra" + i, row);
        return rows;
    }
}

public final class StartupReadbackTest {
    public static void main(String[] args) {
        StartupObservation.mode = args[0];
        var result = StartupReadback.capture();
        if (StartupReadback.capture().isPresent() || StartupObservation.calls != 1)
            throw new AssertionError();
        if (!"valid".equals(args[0])) {
            if (result.isPresent()) throw new AssertionError();
            return;
        }
        StartupObservation.row.clear();
        var rows = result.orElseThrow();
        var row = rows.get("Example.field");
        if (!row.equals(Map.of("present", true, "label", "ok"))) throw new AssertionError();
        try { row.clear(); throw new AssertionError(); } catch (UnsupportedOperationException expected) {}
        try { rows.clear(); throw new AssertionError(); } catch (UnsupportedOperationException expected) {}
    }
}
