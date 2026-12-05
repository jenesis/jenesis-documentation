package ledger.ingest;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.function.Consumer;

/**
 * Reads an export line by line, skipping its header and blank lines and counting what it rejects.
 */
public final class OrderReader {

    private final LineParser parser;
    private int rejected;

    public OrderReader(LineParser parser) {
        this.parser = parser;
    }

    public void read(BufferedReader reader, Consumer<OrderLine> sink) {
        try {
            String header = reader.readLine();
            if (header == null || !header.startsWith("date")) {
                throw new IllegalArgumentException("An export starts with its header line");
            }
            for (String line = reader.readLine(); line != null; line = reader.readLine()) {
                if (line.isBlank()) {
                    continue;
                }
                try {
                    sink.accept(parser.parse(line));
                } catch (IllegalArgumentException | java.time.DateTimeException e) {
                    rejected++;
                }
            }
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    public int rejected() {
        return rejected;
    }
}
