package @@PKG@@;

/** A @@noun@@ that can be reserved, and how many @@CAPACITY_OF@@ it takes. */
public record @@Noun@@(String name, int capacity) {

    public @@Noun@@ {
        if (name.isBlank()) {
            throw new IllegalArgumentException("A @@noun@@ needs a name");
        }
        if (capacity < 1) {
            throw new IllegalArgumentException("A @@noun@@ takes at least one of its @@CAPACITY_OF@@, not " + capacity);
        }
    }
}
