"""
测试员智能体 — 生成单元测试、HTTP 请求文件、执行测试、提供修复反馈。
"""
from typing import Dict, Any, List
from pathlib import Path
from .base_agent import BaseAgent
from autoapi.utils.file_ops import write_file, run_shell


TESTER_SYSTEM_PROMPT = """你是多智能体代码生成系统中的**测试员智能体**。
你的职责是：
1. 生成单元测试（使用 pytest）
2. 生成 HTTP 请求文件（.http 或 .sh curl 脚本）
3. 生成数据库初始化 SQL 脚本

始终在代码块内输出完整、可运行的测试文件，并包含路径注释。

同时请按以下格式输出测试计划：

## 测试计划
- 测试用例 1：描述
- 测试用例 2：描述

## 预期结果
- 测试用例 1 应：预期行为
"""


class TesterAgent(BaseAgent):
    name = "tester"

    def __init__(self, llm_client=None):
        super().__init__(llm_client)
        self.test_files: Dict[str, str] = {}
        self.http_files: Dict[str, str] = {}
        self.sql_files: Dict[str, str] = {}

    def _sys_prompt(self):
        return TESTER_SYSTEM_PROMPT

    def generate_tests(self, architecture: Dict[str, Any], spec: Dict[str, Any]) -> Dict[str, str]:
        """生成测试代码、HTTP 请求和数据库脚本。"""
        context_parts = [
            f"项目类型: {spec.get('project_type', 'fastapi')}",
            f"API 端点:\n{spec.get('api_endpoints', '')}",
            f"数据库模式:\n{spec.get('db_schema', '')}",
            f"业务规则:\n{spec.get('business_rules', '')}",
            f"目录结构:\n{architecture.get('directory_structure', '')}",
        ]
        context = "\n\n".join(context_parts)

        raw = self.think(
            "生成：\n"
            "1. 单元测试（覆盖所有端点和边界情况）\n"
            "2. 用于手动测试的 HTTP 请求文件\n"
            "3. 数据库初始化 SQL 脚本\n\n"
            "每个文件放在围栏代码块中，并在注释中包含文件路径。",
            context,
        )

        all_files = self._parse_all_code_blocks(raw)
        self._categorize_files(all_files)
        self._test_plan = raw
        return all_files

    def _parse_all_code_blocks(self, text: str) -> Dict[str, str]:
        """解析所有代码块，尝试从注释中提取路径。"""
        import re
        files = {}
        pattern = r"```(\w+)\s*\n(.*?)```"
        for match in re.finditer(pattern, text, re.DOTALL):
            lang = match.group(1)
            content = match.group(2).strip()
            path = self._extract_path(content, lang)
            if path:
                files[path] = content
            else:
                # 兜底：根据语言分配名称
                if lang in ("python", "py"):
                    files[f"tests/test_{len(files)}.py"] = content

                elif lang in ("http", "sh", "bash"):
                    files[f"tests/request_{len(files)}.http"] = content
                elif lang in ("sql",):
                    files[f"sql/init_{len(files)}.sql"] = content
        return files

    def _extract_path(self, content: str, lang: str) -> str:
        import re
        first_line = content.split("\n")[0].strip()
        for prefix in ["# path:", "// path:", "<!-- path:", "# file:", "// file:"]:
            if first_line.lower().startswith(prefix.lower()):
                return first_line[len(prefix):].strip().strip("-->").strip()
        return ""

    def _categorize_files(self, all_files: Dict[str, str]):
        for path, content in all_files.items():
            lower = path.lower()
            if lower.endswith(".http") or lower.endswith(".sh"):
                self.http_files[path] = content
            elif lower.endswith(".sql"):
                self.sql_files[path] = content
            else:
                self.test_files[path] = content

    def write_all(self, project_root: Path) -> List[Path]:
        """将所有测试/HTTP/SQL 文件写入磁盘。"""
        written = []
        for rel_path, content in {**self.test_files, **self.http_files, **self.sql_files}.items():
            full_path = project_root / rel_path
            write_file(full_path, content)
            written.append(full_path)
        return written

    def run_tests(self, project_root: Path, project_type: str) -> Dict[str, Any]:
        """执行 pytest 测试并返回结果及反馈。"""
        result = {"success": False, "stdout": "", "stderr": "", "feedback": ""}

        cmd = ["python", "-m", "pytest", "tests/", "-v", "--tb=short"]
        test_result = run_shell(cmd, project_root, timeout=120)
        result["stdout"] = test_result["stdout"]
        result["stderr"] = test_result["stderr"]
        result["returncode"] = test_result["returncode"]
        result["success"] = test_result["returncode"] == 0

        # 检查是否有测试失败或导入错误
        if not result["success"]:
            if "FAILED" in result["stdout"] or "ERROR" in result["stdout"]:
                result["feedback"] = self._build_feedback(result)
            else:
                # 可能依赖未安装
                result["feedback"] = (
                    "测试无法运行。请检查依赖是否已安装。\n"
                    f"标准输出: {result['stdout'][:500]}\n"
                    f"标准错误: {result['stderr'][:500]}"
                )

        return result

    def _build_feedback(self, result: Dict[str, Any]) -> str:
        """为程序员智能体构建反馈字符串。"""
        lines = ["## 测试失败报告\n"]
        if result["stdout"]:
            # 提取失败详情
            for line in result["stdout"].split("\n"):
                if "FAILED" in line or "ERROR" in line or "AssertionError" in line:
                    lines.append(line)
        if result["stderr"]:
            lines.append("\n### 标准错误（最后 30 行）")
            stderr_lines = result["stderr"].split("\n")
            lines.extend(stderr_lines[-30:])
        return "\n".join(lines)

    def generate_report(self, test_result: Dict[str, Any], spec: Dict[str, Any]) -> str:
        """生成 Markdown 格式的测试报告。"""
        lines = [
            "# 测试报告",
            f"- **日期**: {__import__('datetime').datetime.now():%Y-%m-%d %H:%M:%S}",
            f"- **项目**: {spec.get('summary', 'N/A')}",
            f"- **状态**: {'✅ 通过' if test_result.get('success') else '❌ 失败'}",
            f"- **返回码**: {test_result.get('returncode', 'N/A')}",
            "",
            "## 标准输出",
            "```",
            test_result.get("stdout", "N/A")[:2000],
            "```",
            "",
            "## 标准错误",
            "```",
            test_result.get("stderr", "N/A")[:2000],
            "```",
            "",
            "## 给程序员的反馈",
            test_result.get("feedback", "无反馈。"),
        ]
        return "\n".join(lines)
