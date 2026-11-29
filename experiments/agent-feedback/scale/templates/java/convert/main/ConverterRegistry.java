package kestrel.convert;

import java.util.Collections;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

/** Converters by name. */
public final class ConverterRegistry {

    private final Map<String, Converter<?>> converters = new TreeMap<>();

    public <T> ConverterRegistry register(String name, Converter<T> converter) {
        if (name.isBlank()) {
            throw new IllegalArgumentException("A converter needs a name");
        }
        if (converters.putIfAbsent(name, converter) != null) {
            throw new IllegalArgumentException("A converter named " + name + " is registered already");
        }
        return this;
    }

    public boolean supports(String name) {
        return converters.containsKey(name);
    }

    public Set<String> names() {
        return Collections.unmodifiableSet(converters.keySet());
    }

    public Object convert(String name, String text) {
        Converter<?> converter = converters.get(name);
        if (converter == null) {
            throw new ConversionException(name, "no such converter", null);
        }
        try {
            return converter.convert(text);
        } catch (ConversionException e) {
            throw e;
        } catch (RuntimeException e) {
            throw new ConversionException(name, "cannot read '" + text + "'", e);
        }
    }

    public <T> T convert(String name, String text, Class<T> type) {
        Object value = convert(name, text);
        if (!type.isInstance(value)) {
            throw new ConversionException(name, "yields a " + value.getClass().getSimpleName()
                    + ", not a " + type.getSimpleName(), null);
        }
        return type.cast(value);
    }
}
