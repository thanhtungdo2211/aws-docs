"""Build personal study materials from the original v50 download."""
from pathlib import Path
import shutil
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"


def sections():
    rows = (ROOT / "sections.txt").read_text().splitlines()
    starts = [int(row.split()[0]) for row in rows] + [885]
    if starts[0] != 1 or sorted(set(starts)) != starts:
        raise ValueError("Invalid section boundaries")
    for number, row in enumerate(rows, 1):
        title, _, labs = row.split(" ", 1)[1].partition("|")
        slug = f"{number:02}-{title.lower().replace(' ', '-')}"
        yield slug, title, starts[number-1], starts[number]-1, labs.split()


def prepare():
    filename = "AWS Certified Solutions Architect Slides v50.pdf"
    original = SOURCE / filename
    if not original.exists():
        original = ROOT / filename
    with pymupdf.open(original) as doc:
        if len(doc) != 884 or "SAA-C03" not in doc[5].get_text():
            raise ValueError("Expected SAA-C03 slides v50")
        for slug, _, first, last, patterns in sections():
            folder = ROOT / "sections" / slug
            folder.mkdir(parents=True, exist_ok=True)
            pdf = folder / "slides.pdf"
            if not pdf.exists():
                with pymupdf.open() as part:
                    part.insert_pdf(doc, from_page=first-1, to_page=last-1)
                    # The original table of contents points into other sections.
                    if first == 1:
                        for i in (2, 3, 4):
                            for link in doc[i].get_links():
                                if link["kind"] != pymupdf.LINK_GOTO or link["page"] < last:
                                    continue
                                target = link["page"] + 1
                                name, _, start, _, _ = next(
                                    row for row in sections() if row[2] <= target <= row[3]
                                )
                                part[i].insert_link({
                                    "kind": pymupdf.LINK_GOTOR,
                                    "from": link["from"],
                                    "file": f"../{name}/slides.pdf",
                                    "page": target - start,
                                    "to": pymupdf.Point(0, 0),
                                })
                    temp = folder / "slides.tmp.pdf"
                    part.save(temp, garbage=3, deflate=True)
                    temp.replace(pdf)
            for pattern in patterns:
                matches = list(SOURCE.glob(pattern))
                if not matches:
                    raise FileNotFoundError(pattern)
                for item in matches:
                    files = item.rglob("*") if item.is_dir() else [item]
                    for file in files:
                        if file.name.endswith(":Zone.Identifier"):
                            continue
                        target = folder / "labs" / file.relative_to(SOURCE)
                        if file.is_file() and not target.exists():
                            target.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(file, target)


if __name__ == "__main__":
    prepare()
