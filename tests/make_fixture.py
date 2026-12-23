"""Create only synthetic, disposable files for the hosted qualification workflow."""
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check
from test_check import example_manifest

root=Path.cwd()/".qualification-fixtures"
root.mkdir()
(root/"fixture.ing").write_bytes(example_manifest())
(root/"report.txt").write_text("synthetic report",encoding="utf-8")
(root/"invalid.ing").write_text('{"wrong":true}',encoding="utf-8")
with tempfile.TemporaryDirectory(prefix="ing-fixture-") as d:
    stage=Path(d)
    python=check.install_engine(stage)
    result=check.run_quiet([str(python),"-I","-m","ing.cli","snapshot",str(root/"fixture.ing"),
                            "--root",str(root)],stage,60)
    if result.returncode:
        raise RuntimeError("Synthetic snapshot creation failed")
    (root/"baseline.json").write_bytes(result.stdout)
