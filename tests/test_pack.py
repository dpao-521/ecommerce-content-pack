import copy
import re
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ecommerce-content-pack" / "scripts"))

from pack import generate_pack, read_json, validate_pack, write_pack


class PackTests(unittest.TestCase):
    def setUp(self):
        self.fixture = ROOT / "examples" / "coffee-pack.json"
        self.pack = read_json(self.fixture)

    def test_render_keeps_schedule_and_copy_in_sync(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "pack"
            write_pack(self.pack, output)
            cover = (output / "00-交付说明.md").read_text(encoding="utf-8")
            links = re.findall(r"\[成稿\]\(([^#]+)#(item-\d+)\)", cover)
            self.assertEqual(links, [("02-第2周.md", "item-01"), ("04-第4周.md", "item-02")])
            for filename, anchor in links:
                headings = (output / filename).read_text(encoding="utf-8").splitlines()
                self.assertIn(f"## {anchor}", headings)
            self.assertTrue((output / "90-辅助素材.md").is_file())
            self.assertEqual(read_json(output / "素材包.json"), self.pack)

    def test_validation_rejects_corrupt_schedule(self):
        cases = [
            ("id", "item-01", "重复"),
            ("date", "2027-02-01", "超出"),
            ("date", "2027-01-32", "有效"),
            ("platform", "未知平台", "entries.1.platform"),
            ("status", "已发布", "entries.1.status"),
            ("body", "\n", "须填写"),
        ]
        for field, value, message in cases:
            with self.subTest(field=field, value=value):
                draft = copy.deepcopy(self.pack)
                draft["entries"][1][field] = value
                with self.assertRaisesRegex(ValueError, message):
                    validate_pack(draft)

    def test_preserves_existing_delivery(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            sentinel = output / "00-交付说明.md"
            sentinel.write_text("已有文件", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                write_pack(self.pack, output)
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "已有文件")

    def test_generate_passes_schema_and_reads_codex_result(self):
        def fake_codex(command, *, input, cwd, **kwargs):
            schema = Path(command[command.index("--output-schema") + 1])
            result = Path(command[command.index("--output-last-message") + 1])
            self.assertEqual(read_json(schema)["type"], "object")
            self.assertIn('web_search="disabled"', command)
            self.assertIn("read-only", command)
            self.assertIn("谷雨咖啡", input)
            self.assertEqual(result.parent, Path(cwd))
            result.write_bytes(self.fixture.read_bytes())

        with patch("pack.shutil.which", return_value="codex"), patch("pack.subprocess.run", side_effect=fake_codex):
            result = generate_pack(ROOT / "examples" / "coffee-brief.md", "2027-01", search=False)
        self.assertEqual(result, self.pack)


if __name__ == "__main__":
    unittest.main()
