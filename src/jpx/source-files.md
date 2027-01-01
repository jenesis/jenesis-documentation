---
order: 5
title: Running a source file
description: Run a single Java source file over the libraries it imports - no project, no build, and no paths to wire up.
---

jpx runs a Java source file as readily as a published module. Name the file, and jpx resolves every module it
imports, installs them once, and starts the program:

```bash
jpx Students.java Ada Alan
```

This suits a lesson, an exercise, or a script: a program that needs a library but no project around it.

## A program in one file

`Students.java` is a complete program. It is a compact source file, so it declares no class, and a single
`import module` line names the library it uses:

```java
import module tools.jackson.databind;

record Student(String name, int grade) {
}

void main(String... names) {
    ObjectMapper mapper = new ObjectMapper();
    for (String name : names) {
        IO.println(mapper.writeValueAsString(new Student(name, 1)));
    }
}
```

```text
{"name":"Ada","grade":1}
{"name":"Alan","grade":1}
```

A target that ends in `.java` is always a file, and everything after it is handed to the program. A file that
declares an ordinary class with a `main` method runs the same way.

jpx resolves each imported module as it resolves a [module name](/jpx/targets/) on its command line, together
with everything that module requires. A module the JDK holds, such as `java.base`, needs no resolving.

Only `import module` names a dependency. An `import` of a class or a package does not say which module it comes
from, so jpx resolves nothing for it.

The program is compiled in memory by `java` itself. A mistake in the source is reported as `java` reports it,
and no class file is written.

## Using more than one file

A program can refer to classes in other source files, and those files can import libraries of their own. Here
`Names.java` lies beside `Students.java`:

```java
import module org.apache.commons.lang3;

class Names {

    static String display(String name) {
        return StringUtils.capitalize(name);
    }
}
```

Once `Students.java` calls `Names.display(name)`, the same command resolves both libraries:

```bash
jpx Students.java ada alan
```

jpx follows references from file to file, into other packages as well. A file finds its neighbours the way
`java` does: a class `Names` in `Names.java`, in the folder its package names.

A file the program does not refer to is not read. One folder can therefore hold many independent exercises, and
running one never downloads the libraries of another.

<div class="note">
  A class that is only looked up by name, as <code>Class.forName</code> does, is not a reference jpx can follow.
  Import its module in the file that looks it up.
</div>

## Pinning versions

Without a version, jpx resolves the latest release of each module. To fix one, add a `@jenesis.pin` line to the
documentation comment of the `main` method:

```java
/**
 * Prints each named student as JSON.
 *
 * @jenesis.pin tools.jackson.databind 3.1.2
 * @jenesis.pin org.apache.commons.lang3 3.20.0
 */
void main(String... names) {
```

The line is the one a `module-info.java` carries (see *[Declaring a
dependency](/tool/dependencies/#declaring-a-dependency)*): the module, its version and, optionally, the checksum
of its jar as `SHA-256/<hash>`. A jar that does not match its checksum is not installed.

All pins belong to the `main` method you run, including those for a module that only another file imports. One
place then states every version the program runs on.

<div class="warning">
  A pin anywhere else is refused, and so is any other <code>@jenesis</code> tag: a program that needs one is
  better declared as a module of a project. The exception is another file's own <code>main</code> method. Its
  pins apply when you run that file, and are passed over when you run this one.
</div>

## What is reused between runs

The resolved modules are [installed](/jpx/installation/) once, under a folder named for what the program imports
and pins:

```text
~/.jenesis/jpx/source/<hash>/
```

Editing the code reuses that installation, and so does a second program with the same imports and pins. The
program itself is compiled on every run, unless you [keep its classes](#keeping-the-compiled-program).

An unpinned module stays at the version that was resolved first. To move it, pin the version you want. Adding or
removing an import also starts a new installation, for which unpinned modules resolve to their latest release
again.

## Keeping the compiled program

With `--compile`, jpx keeps the program's classes and starts from them, which suits a script you run often:

```bash
jpx --compile Students.java Ada Alan
```

The program is compiled again once one of its source files changes, a source file is added beside them, it resolves
to other modules, or it runs on another JDK. The classes of the earlier state are then replaced. They live under
`~/.jenesis/jpx/program/`, never beside your source.

`--aot` implies `--compile` and starts the program faster still, as
*[Starting faster](/jpx/installation/#starting-faster)* describes.

<div class="note">
  A source file below a <code>module-info.java</code> belongs to a module and is refused with
  <code>--compile</code>. Build such a module as a project instead.
</div>

## Flags

Every flag applies to a source file as it does to a module:

- **`--hash`** verifies the installed jars, neither the source file nor the
  [classes kept by `--compile`](/jpx/isolation-and-verification/#what-the-digest-does-not-cover).
- **`--docker`** resolves on the host and compiles and runs the program in the container. Source files outside the
  current working directory are mounted read-only. With `--compile`, the compiling happens on the host as well,
  which runs no code of the program.
- **`--java`** compiles and runs the program on the selected JDK.
- **`--pin`** prints the command that repeats the run. The versions have to come from the program itself, so jpx
  refuses while a module is unpinned and prints the lines to add:

```text
Students.java imports modules without a version, so that no command repeats this run - pin what
they resolved to in the documentation comment of its main method:

/**
 * @jenesis.pin tools.jackson.databind 3.3.1
 * @jenesis.pin org.apache.commons.lang3 3.22.0
 */
```

{% demos 83 %}
