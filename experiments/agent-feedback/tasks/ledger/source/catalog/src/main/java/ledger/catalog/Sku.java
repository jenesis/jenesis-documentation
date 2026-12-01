package ledger.catalog;

import java.util.Objects;

/**
 * A stock keeping unit: what a line of an order sells, in the region it is sold in. Two SKUs are the same when they
 * name the same article of the same category in the same region.
 */
public final class Sku {

    private final Category category;
    private final Region region;
    private final String code;
    private final int hash;

    public Sku(Category category, Region region, String code) {
        this.category = Objects.requireNonNull(category);
        this.region = Objects.requireNonNull(region);
        this.code = Objects.requireNonNull(code);
        this.hash = 31 * category.hashCode() + region.ordinal();
    }

    public Category category() {
        return category;
    }

    public Region region() {
        return region;
    }

    public String code() {
        return code;
    }

    public String label() {
        return category.prefix() + "-" + code + "@" + region.name().charAt(0);
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Sku sku
                && category == sku.category
                && region == sku.region
                && code.equals(sku.code);
    }

    @Override
    public int hashCode() {
        return hash;
    }

    @Override
    public String toString() {
        return label();
    }
}
