package kestrel.convert;

/** Turns a text into a value, and throws an {@link IllegalArgumentException} for a text it cannot read. */
@FunctionalInterface
public interface Converter<T> {

    T convert(String text);
}
