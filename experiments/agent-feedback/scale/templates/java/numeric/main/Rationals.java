package kestrel.numeric;

import java.util.Collection;
import java.util.List;

/** Operations over several fractions at once. */
public final class Rationals {

    private Rationals() {
    }

    public static Rational sum(Collection<Rational> values) {
        Rational total = Rational.ZERO;
        for (Rational value : values) {
            total = total.plus(value);
        }
        return total;
    }

    public static Rational mean(Collection<Rational> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("No values have no mean");
        }
        return sum(values).dividedBy(Rational.of(values.size()));
    }

    public static Rational min(Collection<Rational> values) {
        return values.stream().min(Rational::compareTo)
                .orElseThrow(() -> new IllegalArgumentException("No values have no minimum"));
    }

    public static Rational max(Collection<Rational> values) {
        return values.stream().max(Rational::compareTo)
                .orElseThrow(() -> new IllegalArgumentException("No values have no maximum"));
    }

    /** Splits {@code total} into parts proportional to {@code weights}; the parts add up to the total exactly. */
    public static List<Rational> share(Rational total, List<Rational> weights) {
        Rational weight = sum(weights);
        if (weight.signum() <= 0) {
            throw new IllegalArgumentException("The weights must add up to more than zero");
        }
        return weights.stream().map(part -> total.times(part).dividedBy(weight)).toList();
    }
}
