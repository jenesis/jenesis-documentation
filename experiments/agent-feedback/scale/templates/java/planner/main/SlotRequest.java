package kestrel.planner;

import java.util.List;
import kestrel.range.Range;

/** A request for an interval of {@code duration} minutes, inside the window, in which every resource is free. */
public record SlotRequest(List<String> resources, long duration, Range window) {

    public SlotRequest {
        if (resources.isEmpty()) {
            throw new IllegalArgumentException("A slot is requested for at least one resource");
        }
        if (duration <= 0) {
            throw new IllegalArgumentException("The duration must be positive, not " + duration);
        }
        resources = List.copyOf(resources);
    }
}
