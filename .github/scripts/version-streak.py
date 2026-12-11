import hashlib
import re
from pathlib import Path


def main():
    readme = Path("README.md")
    markdown = readme.read_text(encoding="utf-8")
    pattern = r'(?<=src="\./)profile/streak(?:-[0-9a-f]{16})?\.svg(?=" alt="GitHub contribution streak")'
    references = list(re.finditer(pattern, markdown))
    if len(references) != 1:
        raise ValueError("Expected one streak image reference in README.md")

    canonical = Path("profile/streak.svg")
    svg = canonical.read_text(encoding="utf-8").encode("utf-8")
    digest = hashlib.sha256(svg).hexdigest()[:16]
    versioned = canonical.with_name(f"streak-{digest}.svg")
    previous = Path(references[0][0])
    versioned.write_bytes(svg)
    if previous == versioned:
        return

    updated = re.sub(pattern, versioned.as_posix(), markdown)
    readme.write_text(updated, encoding="utf-8", newline="\n")
    if previous != canonical:
        previous.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
