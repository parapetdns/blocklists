import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build  # noqa: E402

OLD = "2000-01-01T00:00:00Z"


class WriteCatalogTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.catalog = Path(tmp.name) / "catalog"
        self.dist = Path(tmp.name) / "dist"
        self.catalog.mkdir()
        self.dist.mkdir()
        for i in ("a", "b", "parapet-recommended"):
            d = {"id": i, "source": {"url": f"https://{i}.invalid/"}}
            (self.catalog / f"{i}.json").write_text(json.dumps(d))

    def previous(self, **extra):
        lists = [{"id": i, "entries": 1, "updatedOn": OLD, **extra} for i in ("a", "b", "parapet-recommended")]
        (self.dist / "catalog.json").write_text(json.dumps({"lists": lists}))

    def run_build(self, a="a.example.com", changed=False):
        """Run write_catalog(); `a` is the body of list a's source, or an error to raise."""

        def fetch(url):
            if url != "https://a.invalid/":
                return "b.example.com\n"
            if isinstance(a, Exception):
                raise a
            return a

        with mock.patch.multiple(build, CATALOG=self.catalog, DIST=self.dist, fetch=fetch):
            with contextlib.redirect_stderr(io.StringIO()):
                build.write_catalog(1, changed)
        lists = json.loads((self.dist / "catalog.json").read_text())["lists"]
        return {l["id"]: l for l in lists}

    def test_success_sets_checked_on_and_keeps_updated_on(self):
        self.previous(checkedOn=OLD)
        out = self.run_build()
        for l in out.values():
            self.assertRegex(l["checkedOn"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
            self.assertNotEqual(l["checkedOn"], OLD)
            self.assertEqual(l["updatedOn"], OLD)

    def test_changed_recommended_gets_new_updated_on(self):
        self.previous(checkedOn=OLD)
        rec = self.run_build(changed=True)["parapet-recommended"]
        self.assertEqual(rec["updatedOn"], rec["checkedOn"])

    def test_failed_download_keeps_previous_values(self):
        self.previous(checkedOn=OLD)
        out = self.run_build(a=OSError("down"))
        self.assertEqual((out["a"]["entries"], out["a"]["updatedOn"], out["a"]["checkedOn"]), (1, OLD, OLD))
        self.assertNotEqual(out["b"]["checkedOn"], OLD)
        self.assertNotEqual(out["parapet-recommended"]["checkedOn"], OLD)

    def test_no_usable_names_keeps_checked_on(self):
        self.previous(checkedOn=OLD)
        a = self.run_build(a="# nothing here\n")["a"]
        self.assertEqual((a["entries"], a["checkedOn"]), (0, OLD))
        self.assertNotEqual(a["updatedOn"], OLD)

    def test_no_previous_checked_on_omits_field(self):
        for body in (OSError("down"), ""):
            with self.subTest(body=body):
                self.previous()
                self.assertNotIn("checkedOn", self.run_build(a=body)["a"])

    def test_first_build_with_failed_download_omits_field(self):
        self.assertNotIn("checkedOn", self.run_build(a=OSError("down"))["a"])


if __name__ == "__main__":
    unittest.main()
