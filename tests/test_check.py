"""Synthetic local tests; no repository checkout or external action execution."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check

def example_manifest() -> bytes:
    return json.dumps({
        "format":"ing/1", "project":"fixture",
        "requirements":[{"id":"r1","text":"Prepare a report."}],
        "sources":[],
        "tasks":[{"id":"task1","requirements":["r1"],"sources":[],
                  "depends_on":[],"artifact":"report.txt","checks":[{"kind":"nonempty"}]}]
    }).encode("utf-8")

class CheckTests(unittest.TestCase):
    def test_paths(self):
        self.assertEqual(check.safe_parts("My files/資料.ing", ".ing"), ["My files","資料.ing"])
        for name in ("", "../x.ing", "/x.ing", "./x.ing", "C:/x.ing", "folder\\x.ing",
                     "a//b.ing", "NUL.ing", "COM¹.ing", "x\nx.ing", "folder /x.ing",
                     "x.ing:stream", "document.txt", "//server/share/x.ing"):
            with self.subTest(name=name), self.assertRaises(check.CheckError):
                check.safe_parts(name, ".ing")

    def test_selected_only(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p=root / "My files"
            p.mkdir()
            chosen=p / "資料.ing"
            chosen.write_bytes(example_manifest())
            self.assertEqual(check.read_selected(root, "My files/資料.ing", ".ing", check.MAX_MANIFEST), example_manifest())
            with self.assertRaises(check.CheckError):
                check.read_selected(root, "My files/資料.ing", ".ing", 1)
            with self.assertRaises(check.CheckError):
                check.read_selected(root, "missing.ing", ".ing", check.MAX_MANIFEST)
            self.assertEqual(chosen.read_bytes(), example_manifest())

    @unittest.skipIf(os.name == "nt", "Windows symlink creation privileges vary; test Linux/macOS")
    def test_symlinks(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as other:
            root=Path(d)
            target=Path(other)
            (target/"x.ing").write_bytes(example_manifest())
            (root/"symlink.ing").symlink_to(target/"x.ing")
            (root/"symlink-dir").symlink_to(target, target_is_directory=True)
            for name in ("symlink.ing", "symlink-dir/x.ing"):
                with self.assertRaises(check.CheckError):
                    check.read_selected(root,name,".ing",check.MAX_MANIFEST)

    def test_clean_environment_does_not_propagate_inputs_tokens_or_pip_index(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{
            "GITHUB_TOKEN":"fake-token", "ING_SELECTED_MANIFEST":"secret", "PIP_INDEX_URL":"https://example.invalid/",
            "PYTHONPATH":"/example"}, clear=False):
            env=check.clean_env(Path(d))
            for x in ("GITHUB_TOKEN","ING_SELECTED_MANIFEST","PIP_INDEX_URL","PYTHONPATH"):
                self.assertNotIn(x,env)
            self.assertEqual(env["PIP_CONFIG_FILE"],os.devnull)

    def test_real_pinned_wheel_and_docs(self):
        with tempfile.TemporaryDirectory(prefix="ing-market-test-") as d:
            root=Path(d)
            stage=root/"stage"
            stage.mkdir()
            python=check.install_engine(stage)
            manifest=example_manifest()
            sample=root/"sample"
            sample.mkdir()
            (sample/"fixture.ing").write_bytes(manifest)
            (sample/"report.txt").write_text("synthetic report", encoding="utf-8")
            baseline=check.run_quiet([str(python),"-I","-m","ing.cli","snapshot",str(sample/"fixture.ing"),
                                      "--root",str(sample)], stage,60)
            self.assertEqual(baseline.returncode,0)
            h1=hashlib.sha256((sample/"fixture.ing").read_bytes()).hexdigest()
            h2=hashlib.sha256((sample/"report.txt").read_bytes()).hexdigest()
            check.validate_documents(python,stage,manifest,None)
            check.validate_documents(python,stage,manifest,baseline.stdout)
            with self.assertRaises(check.CheckError):
                check.validate_documents(python,stage,b'{"wrong":true}',None)
            with self.assertRaises(check.CheckError):
                check.validate_documents(python,stage,manifest,b'{"wrong":true}')
            self.assertEqual(hashlib.sha256((sample/"fixture.ing").read_bytes()).hexdigest(),h1)
            self.assertEqual(hashlib.sha256((sample/"report.txt").read_bytes()).hexdigest(),h2)
            # Test complete action entrypoint (reuse exact installed isolated venv for unit smoke).
            output=root/"output"
            (sample/"evidence.json").write_bytes(baseline.stdout)
            with patch.dict(os.environ,{"GITHUB_WORKSPACE":str(sample),"RUNNER_TEMP":str(root),
                     "GITHUB_OUTPUT":str(output),"ING_SELECTED_MANIFEST":"fixture.ing",
                     "ING_SELECTED_SNAPSHOT":"evidence.json"}), patch.object(check,"install_engine",return_value=python):
                self.assertEqual(check.main(),0)
                self.assertEqual(output.read_text(), "manifest-status=valid\nsnapshot-status=checksum-and-structure-valid\n")
                self.assertEqual(sorted(p.name for p in sample.iterdir()),["evidence.json","fixture.ing","report.txt"])

if __name__ == "__main__":
    unittest.main()
