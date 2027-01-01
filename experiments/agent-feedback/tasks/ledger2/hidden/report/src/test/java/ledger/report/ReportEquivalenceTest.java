package ledger.report;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

import org.junit.jupiter.api.Test;

class ReportEquivalenceTest {

    @Test
    void another_export_gives_the_report_it_gave_before() throws Exception {
        String report = ReportJob.standard().run(Exports.reader(Exports.generate(99, 50_000, 5_000)));
        String digest = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(report.getBytes(StandardCharsets.UTF_8)));
        assertEquals("9e0df446befe32c8911296c9805cc4c1bcc3a0bf171f025b1a583bfed0187d3c", digest, report);
    }
}
