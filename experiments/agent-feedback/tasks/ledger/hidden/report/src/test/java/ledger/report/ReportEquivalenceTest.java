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
        assertEquals("88e82148f6809d9607e1fd778b8aa6951606ae73d68d84b88094a2d1216d8d0f", digest, report);
    }
}
