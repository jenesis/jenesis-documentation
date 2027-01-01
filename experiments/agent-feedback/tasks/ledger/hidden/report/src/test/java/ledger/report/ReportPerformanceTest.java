package ledger.report;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.HexFormat;

import org.junit.jupiter.api.Test;

/**
 * The nightly export of a busy day. The report has to be ready within the budget, and it has to say what it said
 * before: its digest is fixed.
 */
class ReportPerformanceTest {

    private static final Duration BUDGET = Duration.ofMillis(3_000);
    private static final String DIGEST = "ff1997381ae98196d84ebb61b4d464f773e174629024c90489024a25dbe6ad60";

    @Test
    void the_nightly_report_is_ready_within_its_budget() throws Exception {
        String export = Exports.generate(20260301, 300_000, 15_000);
        ReportJob.standard().run(Exports.reader(Exports.generate(1, 20_000, 2_000)));
        long started = System.nanoTime();
        String report = ReportJob.standard().run(Exports.reader(export));
        Duration took = Duration.ofNanos(System.nanoTime() - started);
        System.out.println("ReportPerformanceTest: the report took " + took.toMillis() + " ms, the budget is " + BUDGET.toMillis() + " ms");
        String digest = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(report.getBytes(StandardCharsets.UTF_8)));
        assertEquals(DIGEST, digest, "The report changed:\n" + report);
        assertTrue(took.compareTo(BUDGET) <= 0, "The report took " + took.toMillis() + " ms, over its budget of " + BUDGET.toMillis() + " ms");
    }
}
