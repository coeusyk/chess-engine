"""Failing test cases of the surefire reports: module, Class.method, kind, type, message."""
import glob
import xml.etree.ElementTree as ET

total = skipped = 0
for path in sorted(glob.glob("engine-*/target/surefire-reports/TEST-*.xml")):
    for case in ET.parse(path).getroot().iter("testcase"):
        total += 1
        skipped += case.find("skipped") is not None
        for kind in ("failure", "error", "flakyFailure", "flakyError"):
            for bad in case.findall(kind):
                text = " ".join((bad.get("message") or (bad.text or "")).split())
                print("\t".join(["FAIL", path.split("/")[0], case.get("classname").split(".")[-1] + "." + case.get("name"),
                                 kind, (bad.get("type") or "").split(".")[-1], text[:600]]))
print(f"TOTAL {total} skipped {skipped}")
