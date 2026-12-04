"""Phase 9A CLI: catalog and manifest only. No downloads."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "offline_impl"))
sys.path.insert(0, "/root/offline_impl")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from catalog import EnrollmentRecord, SavedHtmlProvider, StaticEnrollmentCatalogProvider, build_catalog, build_manifest, write_json


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--html-dir", required=True)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()

    enrollments = StaticEnrollmentCatalogProvider((
        EnrollmentRecord(152, "HSC Academic Statistics Course", 152, "verified", "authenticated_card_mapping"),
        EnrollmentRecord(226, "HSTU + GST Crash Course 2.0", 536, "verified", "authenticated_card_mapping"),
        EnrollmentRecord(364, "HulkStrike Varsity A Unit Admission-25", 362, "verified", "authenticated_card_mapping"),
    ))
    catalog = build_catalog(enrollments, SavedHtmlProvider(Path(args.html_dir)))
    manifest = build_manifest(catalog)
    out = Path(args.out_dir)
    write_json(out / "course-catalog.json", catalog)
    write_json(out / "download-manifest.json", manifest)
    counts = {}
    for course in catalog["courses"]:
        for tutorial in course["tutorials"]:
            counts[tutorial["eligibility"]] = counts.get(tutorial["eligibility"], 0) + 1
    print(json.dumps({"courses": len(catalog["courses"]), "manifest_items": len(manifest), "eligibility_counts": counts}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
