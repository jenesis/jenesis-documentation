
## Profiling a test

This project records the JVM of every test run with the flight recorder, as `build.jenesis/jfr.properties` asks: after
a test run, a module's recording is `@RECORDING@`. `jfr view hot-methods <file>` lists the methods the time went to,
and `jfr print --events jdk.ExecutionSample <file>` the stacks they were sampled in.
