package ledger.catalog;

public enum Category {
    BOOKS("BK", 7),
    MUSIC("MU", 19),
    GAMES("GA", 19),
    GARDEN("GD", 19),
    KITCHEN("KI", 19),
    TOYS("TO", 19),
    FOOD("FO", 7),
    TOOLS("TL", 19);

    private final String prefix;
    private final int vatPercent;

    Category(String prefix, int vatPercent) {
        this.prefix = prefix;
        this.vatPercent = vatPercent;
    }

    public String prefix() {
        return prefix;
    }

    public int vatPercent() {
        return vatPercent;
    }

    public static Category ofPrefix(String prefix) {
        for (Category category : values()) {
            if (category.prefix.equals(prefix)) {
                return category;
            }
        }
        throw new IllegalArgumentException("Unknown category prefix " + prefix);
    }
}
