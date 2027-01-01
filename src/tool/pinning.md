---
order: 7
title: Pinning & bills of materials
description: Freezing the resolved closure at exact versions and SHA-256 checksums recorded in your own sources, enforcing those pins, and sharing a curated set of them through a bill of materials.
---

*[Dependencies](/tool/dependencies/#declaring-a-dependency)* pinned a single module at a version you chose.
Jenesis aims further: a pin for **every** dependency in the transitive closure, each with the **SHA-256
checksum** of its jar, and a checksum for every POM read to resolve it, written for you rather than by hand and
committed with your sources. A later build that reads a jar or a POM whose bytes do not match the recorded
checksum **fails**, so the build is resistant to a supply-chain swap at a coordinate you already trusted. The second half of the chapter is how to share one
such record across modules and projects instead of repeating it.

## Recording the pins

You rarely write pins by hand. The `pin` selector resolves the closure, hashes each jar, and rewrites your
sources:

```bash
java build/jenesis/Make.java pin
```

It is opt-in - not part of `build` - and it writes into your project tree rather than under `target/`: a
`@jenesis.pin` tag per dependency in a **modular** project, a line per dependency in a `<!--jenesis.pin ...-->`
comment in a **`pom.xml`** project. Commit the result and the pin set travels with the project. `pin` runs the
build it pins, so whatever the changed versions reach is built again, a module's tests included;
`-Djenesis.test.skip=true` leaves the tests to the next build. It runs last, after `stage` and a
[dry release](/tool/publishing/#rehearsing-and-publishing-a-release), so the tool a release plugin resolves is
pinned too.

In a `pom.xml`, the pins change nothing Maven resolves: `pin` writes no `<dependencyManagement>` entry, and
every entry, an imported bill of materials and every comment stay as written. A `-SNAPSHOT` is given no
checksum, as it is published again under its version. The main code and the tests of a `pom.xml` share its one
comment, so where they resolve a coordinate at different versions, its line takes the version the POM declares
itself, which the other half then resolves as well. A module of a `pom.xml` project inherits the
`<!--jenesis.plugin-->` comments of a parent POM within the project, but its `<!--jenesis.pin-->` comment is its
own: `pin` writes one into every module's POM, and a parent's is not read for it.

```xml
<!--jenesis.pin
maven/org.apache.commons/commons-parent/pom 69 SHA-256/d50d...a9bb
org.apache.commons/commons-text 1.12.0 SHA-256/de02...a15f
maven/org.apache.commons/commons-text/pom 1.12.0 SHA-256/b2d4...334f
maven/org.apache/apache/pom 31 SHA-256/555d...91cc
-->
```

`pin` is project-wide, and a `+<module>` selector beside it narrows `build` rather than the pin. To pin one
module, name its step - `<path>` is the module's folder with `+` in place of `/`, as the step's folder under
`target/` is named:

```bash
java build/jenesis/Make.java pin/module-api+client
```

In a `module-info.java` that declares no `@jenesis.release`, `pin` adds that tag too, with the release of the
JDK the build runs on. It changes none that is there, and adds none where `jenesis.project.release` names the
release of every module. See [Choosing the Java version](/tool/building-and-running/#choosing-the-java-version).

A pin in `module-info.java` reads:

```java
/**
 * @jenesis.pin org.apache.commons.text 1.12.0 SHA-256/8f2b...c41
 */
module demo.app {
    requires org.apache.commons.text;
}
```

A project on the [JEP 467](https://openjdk.org/jeps/467) Markdown form declares them in `///` comments
instead, and `pin` writes back in whichever form the comment already uses - creating a `/** … */` only where
there is no comment at all, so a project never ends up with one of each.

<div class="warning">
  <strong>Explanatory prose goes above the tag block, never below or between the tags.</strong> A javadoc tag
  owns every line beneath it until the next tag, so a paragraph written under a <code>@jenesis.pin</code>
  arrives as part of that pin's value. Jenesis rejects such a declaration and quotes the absorbed text back
  at you; the fix is always to move the description into the comment's body.
</div>

<div class="tip">
  Re-run <code>pin</code> whenever you change a dependency; it refreshes the versions and checksums from the
  new closure. To record versions without checksums, pass <code>-Djenesis.pin.checksum=false</code>. The
  digest defaults to SHA-256 and is set with <code>-Djenesis.project.digest=&lt;algorithm&gt;</code>.
</div>

In the `modular_to_maven` layout, which a `module-info.java` project uses by default, a module name pins the
module a `requires` names, and everything that module's POM brings in is pinned by its Maven coordinate. To
hold one of those at another version, change its coordinate line:

```java
/**
 * @jenesis.pin org.apache.commons.text 1.12.0
 * @jenesis.pin org.apache.commons/commons-lang3 3.17.0
 */
module demo.app {
    requires org.apache.commons.text;
}
```

commons-text's POM asks for commons-lang3 3.14.0; the coordinate line overrides it wherever the closure
reaches it, and the next `pin` records the checksum of the version you chose.

A coordinate with a type or a classifier is longer than `<groupId>/<artifactId>`, so it is written with its
repository in front, as `maven/<groupId>/<artifactId>/jar/<classifier>` names the type `jar` and a
classifier.
Without the `maven/`, the group ID would read as a dependency group, and the build refuses such a token,
naming the spelling to write.

A refresh rewrites every line of the closure it resolved and removes every other line, except those of a
group this run resolved no closure for: the documentation tool's pins, in a group of their own that only
`-Djenesis.project.documentation=true` resolves, survive a run that does not build documentation.
`-Djenesis.pin.retain` chooses what survives:

| Value | Keeps a line the refresh did not write when |
| --- | --- |
| `groups` (default) | the run resolved nothing in its group |
| `all` | always - for a project built in more than one layout, since `modular` pins a transitive module by its name where `modular_to_maven` pins it by its Maven coordinate |
| `none` | never |

`-Djenesis.print.pins=true` reports every line a refresh kept:

```
[KEPT]      ./source/store/module-info.java: kept, resolved by no closure: dokka/maven/org.jsoup/jsoup 1.16.1 SHA-256/1f11...e901
```

Each module resolves its own closure, and nothing makes two modules agree on a version. `pin/divergence`
writes every coordinate the project pins at more than one version into `divergence.properties`, naming the
versions and the modules holding each, and `-Djenesis.print.divergence=true` prints the same:

```
[DIVERGED]  main/maven/org.slf4j/slf4j-api is pinned at 2.0.13 (greeter-testing), 2.0.16 (app greeter greeter-test)
```

That is not a failure - more than one version is legitimate until you decide otherwise - but it is the signal
that a shared [bill of materials](#sharing-pins-a-bill-of-materials) is overdue.

## Pinning the POMs

A Maven dependency is resolved from more than its jar: its POM names its dependencies, its parent POM
contributes versions and properties, and an imported bill of materials manages versions in turn. `pin`
therefore writes a line for every POM the resolution read - a dependency's own, every parent, every imported
bill of materials - with the coordinate's type `pom` and the checksum of that file:

```java
/**
 * @jenesis.pin maven/org.apache.commons/commons-parent/pom 69 SHA-256/d50d...a9bb
 * @jenesis.pin org.apache.commons/commons-text 1.12.0 SHA-256/de02...a15f
 * @jenesis.pin maven/org.apache.commons/commons-text/pom 1.12.0 SHA-256/b2d4...334f
 * @jenesis.pin maven/org.apache/apache/pom 31 SHA-256/555d...91cc
 */
```

commons-text's POM names `commons-parent` 69 as its parent, which in turn names `org.apache:apache` 31. A POM
line pins one file and selects nothing. The version a parent or an imported bill of materials is read at is
the one the POM naming it writes, as Maven reads it, so two libraries naming two versions of the same parent
are two files and two lines: `commons-parent` 69 imports `junit-bom` 5.10.2 while JUnit 5.11.3's own POMs
read `junit-bom` 5.11.3, so a project testing commons-text with JUnit 5.11.3 pins a line for each. Without a checksum, a line of type `pom` keeps its other meaning: the
version of a dependency declared with `<type>pom</type>`.

<div class="note">
  A pin checks the bytes a repository serves, and git never touches those. A Maven repository committed to the
  project and read through a <code>file:</code> URI is the exception: git on Windows checks text files out with
  CRLF line endings under <code>core.autocrlf</code>, and a POM checked out that way no longer matches a pin
  written on another machine. Mark such a folder in <code>.gitattributes</code>, as <code>libs/** -text</code>,
  so git stores and checks out its files byte for byte.
</div>

## Pinning one variant of a module

Some libraries publish several jars under one coordinate - same module name, different bytes - distinguished
by a *classifier*. Because a module name has exactly one artifact on the module path, the classifier is a
**value on the pin** rather than part of the coordinate, written with a leading colon:

```java
/**
 * @jenesis.pin mutiny.zero :jdk-flow:0.4.3 SHA-256/0556f076...
 */
module demo.classifier {
    requires mutiny.zero;
}
```

The pin stays keyed by the bare module name, so it applies wherever that module turns up in the closure -
directly or transitively - and exactly one variant is ever present, mirroring the module path's own rule. The
classified jar takes the place of the module's own jar on every path, and the pin's checksum describes the
classified jar. This works in both modular layouts, and for a module named by an
[alias](/tool/dependencies/#naming-a-library-that-has-no-module-name) as well.

A module of the same build is selected by its classifier alone, without a version or a checksum, since it is
resolved as it is built:

```java
/**
 * @jenesis.pin demo.natives :platform-a
 */
module demo.app {
    requires demo.natives;
}
```

It resolves to the variant declared by that module's
[`classifiers.properties`](/tool/publishing/#publishing-variants-of-a-jar). Where that file declares the classifier
only in a profile that is not active, the build fails and names the profile to activate; where no file declares
it, the build names the file to write. A `pom.xml` selects a variant of a module of the same build with a
`<classifier>` on the dependency, as Maven does.

### Choosing the variant per machine

Where a classifier commits to one variant, a **platform guard** declares several and lets the build pick. Each
pin line may end with a parenthesised guard, and the line whose guard matches the machine wins:

```java
/**
 * @jenesis.pin org.openjfx.javafx.base :linux:21.0.3 SHA-256/...
 * @jenesis.pin org.openjfx.javafx.base :win:21.0.3 SHA-256/... (windows)
 * @jenesis.pin org.openjfx.javafx.base :mac-aarch64:21.0.3 SHA-256/... (macos,aarch64)
 */
```

The active platform is a set of **tokens**: the detected operating system and chipset, one of
`windows`/`linux`/`macos` plus one of `x86_64`/`aarch64`. A guard matches when *all* its tokens are active, the
most specific match wins, and an unguarded line is the fallback. Every variant stays committed with its own
checksum. Selection only decides which checksum-validated line applies, so the build stays reproducible on
every machine.

`-Djenesis.platform.<token>=true` adds a token and `=false` removes a detected one. That is how
`-Djenesis.platform.linux=false -Djenesis.platform.windows=true` cross-resolves a Windows closure from a Linux
host, and how a free-form token (`fips`, `musl`) names a build flavour of your own. The same `[<guard>]` suffix
works on a `pom.xml`'s `<!--jenesis.pin ... -->` block, where it selects a coordinate's version per platform.

<div class="warning">
  Two equally specific guards fail the build, while an unmatched guard with no fallback simply leaves the
  module unpinned.
</div>

{% demos 28, 29, 68 %}

## Enforcing the pins

How strictly the recorded pins are enforced is controlled by one property,
`-Djenesis.dependency.pin`:

| `-Djenesis.dependency.pin` | Versions | Checksums |
| --- | --- | --- |
| *(unset - the default)* | honoured where pinned | verified where a pin carries one; a dependency with no checksum is allowed |
| `strict` | honoured | **required** - any third-party dependency, or POM read to resolve one, without a pinned checksum fails the build |
| `versions` | honoured | not verified |
| `ignore` | float freely | not verified |

The default already validates every checksum you have recorded, a POM's included; a mismatch always fails
the build. **Strict**
mode goes further and refuses to build at all until *nothing* is left unpinned, which is what you want in CI
once a project is fully pinned. Run `pin`, commit, then build under `-Djenesis.dependency.pin=strict` so no
new un-vetted artifact can slip in unnoticed.

Strict pinning is checked in a step of its own, `pinned`, over what the resolution recorded as unpinned, so
switching it on or off resolves nothing again. The step names the first coordinate without a checksum:

```text
[FAILED]   build/maven/compose/module/build-module-/dependencies/artifacts/pinned: java.lang.IllegalStateException: No checksum pinned for maven/org.apache.commons/commons-lang3/3.14.0 (strict pinning is enabled)
```

Strict mode pairs well with the `managed` resolution strategy from
*[Dependencies](/tool/dependencies/#letting-nothing-in-that-you-did-not-name)*. Because `pin` writes the whole
resolved closure, a pinned project satisfies `managed` as it stands, and the strategy keeps it that way. The two
answer different questions: strict pinning asks whether every artifact has a checksum, `managed` asks whether
every version was a decision somebody wrote down.

<div class="note">
  First-party artifacts built within the project are exempt from the strict checksum requirement - only
  third-party jars pulled from a repository must be pinned. So a multi-module project's own modules never need
  a checksum to satisfy strict mode.
</div>

A pinned project that has built once holds everything it needs in `.jenesis/artifacts` and in the machine's local
Maven repository and local module folder, so it can build with `-Djenesis.repository.offline=true`, a fresh
checkout of it as well. That downloads nothing and fails the build with the URL of any file the local caches
lack - see *[Dependencies](/tool/dependencies/#how-fresh-the-metadata-is)*.

{% demos 30 %}

## Updating a dependency

Pins freeze the closure, so a pinned project never picks up a newer version on its own. To move a dependency,
name it to the `pin` selector, several at once separated by commas:

```bash
java -Djenesis.pin.update=org.junit.jupiter@5.13.4,org.slf4j build/jenesis/Make.java pin
```

```
[UPDATED]   org.junit.jupiter/junit-jupiter 5.11.3 -> 5.13.4
[UPDATED]   org.junit.platform/junit-platform-engine 1.11.3 -> 1.13.4
...
```

Each is written as its pin is - `<module>`, `<groupId>/<artifactId>` or `<group>/<repository>/<coordinate>` -
and `@<version>` asks for that version. Without it, a dependency the project requires moves to its newest
release. Everything a named dependency brings in is resolved again with it, a test runner the build adds
follows its framework, and every other pin holds, as does the pin of a dependency the project requires itself
and you did not name.

- **In a `pom.xml`**, the version belongs to the POM: change the `<version>`, or that of the imported BOM, and
  name the dependency without one.
- **A version pinned by hand** for something a dependency brings in can fall back to what the new release asks
  for. The run prints it as `[LOWERED]`; name it as well, with its version, to keep it.
- **A name nothing resolves** fails the run before any pin is written.
- **A tool a plugin resolves**, in a group such as `checkstyle:tool`, is updated by deleting the pins of its
  group and running `pin`.

The setting is read from the command line alone, so no file of the project can hold it, and it works in a
project that sets strict pinning.

## Refreshing the pins

To resolve the whole project afresh rather than one dependency, change the versions of the dependencies you
declare and run `pin` with the enforcement turned off:

```bash
java -Djenesis.dependency.pin=ignore build/jenesis/Make.java pin
```

`ignore` sets the recorded checksums aside and keeps a pinned version only for a dependency the project
declares directly; every other version is resolved afresh, one you pinned by hand included. `pin` then
rewrites each `pom.xml` (or `module-info.java`) with the resulting versions and freshly computed checksums.

Resolving afresh does not by itself mean newer: versions are chosen by the
*[resolution strategy](/tool/dependencies/#choosing-a-different-strategy)*, as in any build. To move the
closure forward, pick the strategy for the refresh. `stable` takes the newest version of each Maven
coordinate that is not a pre-release, declared ones included:

```bash
java -Djenesis.dependency.pin=ignore -Djenesis.resolver.maven=stable build/jenesis/Make.java pin
```

<div class="warning">
  An update or a refresh <em>establishes</em> trust rather than enforcing it. Because it has no checksum to
  verify a new version against, and a refresh sets the old ones aside, it re-blesses whatever the repository currently serves; a swapped artifact would be
  written in as an accepted pin just the same. Run it only on a <strong>trusted machine</strong> against a
  <strong>trusted repository</strong>, review the resulting diff, and commit it. Every subsequent build then
  enforces the new pins against the artifacts you just vetted.
  <em><a href="/tool/securing-the-supply-chain/#provenance-who-produced-the-bytes">Recording who signed a dependency</a></em> closes
  exactly this gap: it checks who signed an artifact before a checksum for it is written.
</div>

## Sharing pins: a bill of materials
Pins written per module are exact but repetitive: the same versions recur across modules, and across projects
that want to stay in step. A **bill of materials** is that same pin set in one file, imported instead of
repeated. A module then declares only *what* it requires while the BOM decides *which version* and *which
bytes*.

A local BOM is a `pin-<name>.properties` file in the project's BOM location - by default the same
`build.jenesis/` [configuration folder](/tool/configuration/) everything else uses. Its keys name a module or a
Maven `<groupId>/<artifactId>`, as a pin does, and its values are a version and an optional checksum:

```properties
# build.jenesis/pin-lang3.properties
org.apache.commons.lang3 = 3.20.0
org.apache.commons/commons-lang3 = 3.20.0 SHA-256/69e5c9fa...263f4
```

A module imports it with a `@jenesis.bom` tag, which mirrors `@jenesis.pin`:

```java
/**
 * @jenesis.bom pin-lang3.properties
 * @jenesis.bom org.slf4j/slf4j-bom 2.0.16
 */
module demo.bom {
    requires org.apache.commons.lang3;
    requires org.slf4j;
}
```

The second line shows the other source a BOM can come from: **a published Maven BOM**, whose
`<dependencyManagement>` is imported the way Maven imports it, parent chains and nested imports included. A
third form names a module, which resolves a BOM published under that module name through the module index
or from your local module repository, versioned and checksummed, or floating to the latest published file.

{% demos 21 %}

### Which source seals how much

The three forms differ in how far they can be sealed, and that difference is the whole reason to know which
one you are importing:

| Source | Written as | Checksums |
| --- | --- | --- |
| A local file | `pin-<name>.properties` | Whatever the file records - byte-stable, so entries can carry hashes and need no pins at all. |
| A published module BOM | `<module> [<version> [<algorithm>/<hash>]]` | The reference itself is content-verified; strict pinning requires the hash. |
| A Maven BOM | `<groupId>/<artifactId> <version>` | The reference carries none: `pin` records the checksum of the BOM's POM, of its parents and of what it imports as [POM lines](#pinning-the-poms), beside the resolved artifacts. |

All three satisfy `-Djenesis.dependency.pin=strict`, a Maven BOM by way of the POM and artifact pins `pin`
writes for it and for what resolves through it. Precedence is local-first: an explicit `@jenesis.pin` always overrides a BOM entry,
and when two BOMs manage the same coordinate the **last declared wins**, so broad curation is declared first
and local refinement last.

### Importing a file into every module

A build of many modules names its local files once, in `jenesis.properties`, rather than in each
declaration:

```properties
jenesis.dependency.boms=pin-project.properties
```

Every `module-info.java` then imports the file as if it began with the tag, so what a module declares itself
wins: its own `@jenesis.bom` lines come later, and a `@jenesis.pin` overrides any BOM. Several files are
separated by commas, and `launcher/pin-project.properties` imports one into the `launcher` group. A
[profile](/tool/building-and-running/) may name another file, which tries other versions across the whole
build without a change to any module.

Such a file usually holds a library under its module name and under its Maven coordinate. A `@jenesis.pin`
that moves the library therefore names both; naming one of them stops the build, which reports that the two
versions conflict.

Only local files are named this way: a published BOM keeps its tag, as that line is where `pin` records its
version and checksum. A `pom.xml` does not read the setting, as a parent POM serves the purpose there.

{% demos 33 %}

### What `pin` does with a BOM

By default it writes no `@jenesis.pin` line for a coordinate a BOM already supplies, removes one that has
become redundant, and pins the BOM reference itself by content. `-Djenesis.pin.bom=flatten` inverts the
migration: the BOM declarations go and the closure is pinned in full.

### One file for every module

Most projects want one version of each library across all of their modules. Name the file that holds them in
`jenesis.properties`:

```properties
jenesis.pin.bom=build.jenesis/pin-project.properties
```

`pin` then writes what every module resolves to that file, and adds the line that imports it to every
`module-info.java`:

```java
@jenesis.bom pin-project.properties
```

The pins the file holds leave the declarations. The line is written ahead of a module's own `@jenesis.bom`
lines, so what those name still wins, and the declarations build the same without the setting.

The first `pin` creates the file, and every other build refuses to run without it, as it would resolve whatever
versions are the newest. A module that does not have the line yet, such as one added later, reads the file as a
default until the next `pin` writes it. The file must lie in the project's BOM location and be named
`pin-<name>.properties`.

Where two modules resolve a library at different versions, `pin` names both and writes neither the file nor a
declaration. The first `pin` has no checksums to check against, so run it without
`-Djenesis.dependency.pin=strict`.

To let a [profile](/tool/building-and-running/) choose the file instead, leave it out of the declarations: name
it in `jenesis.pin.file` and import it with
[`jenesis.dependency.boms`](#importing-a-file-into-every-module). `jenesis.pin.bom` and `jenesis.pin.file` are
not set together.

### Refreshing a bill of materials

A project that keeps its pins in a local BOM can have `pin` write that file rather than the module
declarations. `-Djenesis.pin.file` names the file:

```bash
java -Djenesis.pin.file=build.jenesis/pin-project.properties build/jenesis/Make.java pin
```

Nothing imports that file by itself. To start one for a whole project, see
[One file for every module](#one-file-for-every-module).

The run writes the union of every module's closure to that one file, in the keys `@jenesis.bom` reads: a
module under its own name, a Maven artifact as `<groupId>/<artifactId>`, and anything carrying a type or a
classifier under its repository. First-party modules of the project are left out, for the same reason a pin
never records them: they are built, not resolved.

The file names no group. A module chooses one each time it imports the file: `@jenesis.bom
pin-project.properties` reads it into the `main` group, and `@jenesis.bom launcher/pin-project.properties`
into the `launcher` group. Which groups the file holds is `-Djenesis.pin.groups`: `main` by default, a
comma-separated list such as `main,launcher`, or `*` for every group. A file holds one version of each
coordinate, so `pin` refuses to write one in which those groups resolve a coordinate at two versions, and names
both with the module and group behind each. That is why a tool's own group - the linter or alternative
compiler a build module resolves for itself, apart so that its versions need not agree with the
application's - is rarely named.

Every other group is pinned in the module declarations as it is without the file, so a tool's closure keeps
its `@jenesis.pin <name>:tool/...` lines. Where a module imports the file into a group the file holds, that
group's own pin lines are removed, as a line in the declaration would override the file. A `pom.xml` never
reads the file and keeps every pin in its POMs.
