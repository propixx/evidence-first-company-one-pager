from __future__ import annotations

import argparse
import re
from pathlib import Path

from .pipeline import generate_company_profile
from .renderers import render_json, render_markdown, render_pdf


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a cited company one-pager.")
    parser.add_argument("company", help="Company name")
    parser.add_argument("--website", help="Optional official website URL")
    parser.add_argument("--output-dir", default="generated", help="Output directory")
    args = parser.parse_args()

    profile = generate_company_profile(args.company, args.website)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", profile.resolved_name.casefold()).strip("-")
    (output_dir / f"{slug}.json").write_text(render_json(profile), encoding="utf-8")
    (output_dir / f"{slug}.md").write_text(render_markdown(profile), encoding="utf-8")
    (output_dir / f"{slug}.pdf").write_bytes(render_pdf(profile))
    print(f"Generated PDF, Markdown, and JSON in {output_dir.resolve()}")


if __name__ == "__main__":
    main()

