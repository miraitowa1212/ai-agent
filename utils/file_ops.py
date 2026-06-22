"""
文件操作、项目搭建和 ZIP 打包。
"""
import os
import shutil
import zipfile
import subprocess
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

from .config import OUTPUT_DIR


def write_file(path: Path, content: str) -> Path:
    """将内容写入文件，必要时创建父目录。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def scaffold_project(project_root: Path, files: Dict[str, str]) -> Path:
    """从 相对路径 -> 内容 字典搭建项目。"""
    for rel_path, content in files.items():
        full_path = project_root / rel_path
        write_file(full_path, content)
    return project_root


def create_zip(project_root: Path, output_name: Optional[str] = None) -> Path:
    """将项目目录打包为 ZIP 并保存到 outputs/，返回 ZIP 路径。"""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    name = output_name or f"project_{datetime.now():%Y%m%d_%H%M%S}"
    zip_path = OUTPUT_DIR / f"{name}.zip"

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in project_root.rglob("*"):
            if file_path.is_file():
                arcname = file_path.relative_to(project_root)
                zf.write(file_path, arcname)

    return zip_path


def run_shell(cmd: List[str], cwd: Path, timeout: int = 60) -> Dict:
    """执行 shell 命令并返回 stdout、stderr、returncode。"""
    try:
        result = subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return {
            "stdout": result.stdout,
            "stderr": result.stderr,
            "returncode": result.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"stdout": "", "stderr": "TIMEOUT", "returncode": -1}
    except FileNotFoundError as e:
        return {"stdout": "", "stderr": str(e), "returncode": -1}


def save_test_report(project_root: Path, report_content: str,
                     report_name: str = "test-report.md") -> Path:
    """将测试报告保存到项目根目录。"""
    report_path = project_root / report_name
    write_file(report_path, report_content)
    return report_path
