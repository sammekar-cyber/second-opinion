"""Write the invented demo world used by the hosted page: python scripts/build_demo.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from recruit import demo  # noqa: E402

(ROOT / "docs" / "demo.json").write_text(json.dumps(demo.load(), separators=(",", ":")), encoding="utf-8")
