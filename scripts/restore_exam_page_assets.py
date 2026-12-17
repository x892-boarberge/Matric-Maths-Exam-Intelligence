"""Rebuild canonical page PNGs from local official exam PDFs, without changing maps.

Usage: python scripts/restore_exam_page_assets.py --years 2024 2025
"""
import argparse
import re
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]


def restore_pages(root, years):
    root = Path(root)
    source = root / "data/raw/exams"
    target = root / "data/processed/diagrams/pages"
    papers = {}
    for path in sorted(source.glob("*_exam_maths.pdf")):
        match = re.fullmatch(r"(\d{4})_nov_p([12])_exam_maths", path.stem)
        if match and int(match[1]) in years:
            papers[(int(match[1]), int(match[2]))] = path
    missing = {(year, paper) for year in years for paper in (1, 2)} - papers.keys()
    if missing:
        raise FileNotFoundError(f"Missing official source PDFs: {sorted(missing)}")
    target.mkdir(parents=True, exist_ok=True)
    count = 0
    for (year, paper), path in sorted(papers.items()):
        with pymupdf.open(path) as doc:
            if not doc.is_pdf or not len(doc):
                raise ValueError(f"Invalid exam PDF: {path}")
            for index, page in enumerate(doc, 1):
                dest = target / f"{year}_P{paper}_p{index:02d}.png"
                pix = page.get_pixmap(dpi=120, alpha=False)
                temporary = dest.with_suffix(".tmp.png")
                pix.save(str(temporary))
                temporary.replace(dest)
                count += 1
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--years", nargs="+", type=int, default=[2024, 2025])
    args = parser.parse_args()
    print(f"Restored {restore_pages(ROOT, set(args.years))} canonical page images")
