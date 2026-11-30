"""Compare real clean-baseline and post-fix JUnit outcomes, without exclusions."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "evidence/followup"


def read(path):
    suites = ET.parse(path).getroot()
    cases = suites.findall(".//testcase")
    failures = {}
    for case in cases:
        failure = case.find("failure")
        error = case.find("error")
        if failure is not None or error is not None:
            node = failure if failure is not None else error
            failures[f"{case.attrib['classname']}::{case.attrib['name']}"] = node.attrib.get("message", "")
    return {"total": len(cases), "passed": sum(case.find("failure") is None and case.find("error") is None
                and case.find("skipped") is None for case in cases), "skipped": sum(case.find("skipped") is not None
                for case in cases), "failures": failures}


before = read(OUT / "baseline_clean.xml")
after = read(OUT / "post_fix_full.xml")
result = {"baseline": before, "post_fix": after,
          "preexisting_failure_ids": sorted(set(before["failures"]) & set(after["failures"])),
          "new_failure_ids": sorted(set(after["failures"]) - set(before["failures"])),
          "resolved_failure_ids": sorted(set(before["failures"]) - set(after["failures"]))}
(OUT / "baseline_comparison.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps(result, indent=2))
