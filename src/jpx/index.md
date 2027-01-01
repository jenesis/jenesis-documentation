---
order: 1
title: Introduction
description: What jpx is and why it exists - run any published module or Maven artifact with one command.
---

**jpx runs an already-published module or Maven artifact with one command.** Point it at a target and it
resolves the dependency closure, installs it once under your home directory, and launches the main entry
point. It is `npx` for Java: a way to run a released tool without cloning, building, or wiring up its paths
by hand. It also [runs a source file](/jpx/source-files/) of your own over the libraries that file imports.

```bash
jpx org.junit.platform.console --version
```

That resolves the JUnit console launcher and its dependencies, installs them, and runs the tool. The
`--version` is passed straight through to the launched program.

## Getting jpx

A package manager installs jpx as a command of its own, with no project and no build tool around it. A JDK,
version 25 or newer, is the only prerequisite:

```bash
sdk install jpx                  # SDKMAN
brew install jenesis/tap/jpx     # Homebrew
scoop bucket add jenesis https://github.com/jenesis/scoop-bucket && scoop install jpx   # Scoop

jpx org.junit.platform.console --version
```

jpx also ships inside the [Jenesis build tool](/tool/). Every project that carries the tool's sources under
`build/jenesis/` - whether they arrived through `jenesis-init`, the curl bootstrap, or the git submodule
described in the tool's [Getting started](/tool/getting-started/) - has jpx in that folder, launched by the JDK
directly:

```bash
java build/jenesis/Jpx.java org.junit.platform.console --version
```

With [JBang](https://www.jbang.dev), neither is needed: the `jenesis/jenesis` repository carries a JBang
catalogue with a `jpx` alias, which runs the released jpx from Maven Central on a JDK that JBang downloads
where the machine has none of version 25 or newer:

```bash
jbang jpx@jenesis/jenesis org.junit.platform.console --version
```

JBang verifies less of what it downloads than a package manager does, as the tool's
[Getting started](/tool/getting-started/#jbang) describes.

All three run the same program and take the same arguments. The examples in this section write `jpx`.

The same three steps - resolve, install, launch - are also a public API, so a program of your own can run a
published module too.

{% demos 83 %}

## What's in this section

1. **Introduction** - you are here.
2. **Choosing a target** - the target grammar: a module name or Maven coordinate, a version, an entry
   point.
3. **Installation & caching** - where installs live, what the descriptor records, and what makes an install
   safe to reuse.
4. **Isolation & verification** - running the launched program in a container and pinning it to a trusted
   digest.
5. **Running a source file** - a single Java file, or a few, run over the modules they import.
6. **Using jpx from Java** - the same resolve, install, and launch sequence as an API.
7. **Reference** - every flag, the exit codes, and the API surface in one table.
