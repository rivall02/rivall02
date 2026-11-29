import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree


def main():
    owner = os.environ["REPO_OWNER"]
    run_version = f"{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"
    stats_options = {"username": owner, "theme": "tokyonight", "hide_border": "true"}
    cards = {
        "stats": (
            "https://github-readme-stats.vercel.app/api",
            {**stats_options, "show_icons": "true"},
            "total stars earned",
        ),
        "languages": (
            "https://github-readme-stats.vercel.app/api/top-langs/",
            {**stats_options, "layout": "compact"},
            "most used languages",
        ),
        "streak": (
            "https://streak-stats.demolab.com/",
            {"user": owner, "theme": "tokyonight", "hide_border": "true"},
            "current streak",
        ),
        "trophies": (
            "https://github-trophies.devomb.com/",
            {"username": owner, "theme": "onedark", "no-frame": "true", "row": 1, "column": 7},
            "commits",
        ),
        "activity": (
            "https://github-readme-activity-graph.ashutosh-dwivedi0710.workers.dev/graph",
            {"username": owner, "theme": "tokyo-night", "hide_border": "true"},
            "contribution graph",
        ),
        "followers": (
            f"https://img.shields.io/github/followers/{owner}",
            {"label": "Followers", "style": "social"},
            "followers",
        ),
    }
    output_dir = Path("profile")
    output_dir.mkdir(exist_ok=True)
    failed = False
    for name, (endpoint, options, expected_text) in cards.items():
        url = f"{endpoint}?{urlencode({**options, 'v': run_version})}"
        try:
            request = Request(url, headers={"User-Agent": "GitHub-Profile-Cards"})
            with urlopen(request, timeout=20) as response:
                svg = response.read().decode("utf-8")
            root = ElementTree.fromstring(svg)
            text = " ".join(root.itertext()).casefold()
            if root.tag != "{http://www.w3.org/2000/svg}svg" or expected_text not in text:
                raise ValueError("response did not contain the expected SVG card")
            if name == "followers" and not any(part.strip().isdigit() for part in root.itertext()):
                raise ValueError("followers badge did not contain a count")
        except (OSError, ValueError, ElementTree.ParseError) as error:
            failed = True
            print(f"Could not refresh {name}: {error}. Keeping the previous SVG.", flush=True)
            continue

        normalized = "\n".join(line.rstrip() for line in svg.splitlines()).rstrip() + "\n"
        (output_dir / f"{name}.svg").write_text(normalized, encoding="utf-8", newline="\n")
        print(f"Validated {name}.svg", flush=True)

    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
