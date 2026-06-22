#!/usr/bin/env python3
"""
AutoAPI — 多智能体代码生成器
=============================
用法:
    python main.py "用 FastAPI 构建一个带 CRUD 操作的用户管理 API"

环境变量:
    AUTOAPI_API_KEY       DeepSeek API 密钥（或通过 --api-key 传入）
    AUTOAPI_API_BASE      API 地址（默认: https://api.deepseek.com/v1）
    AUTOAPI_MODEL         模型名称（默认: deepseek-v4-flash）
"""
import os
import sys
import argparse
from pathlib import Path

# 确保项目根目录在 sys.path 中
PROJECT_ROOT = Path(__file__).parent.resolve()
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from orchestrator import Orchestrator
from utils.config import LLM_API_KEY, LLM_MODEL


def main():
    parser = argparse.ArgumentParser(
        description="AutoAPI — 多智能体代码生成器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("request", nargs="?", help="用户需求描述")
    parser.add_argument("--api-key", help="DeepSeek API 密钥（覆盖 AUTOAPI_API_KEY 环境变量）")
    parser.add_argument("--model", default=LLM_MODEL, help=f"模型名称（默认: {LLM_MODEL}）")
    parser.add_argument("--interactive", "-i", action="store_true",
                        help="交互模式：逐步输入需求")
    parser.add_argument("--list-outputs", action="store_true",
                        help="列出已生成的项目")

    args = parser.parse_args()

    # ── 列出已生成的项目 ──
    if args.list_outputs:
        outputs_dir = PROJECT_ROOT / "outputs"
        if not outputs_dir.exists():
            print("暂无已生成的项目。")
            return
        for f in sorted(outputs_dir.iterdir()):
            if f.is_dir():
                print(f"📁 {f.name}/")
            elif f.suffix == ".zip":
                size = f.stat().st_size / 1024
                print(f"📦 {f.name}（{size:.1f} KB）")
        return

    # ── 获取用户需求 ──
    request = args.request
    if args.interactive:
        print("AutoAPI 交互模式（输入 'exit' 退出）")
        print("-" * 50)
        while True:
            try:
                req = input("\n请输入你的需求：\n> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if not req or req.lower() in ("exit", "quit"):
                break
            _run_pipeline(req, args)
    elif request:
        _run_pipeline(request, args)
    else:
        parser.print_help()


def _run_pipeline(request: str, args):
    api_key = args.api_key or LLM_API_KEY
    if not api_key:
        print("\n⚠️  未配置 API 密钥。将以模拟模式运行（不会真正调用 LLM）。")
        print("   设置 AUTOAPI_API_KEY 环境变量或使用 --api-key 来启用 DeepSeek。\n")
        resp = input("继续以模拟模式运行？（Y/n）：").strip().lower()
        if resp in ("n", "no"):
            print("已中止。")
            return

    orch = Orchestrator(api_key=api_key, model=args.model)
    state = orch.run(request)

    print(f"\n✅ 输出压缩包: {state.zip_path}")
    print(f"📄 测试报告: {state.project_root / 'test-report.md'}")


if __name__ == "__main__":
    main()
