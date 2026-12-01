package ledger.report;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ReportJobTest {

    @Test
    void books_every_valid_line_and_counts_the_rejected_ones() {
        String export = """
                date;region;category;code;quantity;price;channels
                2026-03-02;north;BK;ABC123;2;10.00;kiosk
                2026-03-02; north ;BK; ABC123 ;3;10.00;kiosk
                2026-03-02;NOWHERE;BK;ABC123;1;1.00;kiosk
                2026-03-03;south;TL;XYZ999;60;2.50;kiosk
                """;
        String report = ReportJob.standard().run(Exports.reader(export));
        assertTrue(report.contains("lines booked: 3, rejected: 1, articles: 2"), report);
        assertTrue(report.contains("BOOKS    NORTH  net          50.00 vat         3.50"), report);
        assertTrue(report.contains("TOOLS    SOUTH  net         135.00 vat        25.65"), report);
    }

    @Test
    void ranks_the_best_sellers_of_a_category_by_net_revenue() {
        String export = """
                date;region;category;code;quantity;price;channels
                2026-03-02;north;MU;AAA111;1;5.00;kiosk
                2026-03-02;north;MU;BBB222;1;9.00;kiosk
                2026-03-02;east;MU;AAA111;1;5.00;kiosk
                """;
        String report = ReportJob.standard().run(Exports.reader(export));
        int best = report.indexOf("MU-BBB222@N"), second = report.indexOf("MU-AAA111@");
        assertTrue(best > 0 && second > best, report);
    }

    @Test
    void the_same_export_gives_the_same_report() {
        String export = Exports.generate(7, 2_000, 300);
        assertEquals(ReportJob.standard().run(Exports.reader(export)), ReportJob.standard().run(Exports.reader(export)));
    }
}
