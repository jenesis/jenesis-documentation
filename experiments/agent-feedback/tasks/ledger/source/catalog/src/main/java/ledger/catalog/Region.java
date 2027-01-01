package ledger.catalog;

public enum Region {
    NORTH, SOUTH, EAST, WEST;

    public static Region of(String code) {
        for (Region region : values()) {
            if (region.name().equalsIgnoreCase(code)) {
                return region;
            }
        }
        throw new IllegalArgumentException("Unknown region " + code);
    }
}
