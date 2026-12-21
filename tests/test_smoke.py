import tempfile
import unittest
from pathlib import Path

import app as tracker_app
from quick_import import parse_paper_entries, parse_quick_note


class TrackerSmokeTest(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        tracker_app.DATABASE = Path(temp_dir.name) / "test.db"
        tracker_app.app.config["TESTING"] = True
        tracker_app.init_db()
        self.client = tracker_app.app.test_client()

    def test_dashboard_and_search(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        response = self.client.get("/search?q=Boids")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Boids", response.get_data(as_text=True))
        detail = self.client.get("/experiments/3")
        self.assertEqual(detail.status_code, 200)
        self.assertIn("doi.org/10.1145/37401.37406", detail.get_data(as_text=True))

    def test_public_demo_is_read_only(self):
        tracker_app.PUBLIC_DEMO = True
        self.addCleanup(setattr, tracker_app, "PUBLIC_DEMO", False)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/search?q=Boids").status_code, 200)
        self.assertEqual(self.client.get("/experiments/1").status_code, 200)
        self.assertEqual(self.client.get("/experiments/new").status_code, 403)
        self.assertEqual(self.client.get("/experiments/quick-add").status_code, 403)
        self.assertEqual(
            self.client.post(
                "/experiments/1/edit",
                data={"name": "blocked"},
            ).status_code,
            403,
        )

    def test_quick_import_with_links(self):
        raw_note = """# 文献检索实验
方向：科研工具
想验证的问题：能否一键打开关联论文？
结果证据：导入两篇论文并生成可点击链接。
喜欢的部分：证据可以直接追溯。
怀疑与不足：样本量仍小。
生产力与现实价值：可以节省查找时间。
参考文献：
Attention Is All You Need | arXiv:1706.03762
OpenAlex | https://openalex.org/
兴趣评分：8.2
投入时间：2.5
下一步：继续导入论文。"""
        parsed = parse_quick_note(raw_note)
        self.assertEqual(parsed["name"], "文献检索实验")
        self.assertEqual(parsed["interest"], 8.2)
        self.assertEqual(parsed["hours"], 2.5)
        entries = parse_paper_entries(parsed["reference_notes"])
        self.assertEqual(entries[0][1], "https://arxiv.org/abs/1706.03762")
        self.assertEqual(entries[1][1], "https://openalex.org/")

        response = self.client.post(
            "/experiments/quick-add",
            data={"raw_note": raw_note},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("文献检索实验", response.get_data(as_text=True))
        self.assertIn("arxiv.org/abs/1706.03762", response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
