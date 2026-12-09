import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).with_name("sync_cases.py")
SPEC = importlib.util.spec_from_file_location("sync_cases", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(MODULE)


SAMPLE = """# 测试用例

## 功能入口与触发器创建

### tc-p1:从Agent配置面板创建邮件触发器
##### pc:前置条件
###### 已登录平台，进入某任务流agent配置页面，具备编辑权限
##### 步骤1:点击左侧「Agent配置」面板 → 触发器区域 → + 按钮
###### 结果1:弹出触发事件选择列表
##### 步骤2:选择「邮件触发（IMAP）」
###### 结果2:进入邮件触发器配置页面
"""


class ParserTests(unittest.TestCase):
    def test_parse_and_map(self):
        case = MODULE.parse_markdown(SAMPLE)[0]
        self.assertEqual(case["title"], "从Agent配置面板创建邮件触发器")
        self.assertEqual(case["priority"], 2)
        self.assertEqual(len(case["steps"]), 2)
        payload = MODULE.build_payload(case, 11, 517503, 22650, "yao.xu", "yao.xu")
        self.assertEqual(payload["requirementIds"], [22650])
        self.assertIn("步骤2：选择", payload["testStep"])
        self.assertIn("结果1：弹出", payload["expectedResult"])
        self.assertNotIn("caseType", payload)

    def test_priority_enum_mapping(self):
        for source, expected in (("p0", 1), ("p1", 2), ("p2", 3), ("p3", 4)):
            case = MODULE.parse_markdown(SAMPLE.replace("tc-p1", f"tc-{source}"))[0]
            self.assertEqual(case["priority"], expected)

    def test_parse_level_four_case_heading(self):
        case = MODULE.parse_markdown(SAMPLE.replace("### tc-p1", "#### tc-p1"))[0]
        self.assertEqual(case["title"], "从Agent配置面板创建邮件触发器")

    def test_rejects_missing_result(self):
        bad = SAMPLE.replace("###### 结果2:进入邮件触发器配置页面", "")
        with self.assertRaises(MODULE.SyncError):
            MODULE.parse_markdown(bad)

    def test_recursive_directory(self):
        tree = {"name": "全部用例", "children": [{"name": "AI生成", "id": 9}]}
        self.assertEqual(MODULE.find_directories(tree, "AI生成")[0]["id"], 9)

    def test_current_directory_alias(self):
        tree = {"name": "全部用例", "children": [{"name": "AI生成用例", "id": 517505}]}
        found = [
            directory
            for name in MODULE.DIRECTORY_NAMES
            for directory in MODULE.find_directories(tree, name)
        ]
        self.assertEqual([directory["id"] for directory in found], [517505])

    def test_resolve_token_reads_legacy_dotenv_key_without_printing_value(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text("# 融智链token\n token = secret-value\n", encoding="utf-8")
            old_token = os.environ.pop("TEAMCYCLE_TOKEN", None)
            old_legacy = os.environ.pop("token", None)
            try:
                self.assertEqual(MODULE.resolve_token([env_file]), "secret-value")
            finally:
                if old_token is not None:
                    os.environ["TEAMCYCLE_TOKEN"] = old_token
                if old_legacy is not None:
                    os.environ["token"] = old_legacy


if __name__ == "__main__":
    unittest.main()
