#!/usr/bin/env python3
"""passed.py <arm> <log>: exits with 0 where the log of a judge shows that the nine hidden tests ran and passed."""
import re
import sys

arm, log = sys.argv[1], open(sys.argv[2], errors="replace").read()
log = re.sub(r"\x1b\[[0-9;]*m", "", log)
if arm == "maven":
    ran = sum(int(count) for count in re.findall(
        r"Tests run: (\d+), Failures: 0, Errors: 0, Skipped: 0.* in kestrel\.\w+\.test\.(?:AdjacentInsertTest|OccupancyOrderTest)", log))
elif arm == "jenesis":
    ran = sum(int(found) for found, passed in re.findall(r"(\d+) tests found, (\d+) successful, 0 failed", log) if found == passed)
else:
    ran = sum(int(count) for count in re.findall(r"test result: ok\. (\d+) passed; 0 failed", log))
sys.exit(0 if ran == 9 else 1)
