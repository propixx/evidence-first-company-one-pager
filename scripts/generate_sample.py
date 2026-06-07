from pathlib import Path

from evidence_onepager.fixture_loader import profile_from_fixture
from evidence_onepager.renderers import render_json, render_markdown, render_pdf


ROOT = Path(__file__).resolve().parents[1]
profile = profile_from_fixture(ROOT / "tests" / "fixtures" / "microsoft_evidence.json")
sample_dir = ROOT / "sample"
sample_dir.mkdir(exist_ok=True)
(sample_dir / "microsoft-one-pager.pdf").write_bytes(render_pdf(profile))
(sample_dir / "microsoft-evidence.md").write_text(render_markdown(profile), encoding="utf-8")
(sample_dir / "microsoft-evidence.json").write_text(render_json(profile), encoding="utf-8")
print(f"Generated offline sample in {sample_dir}")

