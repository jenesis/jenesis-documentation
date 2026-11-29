package kestrel.convert.test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import kestrel.convert.ConverterRegistry;
import kestrel.convert.Converters;
import org.junit.jupiter.api.Test;

class StandardConvertersTest {

    /** Each row: the name of a converter and a text it reads. */
    private static final String[][] SAMPLES = {
@@CONVERTER_SAMPLES@@
    };

    @Test
    void everyContributedConverterIsRegistered() {
        ConverterRegistry registry = Converters.standard();
        assertEquals(SAMPLES.length + 4, registry.names().size());
        for (String[] sample : SAMPLES) {
            assertTrue(registry.supports(sample[0]), sample[0]);
        }
    }

    @Test
    void everyContributedConverterReadsItsSample() {
        ConverterRegistry registry = Converters.standard();
        for (int round = 0; round < 200; round++) {
            for (String[] sample : SAMPLES) {
                assertNotNull(registry.convert(sample[0], sample[1]), sample[0]);
            }
        }
    }
}
