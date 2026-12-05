package ledger.catalog;

/**
 * An amount in cents. Arithmetic is exact; a division rounds half up, as the tax office asks.
 */
public record Money(long cents) implements Comparable<Money> {

    public static final Money ZERO = new Money(0);

    public static Money parse(String text) {
        int dot = text.indexOf('.');
        if (dot < 0) {
            return new Money(Long.parseLong(text) * 100);
        }
        String fraction = text.substring(dot + 1);
        if (fraction.length() > 2) {
            throw new IllegalArgumentException("More than two decimals in " + text);
        }
        long whole = Long.parseLong(text.substring(0, dot));
        long cents = Long.parseLong(fraction.length() == 1 ? fraction + "0" : fraction);
        return new Money(whole * 100 + (whole < 0 ? -cents : cents));
    }

    public Money plus(Money other) {
        return new Money(Math.addExact(cents, other.cents));
    }

    public Money times(long factor) {
        return new Money(Math.multiplyExact(cents, factor));
    }

    public Money percent(int percent) {
        long scaled = Math.multiplyExact(cents, percent);
        return new Money(Math.floorDiv(scaled + 50, 100));
    }

    @Override
    public int compareTo(Money other) {
        return Long.compare(cents, other.cents);
    }

    @Override
    public String toString() {
        long abs = Math.abs(cents);
        String sign = cents < 0 ? "-" : "";
        long fraction = abs % 100;
        return sign + abs / 100 + "." + (fraction < 10 ? "0" : "") + fraction;
    }
}
