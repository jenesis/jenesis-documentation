package scheduler.test;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Map;
import scheduler.Main;
import org.junit.jupiter.api.Test;

class MainTest {

    @Test
    void greeting_is_hello_world() {
        assertEquals(Map.of("hello", "world"), Main.greeting());
    }
}
