package kestrel.rangeset;

/** Binary searches over an ascending array of longs. */
final class Bounds {

    private Bounds() {
    }

    /** The index of the first key that is not less than {@code key}, or the length where every key is less. */
    static int lower(long[] keys, long key) {
        int low = 0;
        int high = keys.length;
        while (low < high) {
            int middle = (low + high) >>> 1;
            if (keys[middle] < key) {
                low = middle + 1;
            } else {
                high = middle;
            }
        }
        return low;
    }

    /** The index of the first key that is greater than {@code key}, or the length where none is. */
    static int upper(long[] keys, long key) {
        int low = 0;
        int high = keys.length;
        while (low < high) {
            int middle = (low + high) >>> 1;
            if (keys[middle] <= key) {
                low = middle + 1;
            } else {
                high = middle;
            }
        }
        return low;
    }
}
