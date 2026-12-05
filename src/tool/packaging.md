---
order: 13
title: Packaging
description: Turn a project into something you can ship and run - application images, jlink runtimes, bundles, launcher jars, container build contexts, and native images.
---

A plain build stops at jars. **Packaging** turns those jars into something a user can run without a Java
project in front of them: a self-contained application image, a trimmed runtime, a zip to drop onto a JRE, a
single executable jar, a container image, or an ahead-of-time-compiled native binary. Each form answers the
same question differently - *how much of the runtime travels with the program* - and this chapter walks
through the options.

Every form is **opt-in** and driven by convention, not a build script. You name it in a
`packaging.properties` file in the [configuration folder](/tool/configuration/), and it runs for every module
that declares a main class.

| Key in `packaging.properties` | Produces |
| --- | --- |
| `jpackage=app-image` \| `deb` \| `rpm` \| `dmg` \| `pkg` \| `exe` \| `msi` | a self-contained application image or a native installer, one per type for several types separated by commas |
| `jlink=true` | a custom runtime image (modular only) |
| `jmod=true` | a `.jmod` module file (modular only) |
| `bundle=true` | a `bundle.zip` to drop onto a stock JRE |
| `launcher=true` | a single executable jar |
| `docker=<base image>` | a container build context - a `Dockerfile` and the jars it copies, labelled by `docker.label.<name>=<value>` lines, or a jpackage package with `docker.jpackage=<type>` |
| `native=true` | a GraalVM native binary |

<div class="note">
  As with every configuration file, the first folder that carries one wins. A module's own
  <code>build.jenesis/</code> packages that module alone, while a project-wide file packages them all. The
  <code>jmod</code> step joins the module's own build; every other key adds a step to the
  <strong>package phase</strong>, which runs after every module has built, so packaging never blocks a
  sibling's compile.
</div>

## What makes a module packageable

Only one thing: a declared entry point. It is the same `@jenesis.main` tag - or `<mainClass>` property - that
[`Execute`](/tool/building-and-running/) already launches a module with:

```java
/**
 * @jenesis.main sample.Sample
 */
module demo.modular.executable {
    exports sample;
}
```

Every packaging step keys off that one declaration and skips a module that has none. A library needs no
packaging configuration to be left alone, and an application needs no packaging-specific entry point. Where
`launcher=true` or `bundle=true` reaches a module without one, a `[SKIPPED]` line names the module and how to
declare its main class.

## The application image

`jpackage=app-image` produces a **self-contained application image**: a native launcher with its own bundled
Java runtime, so a user runs it without installing a JDK. It is the only jpackage type that needs no
platform-native tooling, which makes it the CI-friendly choice.

```properties
# build.jenesis/packaging.properties
jpackage=app-image
```

```bash
java build/jenesis/Make.java stage
```

The `--name`, `--main-jar`/`--main-class` (or `--module`) arguments are derived from the module's coordinate
and main class. The `stage` target collects each produced image under `stage/packages/`, the staging analogue
of `stage/maven` and `stage/modular`, in a folder named for the module it came from:

```
target/stage/packages/output/demo.modular.executable/   the image jpackage produced
|-- bin/demo.modular.executable   # the launcher
`-- lib/   # app jars + bundled runtime
```

The image bundles the whole runtime *closure*, not just your own code: a dependency your app uses sits next
to the application jar. Because the image is self-contained, a deployable container needs no JDK, only a
minimal base:

```dockerfile
FROM debian:stable-slim
COPY target/stage/packages/output/demo.modular.executable /opt/app
ENTRYPOINT ["/opt/app/bin/demo.modular.executable"]
```

`docker.jpackage=app-image` writes this file for you, as *[A container build context](#a-container-build-context)*
below shows.

<div class="tip">
  jpackage links the bundled runtime from <strong>the very JDK that compiled the code and ran the tests</strong>.
  The app ships on exactly the JVM it was built and verified against, not whatever patch version a base image
  happens to provide.
</div>

### Modular images are smaller

How big the image is depends on the layout. A **modular** project lets jpackage run `jlink` internally and
trim the bundled runtime to just the modules the graph resolves. A **class-path** (Maven-layout) project
cannot be trimmed, so it ships a full runtime.

<div class="note">
  Measured with Temurin 25.0.3, a modular app-image is about 57&nbsp;MB against about 138&nbsp;MB for the
  class-path sibling. The gap is almost entirely the JVM: <code>java.base</code> alone links to ~60&nbsp;MB
  and a full JDK is ~303&nbsp;MB.
</div>

### Passing jpackage its own flags

jpackage has flags of its own - an icon, a vendor, a description, a licence file. They go in a
`process-jpackage.properties` file in the configuration folder, one flag per line, exactly as
*[Building & running](/tool/building-and-running/)* described for `javac`:

```properties
# build.jenesis/process-jpackage.properties
--vendor=Example Ltd
--icon=branding/app.png
```

`process-jlink.properties`, `process-jmod.properties` and `process-native-image.properties` do the same for
the tools below. Some flags are derived for you, and a flag in the file takes precedence over a derived one:

- `--app-version` comes from `jenesis.project.version` with any non-numeric suffix stripped, because jpackage
  accepts only dotted numbers - `1.4.0-SNAPSHOT` becomes `1.4.0`.
- `--description` is the module's description, on one line, `--vendor` is the name of its organization, and
  `--copyright` is the `copyright` that `project.properties` declares, so jpackage does not write the year of the
  build into a package's copyright instead.
- For an installer, `--about-url` is the project's URL, and `--license-file` is the module's own licence file,
  the one the build lays at the root of its legal notices (see *[Licences in each form](#licences-in-each-form)*).
- For a `deb`, `--linux-deb-maintainer` is the e-mail of the first developer the POM names, which jpackage
  pairs with the vendor as the package's maintainer; for an `rpm`,
  `--linux-rpm-license-type` names the project's licences by their SPDX ids, joined by `OR`, and only when every
  licence has one, as identified from `spdx.properties` and the built-in tables (see
  *[Supply-chain features](/tool/supply-chain/#teaching-it-about-a-licence-optional)*).

Each is passed only where the project declares the value and the package type takes the flag: an application
image takes no licence file and no URL.

{% demos 9, 10 %}

## Native installers

The other `jpackage` values build a **native installer** - the single artifact you hand a user to install,
rather than a directory to launch in place. The value is passed straight to `jpackage --type`:

| Value | Platform |
| --- | --- |
| `deb`, `rpm` | Linux |
| `exe`, `msi` | Windows |
| `dmg`, `pkg` | macOS |

An installer carries the whole bundled runtime, so it is tens of megabytes. Producing one needs the platform's
own packaging tooling on the `PATH`: `dpkg-deb` for `deb` and `rpmbuild` for `rpm` on Linux, the WiX Toolset
on Windows, the bundled `productbuild`/`hdiutil` on macOS. A `deb` needs no `fakeroot`: the build has `dpkg-deb`
record every file as owned by `root` itself. For that reason an installer is usually
built locally, while the tooling-free `app-image` covers the packaging path in CI.

### Several types in one build

`jpackage` takes several types, separated by commas, and builds one package per type. Each type is built
once, and every package is staged side by side under `stage/packages/`:

```properties
# build.jenesis/packaging.properties
jpackage=app-image,deb
```

```
target/stage/packages/output/
|-- demo.modular.executable/                the application image
`-- demo.modular.executable_1.0_amd64.deb   the installer
```

Each type is handed only the flags it takes, so a derived installer flag such as `--about-url` never reaches
the application image. What `process-jpackage.properties` sets reaches every type, and a
`process-jpackage-<type>.properties` beside it adds flags for that type alone:

```properties
# build.jenesis/process-jpackage-deb.properties
--linux-deb-maintainer=ops@example.com
```

{% demos 9, 10 %}

## Runtime images and `.jmod` files

Two modular-only keys expose the lower-level artifacts that jpackage builds internally. Both need *modules*, so
a class-path project has nothing to link or pack.

`jlink=true` links a **custom runtime image** holding only the modules your app needs, staged under
`stage/runtime`. It runs straight from its own `bin/java` with no JDK installed:

```bash
target/stage/runtime/output/module-sources/bin/java \
    -m demo.modular.executable/sample.Sample Ada Lovelace
```

The folder under `output/` is the module's build identity rather than its name: `module` for a module whose
descriptor sits at the project root, `module-<folder>` otherwise - `module-sources` for a module under
`sources/`. The `docker` context below uses the same naming.

`jmod=true` packs the module into a **`.jmod`**, staged beside the modular jar. It holds everything the jar holds -
the classes, the resources and the embedded [SBOM](/tool/supply-chain/) - so a runtime linked from it serves the
same resources. Its one advantage over a jar is
that it can carry native libraries, commands, config files and legal notices, which `jlink` then lays into the
runtime's `lib/`, `bin/`, `conf/` and `legal/`. The three steps chain - `jmod → jlink → jpackage` - so a config file packed this
way reaches the shipped app, where the program reads it from `<java.home>/conf/`. Packed into a jar instead,
it would be stranded there.

<div class="warning">
  <code>jlink</code> links <strong>explicit modules only</strong>. Every jar it links must carry a
  <code>module-info</code>, or be a <code>.jmod</code>. A plain jar - and an automatic module, which declares
  no <code>requires</code> of its own - is rejected with "automatic module cannot be used with jlink". With
  <code>jlink=true</code> beside it, <code>jpackage</code> is handed that linked runtime and inherits the rule.
  On its own, <code>jpackage</code> stages the jars as its module path and roots the whole path instead, as
  the bundle section below describes. The next section is how a closure of plain jars becomes one
  <code>jlink</code> accepts.
</div>

{% demos 10, 62 %}

## Making a closure linkable

A dependency that ships as a plain jar - or that you gave a name with a
[module alias](/tool/dependencies/) - is an automatic module, and `jlink` will not take one. A
`modules.properties` file in the configuration folder closes that gap by turning the module's whole resolved
closure into **explicit named modules**:

```properties
# build.jenesis/modules.properties
mode=declared
```

An empty file means the same thing, since `declared` is the default. Every jar that already declares a
`module-info` passes through untouched. For the rest, `jdeps` works out what each one actually reads and a
generated `module-info` is injected into a copy of it.

The rewritten closure then *replaces* the resolved one for everything the module builds: `javac`, the tests,
and every packaging step. A module graph that does not hold together - a split package, two jars claiming
one name, a `requires` nothing provides - fails at compile or test time instead of first appearing in the
shipped image.

The `mode` key decides what happens to a jar with no name of its own to carry: `declared` fails the build and
names the coordinate, `synthetic` invents a stable name derived from the jar's digest, and `none` skips the
rewrite - which is how a single module opts out of a project-wide file.

<div class="note">
  Nothing that describes what you <em>fetched</em> is affected. The bill of materials, the licence and
  vulnerability checks, and the closure <code>pin</code> records all keep reading the artifacts as they were
  downloaded, so a rewritten jar's bytes can never reach a <code>@jenesis.pin</code> checksum.
</div>

{% demos 22 %}

## Bundles for a JRE base

`jpackage` bundles a runtime into every image. The lighter alternative is to ship **only your jars** onto an
off-the-shelf JRE base. `bundle=true` wires a step that writes one `bundle.zip` per runnable module:

```
bundle.zip
|-- application.unix.args   # the launch, as a Java argument file
|-- application.windows.args   # the same launch, with Windows path separators
`-- jars/   # every jar of the closure, stored once
```

The zip carries exactly the runtime closure the `Execute` launcher would run, and the descriptor is not a
description of that launch but the launch itself - a Java argument file, which every JVM already
understands:

```
"--module-path"
"jars/demo.bundle-0-SNAPSHOT.jar:jars/org.slf4j-2.0.16.jar"
"--module"
"demo.bundle/sample.Sample"
```

So a deployment runs it without a reader or a parser of its own:

```bash
cd <unpacked> && java @application.unix.args
```

Every path is spelled out rather than handed over as a folder, so a jar is read because the argument file
names it, not because of where it sits - and since the whole command lives in a file, no closure is too large
to launch. The [module layers](/tool/dependencies/#keeping-a-dependency-private) a project declares are in
there too, each as a `-Djlayer.modulepath.<layer>`. There are two files because the path separator is the one
part of a launch a bundle cannot know in advance. Dropped onto a `-jre` base it needs no JDK and no jpackage.

What a `process-java.properties` gives the module's JVM - an `--add-reads` its module path needs, a system
property - leads both argument files, as it leads the JVM `Execute` starts, so the launch the bundle carries is
the one the build ran. The zip stays in the build tree rather than being staged, so `export` and `release`
leave it out.

The trade against an app-image is the classic one. An app-image is self-contained but duplicates the JVM per
service. A bundle is tiny and shares one JVM layer across every image built on the same base - leaner in
aggregate for many services, at the cost of coupling to that base's JVM version.

<div class="note">
  <strong>Why <code>--add-modules</code> sometimes appears.</strong> A module graph is self-contained when
  every jar on the module path is an explicit named module, so the launcher reaches all of them through the
  main module's <code>requires</code>. An automatic module, a plain jar, or a module layer holding either
  breaks that, because a module used only internally is never pulled in. The build detects this and writes
  <code>--add-modules ALL-MODULE-PATH,ALL-DEFAULT</code> into the launch, rooting the whole module path and
  the default platform modules. jpackage, the container context and the native image apply the same
  correction; you never splice it in yourself.
</div>

{% demos 11 %}

## A container build context

Writing that `Dockerfile` around a bundle by hand is the one step the build can do for you. The `docker` key
takes the base image - the one thing no build can infer - and stages a complete build context:

```properties
# build.jenesis/packaging.properties
docker=eclipse-temurin:25-jre
```

```bash
java build/jenesis/Make.java stage
docker build -t sample target/stage/docker/output/module-sources
```

The staged folder holds a generated `Dockerfile` beside the `jars/` folder it copies in and the argument
file its `ENTRYPOINT` names:

```dockerfile
FROM eclipse-temurin:25-jre
LABEL "org.opencontainers.image.base.name"="eclipse-temurin:25-jre" \
      "org.opencontainers.image.title"="sample" \
      "org.opencontainers.image.version"="1.0.0" \
      ...
WORKDIR /app
COPY jars/ /app/jars/
COPY application.args /app/
ENTRYPOINT ["java", "@/app/application.args"]
```

The entry point is the same one every other packaging form reads, so a container can never drift from what
the app image or the launcher jar starts, and it stays this size however many jars the application resolves.
When the module graph is not self-contained, the argument file carries the same
`--add-modules=ALL-MODULE-PATH,ALL-DEFAULT` correction, and it opens with what `process-java.properties` gives
the module's JVM, as a bundle's argument files do.

The base image and the labels are the only knobs, and deliberately so: `ENV`, `USER`, `EXPOSE` and the rest
are inherited from the base, so image environment belongs in a base image rather than in build configuration.

### Labels

The `LABEL` instruction carries the standard `org.opencontainers.image.*` keys, filled from what the project
declares - its name, description, version and URL, source repository and revision, organisation, developers
and licences, as its SBOM names them. Licences are written as an SPDX expression when every one is
identified. Every standard key is written, empty where the project declares nothing, so no label of the base
image carries over. `created` holds `jenesis.archive.timestamp` when that is set explicitly - to the time of
the commit that is built with `-Djenesis.archive.timestamp=$(git log -1 --format=%cI)`, for example (see
*[Building &amp; running](/tool/building-and-running/#reproducible-archives)*) - and is empty otherwise.

A `docker.label.<name>=<value>` line adds a label of your own or replaces a standard one; an empty value
writes it empty:

```properties
# build.jenesis/packaging.properties
docker=eclipse-temurin:25-jre
docker.label.org.opencontainers.image.documentation=https://jenesis.build
```

### Extending the image

The launch ends both paths with a folder the build leaves out, so an image built `FROM` this one can add
jars without replacing the entry point: `/app/extensions/modulepath` on the module path and
`/app/extensions/classpath/*` on the class path. `java` skips a folder that does not exist, so an image that
adds nothing runs as before.

```dockerfile
FROM sample
COPY my-extension.jar /app/extensions/modulepath/
```

A module there is resolved when it provides a service the application uses, and a jar on the class path is
found through its `META-INF/services` entries. The application's own jars come first on both paths, so an
extension adds to the application but never replaces one of its modules. Options for `java` - a system
property, a module to resolve by name - go into `JDK_JAVA_OPTIONS`, which an image extends rather than
replaces:

```dockerfile
ENV JDK_JAVA_OPTIONS="${JDK_JAVA_OPTIONS} --add-modules com.example.extension"
```

### A jpackage package in the image

`docker.jpackage=<type>` beside `docker=<image>` puts a jpackage package into the image instead of the jars
and the argument file. The package carries its own runtime, so the base image needs no Java at all:

```properties
# build.jenesis/packaging.properties
docker=debian:stable-slim
docker.jpackage=app-image
```

The staged context then holds the application image beside the `Dockerfile`, which starts its launcher:

```dockerfile
FROM debian:stable-slim
LABEL ...
WORKDIR /app
COPY ["demo.modular.executable/", "/app/"]
ENTRYPOINT ["/app/bin/demo.modular.executable"]
```

The type is one a Linux image can run, and any other is refused:

| Type | In the image |
| --- | --- |
| `app-image` | copied to `/app` and started by its own launcher |
| `deb` | installed with `apt-get`, which also installs the system libraries the package declares |
| `rpm` | installed with `dnf`, `yum` or `zypper`, whichever the base image has, or else with `rpm` |

An installed `deb` or `rpm` is started through `/app/launcher`, a link to the launcher the package installed.
The labels are written as before. The `/app/extensions/` folders have no counterpart here, because jpackage
fixes the application and its runtime when it links them.

The type is built for the image whether or not `jpackage` lists it, and staged under `stage/packages/` only
when it does. A type both name is built once:

| `packaging.properties` | Staged under `stage/packages/` | In the image |
| --- | --- | --- |
| `docker.jpackage=app-image` | nothing | an application image |
| `jpackage=deb` and `docker.jpackage=app-image` | the `deb` | an application image |
| `jpackage=app-image,deb` and `docker.jpackage=deb` | both | the staged `deb` |

<div class="warning">
  jpackage builds packages for the platform it runs on, so an image of a jpackage package needs a build on
  Linux. On macOS or Windows the build stops and names <code>-Djenesis.project.docker=true</code>, which
  runs the build in a Linux container instead.
</div>

<div class="note">
  The build never invokes a container tool - it writes files - so producing the context needs no Docker
  installation at all. Nothing in the generated file is Docker-specific: <code>podman build</code> and
  <code>buildah bud</code> consume the same folder.
</div>

{% demos 9, 10 %}

## A faster start with an ahead-of-time cache

A JVM spends its first moments loading and linking classes. It can record that work in a training run and start
from the recording afterwards, as an ahead-of-time (AOT) cache. The build trains one for a modular application
where an `aot.properties` sits in the configuration folder:

```properties
# build.jenesis/aot.properties
arguments=Ada
```

The file has the build link a runtime image, even without `jlink=true`, and run the module's main class once
on that image's own `bin/java`. The run gets the words of `arguments`, the options of
`process-java.properties` and an empty working directory. A run that ends with an exit code other than 0 fails
the build.

| Key in `aot.properties` | Meaning |
| --- | --- |
| `arguments=<words>` | the arguments of the training run, separated by whitespace; may be empty |
| `main=<class>` | a main class of the module to run in place of its `@jenesis.main` |
| `timeout=<duration>` | an ISO-8601 duration such as `PT30S`, after which a run that has not returned is ended and its cache kept |
| `code=true` | keeps the code a JVM of JDK 28 or later compiles in the cache; see below |

An application image uses the cache without further configuration. `jpackage` places it in the image as
`lib/app/<module>.aot` on Linux, and the launcher is handed `-XX:AOTCache`, the options of the training run and
`-Xlog:aot=off`. A JVM that refuses the cache then starts without it and prints nothing.

With `jlink=true`, the staged runtime image carries the cache as `lib/<module>.aot`. That image has no launcher
to hold an option, so you name the cache yourself:

```bash
R=target/stage/runtime/output/module-sources
$R/bin/java -XX:AOTCache=$R/lib/demo.modular.executable.aot \
    -m demo.modular.executable/sample.Sample Ada
```

### Training an application that keeps running

The recording ends when the main method returns, so the main class of a command-line tool trains itself. For
an application that needs exercising first, write a main class that starts it, sends it typical work and
returns, and name it as `main=`.

A server never returns. `timeout=` gives it a time to start and work in: when the time is up, the build ends
the recording, stops the process and keeps the cache. A run that returns before its timeout is still judged
by its exit code.

### What a cache is tied to

- **One runtime image.** A cache serves only the JVM that recorded it. A `bundle.zip`, a launcher jar and a
  container image that starts the jars on its base image's JVM therefore carry none. A container build context that holds
  the application image, with `docker.jpackage`, holds its cache with it.
- **The module options of the training run.** An `--add-opens`, `--add-modules` or `--enable-native-access`
  that the launch adds makes the JVM refuse the cache. Put such an option in `process-java.properties`, which
  the training run and the launcher share.
- **Named modules, one layer.** An application launched from the class path is refused, since the runtime
  image holds named modules alone, and so is one that declares further module layers.

### Compiled code and the processor

From JDK 28, a JVM can also compile the methods the training run used most and keep that code in the cache, so
the application starts and warms up faster. That code is compiled for the processor of the machine that ran
the build. A machine whose processor lacks one of its features starts without the code, and one whose
processor has more features is held to those of the build machine and leaves the others unused.

An application image usually runs on machines other than the build machine, so the build keeps the code out
of the cache by default. The training run switches off the compiled code, stubs and adapters that the JVM
would store, and the cache keeps the loaded classes and the profiles of the run, which serve any processor
of the same architecture.

An application that runs on machines like the one that built it can keep the code:

```properties
# build.jenesis/aot.properties
arguments=Ada
code=true
```

`code=true` needs a runtime image of JDK 28 or later. An earlier JVM keeps no compiled code in a cache, so
the build fails rather than train a cache without it.

<div class="note">
  The ahead-of-time caches of the build itself, which <code>jenesis.make.mode=aot</code> trains for the engine
  and <code>jenesis.process.mode=aot</code> for the tools, keep their compiled code: each is trained and used on
  the machine that runs the build.
</div>

### Running under a Java agent

A `-javaagent` adds the module `java.instrument` to the JVM, which is a module option like the ones above: a
cache trained without it is refused once an agent is attached. An application meant to run under an agent,
such as a monitoring agent in production, therefore names the module in both places:

```java
module demo.application {
    requires java.instrument;
}
```

```properties
# build.jenesis/process-java.properties
--add-modules=java.instrument
```

The `requires` puts the module into the runtime image, and the option reaches the training run and the
launcher alike. The application image then uses its cache whether an agent is attached or not.

<div class="note">
  The JVM loads the classes of a cache before an agent starts. An agent that only transforms a class as it
  loads never sees those classes; one that retransforms loaded classes, as the OpenTelemetry agent does, still
  applies its changes.
</div>

<div class="note">
  A cache is never the same bytes twice: two training runs on the same image differ, so this step does not
  reproduce.
</div>

`-Djenesis.package.aot=false` links and packages without the training run.

{% demos 10 %}

## A single executable jar

`launcher=true` produces a **single executable jar** you run with `java -jar app.jar`, without flattening
dependencies into a fat jar. The build shades the published Jenesis Launcher into the jar as its `Main-Class`
and explodes each dependency into its own `jars/<jar>/` subfolder, with a descriptor,
`META-INF/jenesis/application.properties`, naming which of them each path holds. The application sees those
paths and nothing else of the jar, so an `application.properties` of its own is the one it finds. At run time the launcher rebuilds the module graph from those subfolders in
process, so `module-info`s and `META-INF/services` never collide.

Unlike jpackage and bundle, this carries no JVM and no `jlink` runtime. It is a plain jar that runs on any
JDK 25 or newer, and unlike a bundle it needs no launch script. The shaded launcher is
[pinned](/tool/pinning/) like any other dependency, in its own `launcher` group, so the exact bytes are
verified and the build stays reproducible. Like every archive the build writes, the jar records one date on
every entry, the one `jenesis.archive.timestamp` names where it is set.

The jar stays in the build tree rather than being staged, so `export` and `release` leave it out. Every jar it
stores keeps its directory entries, so a scan of a package on the class path finds
them as it would in the original jar. The `--add-reads`, `--add-exports`, `--add-opens` and
`--enable-native-access` lines of `process-java.properties` travel with it, and the launcher applies them as it
builds the module graph. Any other JVM option does not, because `java -jar` reads none from the jar it runs:
the build names each one it leaves out, and an application that needs one passes it to `java -jar` or ships as
a bundle.

<div class="tip">
  The launcher jar has its own section - see
  <a href="/launcher/">Jenesis Launcher</a> for how it reconstructs the module layer, the jar layout, and
  troubleshooting.
</div>

{% demos 9, 10 %}

## A modular jar on the class path

A modular jar declares its services in `module-info.java`. The module path reads them from there, but a
`ServiceLoader` on the class path finds a provider only through a `META-INF/services/<service>` file. To have
one jar serve both, place an empty `classpath.properties` in a configuration folder:

```text
build.jenesis/
`-- classpath.properties
```

For each `provides <service> with <providers>` clause in a module's compiled `module-info`, the jar then gets a
`META-INF/services/<service>` file that names the providers, one per line. A module without a `module-info` is a
class-path jar already and gets nothing.

Two other differences are handled as well:

- A module that grants native access to itself with `@jenesis.native` also gets
  `Enable-Native-Access: ALL-UNNAMED` in its manifest, which `java -jar` reads where the module path reads
  `--enable-native-access`. A manifest that already sets the attribute keeps its value.
- The main class needs nothing: `@jenesis.main` puts it into the manifest and into `module-info` alike.

A module that ships its own `META-INF/services/<service>` for a service it also `provides` fails the build,
because the build writes that file itself.

`-Djenesis.classpath.generate=false` switches the step off, in a profile if need be, without deleting the file.

{% demos 27 %}

## Native images

`native=true` compiles the application ahead of time into a **single standalone native executable** with
GraalVM `native-image`: a binary that starts in milliseconds and carries no Java runtime, because the runtime
it needs is linked into the binary itself. The `stage` target collects it under `stage/native`, and you run it
directly, with no `java` in the command:

```bash
target/stage/native/output/demo.graal.image Ada
```

Native compilation needs GraalVM. The tool is located through `GRAALVM_HOME`, then the running JDK's own
`bin/`, then `PATH`, so either run the build on a GraalVM JDK or point `GRAALVM_HOME` at one:

```bash
GRAALVM_HOME=~/.sdkman/candidates/java/25.0.3-graal java build/jenesis/Make.java stage
```

### Reachability metadata, captured from tests

`native-image`'s closed-world analysis cannot see reflection, JNI, resources, or proxies, so it needs
**reachability metadata** for anything dynamic. Jenesis captures that automatically: drop a `graal.properties`
marker file in the configuration folder and its presence attaches GraalVM's tracing agent to the test run.
The agent records every dynamic access the tests trigger, and the native build picks it up directly. A
single build both captures the metadata and compiles the image, with no committed `META-INF/native-image/`
directory to maintain.

<div class="warning">
  The capture is only as complete as your tests. If a reflective path is never exercised, its metadata is
  never recorded and the binary fails at run time with <code>ClassNotFoundException</code>. You can still commit
  metadata by hand under <code>sources/META-INF/native-image/</code>, which <code>native-image</code> discovers
  inside every jar - the way to vet exactly what reflection is baked into a published artifact.
</div>

{% demos 58 %}

### native-image or jpackage?

Both turn a modular app into something a user runs without a JDK, but they differ in kind. **jpackage** ships
your bytecode plus a trimmed JVM: normal startup, tens of megabytes, no extra tooling. **native-image**
compiles the program *and* its runtime into machine code: near-instant startup and a small binary, at the cost
of GraalVM, a slow compile, and complete reachability metadata. They are alternatives, not a progression.
Choose jpackage for a faithful bundle of the JVM you tested against, and native-image when startup and
footprint matter more.

## Licences in each form

A shipped program carries the code of its dependencies, and with it their licences and notices. How each form
passes them on follows from how it holds the jars:

| Form | Where the licences travel |
| --- | --- |
| Module jar | It holds your own code only. Its licence text is placed with `jenesis.project.resources` (see *[Supply-chain features](/tool/supply-chain/#the-licence-text-in-the-jar)*), and the embedded SBOM names the licence of every dependency. |
| Bundle | Every jar of the closure is stored intact under `jars/`, so each dependency's licence files travel inside its own jar. |
| Launcher jar | Each jar is unpacked under a prefix of its own, `jars/<jar>/`, and nothing is merged, so every jar keeps its files. The launcher's own `META-INF/LICENSE` and `META-INF/NOTICE` sit at the root beside its classes. |
| Container build context | The jars are copied intact into `jars/` beside the `Dockerfile`. |
| Class-path application image | The jars stay intact in the image's application folder (`lib/app/` on Linux), and the runtime jpackage links carries the JDK's own notices in its `legal/` folder. |
| Runtime image, modular application image | Linking takes the code out of the jars, so the notices are collected into the module's `.jmod` and laid into the runtime under `legal/<module>/`: the module's own at its root, and each runtime dependency's in a folder named after its jar. |
| Native image | The jars are compiled away, so the same notices go into a `licenses/` folder beside the binary, staged in `stage/native/output/`. The binary also contains the GraalVM that compiled it, so that GraalVM's licence and notice files join them in `licenses/graalvm-<version>/`. |

Linking always goes through the module's `.jmod`, so a runtime keeps the notices however it is configured:
without `jmod=true`, `jlink` and a modular `jpackage` build the `.jmod` for linking alone and do not stage it.
The runtime of the `java-modular-executable` demo, which redistributes `org.slf4j`, carries that library's
licence:

```
target/stage/runtime/output/module-sources/legal/demo.modular.executable/
`-- org.slf4j-2.0.16/LICENSE.txt
```

`jenesis.legal.notices` names the jar entries taken as notices, comma-separated. The default is
`META-INF/NOTICE,META-INF/LICENSE,META-INF/license/,META-INF/licenses/,LICENSE,about.html`. A name matches
regardless of case and also with an extension, so `META-INF/LICENSE.txt` counts, and an entry ending in `/`
takes the whole folder below it.

<div class="warning">
  A dependency whose jar carries no licence file cannot contribute one, and many jars carry none: such a jar
  adds nothing to <code>legal/</code>, so check its licence before shipping it.
</div>

{% demos 10, 22, 58 %}
