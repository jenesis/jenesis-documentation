
## Profiling a test

Surefire hands `-DargLine=...` to the JVM that runs the tests, so
`-DargLine=-XX:StartFlightRecording=filename=tests.jfr,settings=default` records that JVM with the flight recorder into
`tests.jfr` in the module's folder. `jfr view hot-methods <file>` lists the methods the time went to, and
`jfr print --events jdk.ExecutionSample <file>` the stacks they were sampled in.
