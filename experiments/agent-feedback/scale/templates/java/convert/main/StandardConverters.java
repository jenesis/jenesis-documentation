package kestrel.convert;

@@CONVERTER_IMPORTS@@

/** The converters of the modules this one is built on. */
final class StandardConverters {

    private StandardConverters() {
    }

    static void registerAll(ConverterRegistry registry) {
@@CONVERTER_LINES@@
    }
}
