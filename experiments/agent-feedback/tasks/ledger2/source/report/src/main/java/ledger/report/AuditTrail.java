package ledger.report;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

/**
 * Keeps what the report booked, when an audit is asked for; otherwise it keeps nothing.
 */
final class AuditTrail {

    private final boolean enabled;
    private final List<String> entries = new ArrayList<>();

    AuditTrail(boolean enabled) {
        this.enabled = enabled;
    }

    void record(Supplier<String> entry) {
        if (enabled) {
            entries.add(entry.get());
        }
    }

    List<String> entries() {
        return List.copyOf(entries);
    }
}
