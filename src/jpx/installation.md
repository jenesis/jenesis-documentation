---
order: 3
title: Installation & caching
description: Where resolved targets install, what the descriptor records, and how an install stays consistent under crashes and concurrency.
---

jpx installs every resolved target once and reuses it across runs. Each target lives under:

```
~/.jenesis/jpx/<layout>/<name>@<version>/
```

The layout is how the target was resolved: `modular_to_maven` for a module name resolved through poms,
`modular` for `--modular`, which resolves over module descriptors, and `maven` for a coordinate. Each keeps
its own installations, so the same target asked for in two ways never hands one resolution's jars to the
other. The modules a [source file](/jpx/source-files/) imports have no name of their own to install under, and
live in `~/.jenesis/jpx/source/`, named by a hash.

The folder holds the closure's jars in one flat directory beside a `jpx.properties` **descriptor**. The
descriptor records the module path, the class path, the entry point, and a deterministic **SHA-256 digest
over all the jars**:

```properties
name=org.junit.platform.console
version=6.1.3
mainClass=org.junit.platform.console.ConsoleLauncher
mainModule=org.junit.platform.console
modulepath=org.apiguardian.api-1.1.2.jar,org.jspecify-1.0.0.jar,org.junit.platform.commons-6.1.3.jar,…
checksum=SHA-256/ed5600ef861c7e86cab68c134c6ca0cf3b5265e5f2697c16576281452aa1e2dd
```

One more key, `javaOptions`, appears when the module path is not self-contained - when it carries an
automatic module, or a class-path jar sits beside it. It then holds `--add-modules=ALL-MODULE-PATH,ALL-DEFAULT`,
the flag the launch needs to root the whole path, and jpx passes it to `java` for you.

The digest is what a later launch checks an installation against; the next chapter shows how.

## Named for what you asked, not what resolved

The folder is named for what you asked for, so the same tool named as a module and as a coordinate installs
twice, under the layout each was resolved by. The second lands under
`maven/org.junit.platform--junit-platform-console@6.1.3`, since a folder name cannot carry the coordinate's
colon. The jars, and therefore the digest, are the same: a jar is named for the module it carries, whichever
way you asked for it.

The paths are not. The `modulepath` above is what a module name produces: each jar placed as it describes a
module. The coordinate's descriptor lists those same jars as a `classpath` and records no `mainModule`,
because a coordinate names an artifact rather than a module.

Because the most recently installed version of a name is preferred over a fresh resolution, an unpinned
target pays for a download only on its first run.

## No build required

jpx does not need a local Maven repository. Where `~/.m2/repository` exists, downloads pass through it and
are hard-linked into the installation folder; where it does not exist, they land in the installation folder
directly. A machine that has never run a build, and has no `~/.m2` at all, installs a target just the same.

## Starting faster

`--aot` has the JVM keep an ahead-of-time (AOT) cache of the classes a program loads, and start from it:

```bash
jpx --aot org.junit.platform.console@6.1.3 --version
```

The first run trains the cache, which takes that run a moment longer. Every later run starts from it. It works for
a module name, a Maven coordinate and a source file alike.

- **The first run decides what the cache holds.** Let it do what the later runs will do. A run that only prints a
  version teaches the JVM little about the rest of the program.
- **One cache is kept per target and entry point**, under `~/.jenesis/jpx/aot/`. Another JDK or another `-J` option
  trains it anew and replaces it. Delete the folder to train again yourself.
- **A program stopped with Ctrl-C is trained as well.** The next run completes the cache from what was recorded.
- **While one run trains, others start without the cache** rather than waiting for it.

A cache of a small program takes some ten to twenty megabytes.

jpx is a Java program as well, so an installed `jpx` also keeps a cache for itself. The first run with `--aot`
creates it after your program has ended, once for each JDK, which adds a few seconds to that one run. It does so
again after jpx was updated or moved. Later runs with `--aot` start from it, and runs without the option never use it. It lies in the `aot` folder of the jpx
installation, beside the jar it is made of. Where you cannot write to that folder, jpx starts without it.

<div class="warning">
  <code>--hash</code> verifies the installed jars, not the cache. See
  <a href="/jpx/isolation-and-verification/#what-the-digest-does-not-cover">what the digest does not cover</a>
  before you use both, above all in CI.
</div>

## An incomplete install never launches

The descriptor is written **last**, on purpose. A download that crashes midway leaves no descriptor, so jpx
recognises the install as incomplete and redoes it rather than launching a half-populated folder. Two
processes installing the same target coordinate through a **file lock**, so concurrent `jpx` invocations do
not collide.
