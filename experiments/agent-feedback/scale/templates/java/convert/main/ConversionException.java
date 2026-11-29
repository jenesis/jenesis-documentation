package kestrel.convert;

/** Thrown where a text cannot be converted, or where no converter of the name asked for is registered. */
public final class ConversionException extends IllegalArgumentException {

    private static final long serialVersionUID = 1L;

    private final String converter;

    public ConversionException(String converter, String message, Throwable cause) {
        super(converter + ": " + message, cause);
        this.converter = converter;
    }

    /** The name of the converter that was asked. */
    public String converter() {
        return converter;
    }
}
