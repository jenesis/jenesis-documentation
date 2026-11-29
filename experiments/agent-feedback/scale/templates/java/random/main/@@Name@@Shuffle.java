package @@PKG@@;

/** Orders and picks with a @@TITLE@@ generator. */
public final class @@Name@@Shuffle {

    private @@Name@@Shuffle() {
    }

    /** Puts the values into a random order, every order equally likely. */
    public static void shuffle(int[] values, @@Name@@Random random) {
        for (int i = values.length - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);
            int swapped = values[i];
            values[i] = values[j];
            values[j] = swapped;
        }
    }

    /** The numbers from 0 up to, but not including, {@code size} in a random order. */
    public static int[] permutation(int size, @@Name@@Random random) {
        int[] values = new int[size];
        for (int i = 0; i < size; i++) {
            values[i] = i;
        }
        shuffle(values, random);
        return values;
    }

    /** {@code count} different numbers from 0 up to, but not including, {@code size}, in ascending order. */
    public static int[] choose(int size, int count, @@Name@@Random random) {
        if (count < 0 || count > size) {
            throw new IllegalArgumentException("Cannot choose " + count + " of " + size);
        }
        int[] chosen = new int[count];
        int taken = 0;
        for (int value = 0; value < size && taken < count; value++) {
            if (random.nextInt(size - value) < count - taken) {
                chosen[taken++] = value;
            }
        }
        return chosen;
    }
}
