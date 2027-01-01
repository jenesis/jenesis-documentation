package navigation;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Map;
import org.junit.jupiter.api.Test;

class MainTest {

    @Test
    void greeting_is_hello_world() {
        assertEquals(Map.of("hello", "world"), Main.greeting());
    }
}
