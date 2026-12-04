
## Profiling a test

The root `pom.xml` sets Surefire's `argLine` itself, so a `-DargLine` on the command line does not reach the test
JVM. `JDK_JAVA_OPTIONS` does, as it reaches every JVM the build starts: after `mkdir -p /tmp/recordings` (a JVM does
not start when the folder of its recording is missing),
`JDK_JAVA_OPTIONS='-XX:StartFlightRecording=filename=/tmp/recordings/%p.jfr,settings=default' mvn ...` records each
JVM with the flight recorder into a file named after its process ID, the test JVM's among them.
`jfr view hot-methods <file>` lists the methods the time went to, and
`jfr print --events jdk.ExecutionSample <file>` the stacks they were sampled in.
