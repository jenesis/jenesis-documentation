package ledger.pricing;

import java.util.Map;
import java.util.TreeMap;

/**
 * What a sales channel charges the shop, in basis points of the net. Reported once per channel.
 */
public final class ChannelFees {

    private static final Map<String, Integer> BASIS_POINTS = new TreeMap<>(Map.of(
            "web", 0, "app", 150, "store", 0, "partner", 900, "phone", 250));

    private ChannelFees() {
    }

    public static int basisPoints(String channel) {
        synchronized (BASIS_POINTS) {
            return BASIS_POINTS.getOrDefault(channel, 0);
        }
    }

    public static Iterable<String> channels() {
        return BASIS_POINTS.keySet();
    }
}
