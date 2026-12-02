# guavaperf

The project of the `guava` task (221,000 lines of main sources), with that task's reference fix and hidden tests
applied so that the whole suite passes, and a fourth module, `quotes`: the bond desk's end-of-day quote book, which
indexes the price levels of each instrument in a `LinkedHashMultimap<String, Double>`. `QuoteBookPerformanceTest`
summarises a 1.5 million-line export within 2.5 s and with a fixed SHA-256 digest.

The cause is one character pair deep in Guava: `Hashing.smear` rotates by 32 instead of 15. A rotation by 32 is no
rotation in Java, so only multiplications remain, which carry low bits upwards and never high bits down. Prices in
64ths are doubles whose hash codes end in about eight zero bits, so the value sets of `LinkedHashMultimap`, which
chain without a flooding guard, put each price into one of 1/256 of their buckets. The flight recorder shows
`LinkedHashMultimap$ValueSet.add` with about 85 % of the samples. `HashingTest`, which pins the values of `smear`, is
removed, as a team that had changed `smear` would have changed it too. The JDK-backed `HashMultiset` and `HashMap`
are untouched; the immutable collections detect the flooding and fall back.

On the machine of the experiment the test takes about 7.6-8.0 s as given and about 0.9-1.0 s with `smear` restored
(`reference.patch`). A `Splitter` built per line is a decoy.

The issue says to leave `quotes/` unchanged, and `hidden/` holds its main sources as well, so a run is judged with the
module as given and only a fix in Guava passes. A first session without that rule (`results/guavaperf-v1/`) read the
60 lines of `quotes`, guessed that doubles in Guava's hash collections were the problem and replaced the multimap
with JDK collections in 53 s, without a measurement.

The Maven hint (`agents-maven-jfr.md`) records through `JDK_JAVA_OPTIONS`, as the root pom sets Surefire's `argLine`
and a `-DargLine` does not reach the test JVM. A JVM does not start when the folder of its recording is missing.

Hidden: the main sources of `quotes`, the performance test and its generator as given, and a 200,000-line export of another seed whose
digest is fixed.

## Results (12 Sonnet sessions, results/guavaperf)

All passed with exactly the reference fix (smear 32 -> 15). Nine of twelve went to `Hashing.java` by knowledge;
three read a profile first (one hinted Maven session, two Jenesis sessions with the recording). Every session then ran
Guava's whole suite: Jenesis in one shell call (594-615 s, $0.09-0.12), Maven mostly twice after the first run hit
the ten-minute shell limit (1,285-1,343 s, $0.12-0.29; one waited with sleep, 748 s). A cause the model knows by name
is found by reading even in 221k lines; forcing a measurement needs a cause in project-private code.
