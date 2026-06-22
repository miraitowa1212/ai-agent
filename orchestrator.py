"""
编排器 — 协调多智能体工作流：
调度员 -> 架构师 -> 程序员 <-> 测试员（修复循环）-> 打包 -> 报告
"""
import sys
import shutil
from pathlib import Path
from datetime import datetime
from typing import Optional

from utils.config import (
    OUTPUT_DIR, MAX_CODER_RETRIES, MAX_TESTER_RETRIES,
    LLM_API_KEY,
)
from utils.llm import LLMClient
from utils.file_ops import scaffold_project, create_zip, save_test_report, write_file
from agents.dispatcher import DispatcherAgent
from agents.architect import ArchitectAgent
from agents.coder import CoderAgent
from agents.tester import TesterAgent


class PipelineState:
    """保存整个多智能体流水线过程中的状态。"""

    def __init__(self, user_request: str):
        self.user_request = user_request
        self.spec: dict = {}
        self.architecture: dict = {}
        self.generated_code: dict = {}
        self.test_results: dict = {}
        self.test_report: str = ""
        self.zip_path: Optional[Path] = None
        self.project_root: Optional[Path] = None
        self.fix_attempts: int = 0
        self.tester_attempts: int = 0
        self.success: bool = False


class Orchestrator:
    """编排多智能体流水线。"""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        llm = LLMClient(api_key=api_key, model=model)
        self.dispatcher = DispatcherAgent(llm)
        self.architect = ArchitectAgent(llm)
        self.coder = CoderAgent(llm)
        self.tester = TesterAgent(llm)
        self.state: Optional[PipelineState] = None

    def run(self, user_request: str) -> PipelineState:
        """执行完整的多数能体流水线。"""
        self.state = PipelineState(user_request)
        state = self.state

        print("=" * 60)
        print("[AutoAPI] 多智能体流水线启动")
        print("=" * 60)

        # 提前创建项目目录
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        proj_name = f"autoapi_project_{timestamp}"
        state.project_root = OUTPUT_DIR / proj_name
        state.project_root.mkdir(parents=True, exist_ok=True)
        print(f"\n[设置] 项目根目录: {state.project_root}")

        # 步骤 1: 调度员
        print("\n[1/5] [调度员] 正在分析需求...")
        state.spec = self.dispatcher.analyze(user_request)
        print(f"  => 项目类型: {state.spec.get('project_type', 'fastapi')}")
        summary_preview = state.spec.get('summary', 'N/A')[:80]
        print(f"  => 摘要: {summary_preview}")

        # 步骤 2: 架构师
        print("\n[2/5] [架构师] 正在设计项目结构...")
        state.architecture = self.architect.design(state.spec)
        files_to_gen = state.architecture.get("files_to_generate", {})
        print(f"  => 待生成文件数: {len(files_to_gen)}")

        # 步骤 3: 程序员（带修复循环）
        print("\n[3/5] [程序员] 正在生成代码...")
        state.generated_code = self.coder.generate(state.architecture, state.spec)
        written_files = self.coder.write_all(state.project_root)
        print(f"  => 已写入文件数: {len(written_files)}")

        # 步骤 4: 测试员（带修复循环）
        print("\n[4/5] [测试员] 正在生成并执行测试...")
        test_gen = self.tester.generate_tests(state.architecture, state.spec)
        test_written = self.tester.write_all(state.project_root)
        print(f"  => 测试文件写入数: {len(test_written)}")

        # 从架构数据中写入 SQL 等额外资源
        self._write_architecture_assets(state)

        # 修复循环: 程序员 <-> 测试员
        fix_loop_active = True
        while fix_loop_active and state.fix_attempts < MAX_CODER_RETRIES:
            state.fix_attempts += 1
            print(f"\n  [修复循环] 第 {state.fix_attempts}/{MAX_CODER_RETRIES} 次尝试...")

            state.test_results = self.tester.run_tests(
                state.project_root, state.spec.get("project_type", "fastapi")
            )
            tests_passed = state.test_results.get("success", False)
            print(f"  => 测试通过: {tests_passed}")

            if tests_passed:
                fix_loop_active = False
                state.success = True
                print("  => 全部测试通过！")
            else:
                feedback = state.test_results.get("feedback", "")
                if any(kw in feedback for kw in ["TIMEOUT", "not found", "No module"]):
                    fix_loop_active = False
                    print(f"  => 无法自动修复（环境问题）。")
                    break

                print(f"  => 正在将反馈发送给程序员进行修复...")
                state.generated_code = self.coder.apply_fix(
                    state.architecture, state.spec, feedback
                )
                if not state.generated_code:
                    print("  => 程序员未返回文件 — 停止修复循环。")
                    break
                self.coder.write_all(state.project_root)
                print(f"  => 文件已重新生成。")

        # 清理测试运行产生的构建产物
        self._cleanup(state.project_root)

        # 生成测试报告
        state.test_report = self.tester.generate_report(state.test_results, state.spec)
        save_test_report(state.project_root, state.test_report, "test-report.md")
        print(f"  => 测试报告已保存。")

        # 步骤 5: 打包
        print("\n[5/5] [打包器] 正在创建压缩包...")
        state.zip_path = create_zip(state.project_root, f"autoapi_{timestamp}")
        print(f"  => 输出: {state.zip_path}")

        # 汇总
        status_str = "通过" if state.success else "部分通过（详见报告）"
        print("\n" + "=" * 60)
        print("[AutoAPI] 流水线完成！")
        print(f"  项目目录 : {state.project_root}")
        print(f"  压缩包   : {state.zip_path}")
        print(f"  状态     : {status_str}")
        print(f"  修复循环 : {state.fix_attempts} 次")
        print("=" * 60)

        return state

    def _write_architecture_assets(self, state):
        """从架构规格中写入额外资源（例如 requirements.txt、sql）。"""
        manifest = state.architecture.get("file_manifest", "")
        for line in manifest.split("\n"):
            line = line.strip()
            if "requirements.txt" in line or "pom.xml" in line:
                continue  # 由程序员生成

    def _cleanup(self, root: Path):
        """删除测试运行留下的构建产物。"""
        for pattern in ["__pycache__", ".pytest_cache", "*.pyc", "*.class"]:
            for p in root.rglob(pattern):
                if p.is_dir():
                    shutil.rmtree(p, ignore_errors=True)
                else:
                    p.unlink(missing_ok=True)
