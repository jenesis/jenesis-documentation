package @@PKG@@.test;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import @@RANDOM_PKG@@.@@Name@@Random;
import @@PKG@@.@@Name@@Histogram;
import @@PKG@@.@@Name@@Reservoir;
import @@PKG@@.@@Name@@WeightedChoice;
import org.junit.jupiter.api.Test;

class @@Name@@SampleTest {

    @Test
    void keepsEverythingUntilTheSampleIsFull() {
        @@Name@@Reservoir reservoir = new @@Name@@Reservoir(5, new @@Name@@Random(1));
        reservoir.offer(10);
        reservoir.offer(20);
        assertArrayEquals(new long[] {10, 20}, reservoir.sample());
        assertEquals(2, reservoir.seen());
        assertThrows(IllegalArgumentException.class, () -> new @@Name@@Reservoir(0, new @@Name@@Random(1)));
    }

    @Test
    void drawsTheKnownSample() {
        @@Name@@Reservoir reservoir = new @@Name@@Reservoir(8, new @@Name@@Random(@@SEED@@L));
        for (long value = 0; value < 1000; value++) {
            reservoir.offer(value * value);
        }
        assertArrayEquals(new long[] {@@RESERVOIR@@}, reservoir.sample());
    }

    @Test
    void samplesEveryValueAboutAsOften() {
        @@Name@@Random random = new @@Name@@Random(77);
        @@Name@@Histogram histogram = new @@Name@@Histogram(50);
        for (int round = 0; round < 3000; round++) {
            @@Name@@Reservoir reservoir = new @@Name@@Reservoir(5, random);
            for (int value = 0; value < 50; value++) {
                reservoir.offer(value);
            }
            for (long value : reservoir.sample()) {
                histogram.record((int) value);
            }
        }
        assertEquals(15000, histogram.total());
        double[] even = new double[50];
        java.util.Arrays.fill(even, 1);
        assertEquals(@@CHI_RESERVOIR@@, histogram.chiSquared(even), 1e-9);
        assertTrue(histogram.chiSquared(even) < 120);
    }

    @Test
    void choosesInProportionToTheWeights() {
        @@Name@@WeightedChoice choice = new @@Name@@WeightedChoice(1, 0, 2, 3, 4);
        @@Name@@Random random = new @@Name@@Random(@@SEED@@L);
        @@Name@@Histogram histogram = new @@Name@@Histogram(choice.size());
        for (int draw = 0; draw < 20000; draw++) {
            histogram.record(choice.next(random));
        }
        assertEquals(0, histogram.count(1));
        assertArrayEquals(new long[] {@@WEIGHTED@@},
                new long[] {histogram.count(0), histogram.count(2), histogram.count(3), histogram.count(4)});
        assertEquals(0.4, histogram.share(4), 0.02);
        assertTrue(histogram.chiSquared(1, 0, 2, 3, 4) < 30);
    }

    @Test
    void refusesWeightsThatCannotBeChosenFrom() {
        assertThrows(IllegalArgumentException.class, () -> new @@Name@@WeightedChoice());
        assertThrows(IllegalArgumentException.class, () -> new @@Name@@WeightedChoice(0, 0));
        assertThrows(IllegalArgumentException.class, () -> new @@Name@@WeightedChoice(1, -1));
        assertThrows(IllegalArgumentException.class, () -> new @@Name@@WeightedChoice(Double.NaN));
        assertEquals(Double.POSITIVE_INFINITY, pointMass().chiSquared(0, 1));
        assertThrows(IllegalArgumentException.class, () -> pointMass().chiSquared(1));
    }

    private static @@Name@@Histogram pointMass() {
        @@Name@@Histogram histogram = new @@Name@@Histogram(2);
        histogram.record(0);
        return histogram;
    }
}
