"""
程序员智能体 — 生成代码文件：控制器、服务、模型、数据库脚本。
"""
import re
from typing import Dict, Any, List
from pathlib import Path
from .base_agent import BaseAgent
from autoapi.utils.file_ops import write_file


CODER_SYSTEM_PROMPT = """你是多智能体代码生成系统中的**程序员智能体**。
你的职责是编写生产就绪的代码文件。

规则：
- 始终输出完整、可运行的代码
- 严格遵循架构设计
- 使用恰当的错误处理、日志记录和类型提示
- 每个文件输出一个代码块，并在注释中包含文件路径

每个文件的输出格式：
```python
# path: app/routers/users.py
from fastapi import APIRouter
...
```

"""


class CoderAgent(BaseAgent):
    name = "coder"

    def __init__(self, llm_client=None):
        super().__init__(llm_client)
        self.generated_files: Dict[str, str] = {}

    def _sys_prompt(self):
        return CODER_SYSTEM_PROMPT

    def generate(self, architecture: Dict[str, Any], spec: Dict[str, Any],
                 fix_feedback: str = "") -> Dict[str, str]:
        """为清单中所有文件生成代码。

        返回 相对路径 -> 内容 的字典。
        """
        files_to_gen = architecture.get("files_to_generate", {})

        context_parts = [
            f"项目类型: {spec.get('project_type', 'fastapi')}",
            f"API 端点:\n{spec.get('api_endpoints', '')}",
            f"数据库模式:\n{spec.get('db_schema', '')}",
            f"业务规则:\n{spec.get('business_rules', '')}",
            f"目录结构:\n{architecture.get('directory_structure', '')}",
            f"外部配置:\n{architecture.get('external_config', '')}",
        ]
        if files_to_gen:
            manifest_str = "\n".join(f"- {k}  # {v}" for k, v in files_to_gen.items())
            context_parts.append(f"需要生成的文件:\n{manifest_str}")
        if fix_feedback:
            context_parts.append(f"[测试员的修复反馈]\n{fix_feedback}")

        context = "\n\n".join(context_parts)

        if files_to_gen:
            file_list = "\n".join(f"- {k}" for k in files_to_gen)
            instruction = (
                f"生成以下所有文件，内容为完整、可投入生产的代码。"
                f"每个文件放在围栏代码块中，并在注释中包含路径。\n\n"
                f"待生成文件:\n{file_list}"
            )
        else:
            instruction = (
                "生成一个完整、可运行的项目，包含所有必要文件。"
                "每个文件放在围栏代码块中，并在注释中包含路径。\n\n"
                "至少包括：主入口、模型、模式定义、路由、数据库配置、requirements.txt 和测试文件。"
            )

        raw = self.think(instruction, context)

        # 解析代码块
        self.generated_files = self._parse_code_blocks(raw)
        return self.generated_files

    def _parse_code_blocks(self, text: str) -> Dict[str, str]:
        """解析 ```lang 代码块（含路径注释）为 {路径: 内容}。"""
        files = {}
        # 模式: ```lang\n...内容...``` 
        pattern = r"```(\w+)\s*\n(.*?)```"
        for match in re.finditer(pattern, text, re.DOTALL):
            lang = match.group(1)
            content = match.group(2).strip()
            path = self._extract_path(content, lang)
            if path:
                files[path] = content
        return files

    def _extract_path(self, content: str, lang: str) -> str:
        """从代码块的首行注释中提取文件路径。"""
        first_line = content.split("\n")[0].strip()
        for prefix in ["# path:", "// path:", "<!-- path:", "# file:", "// file:"]:
            if first_line.lower().startswith(prefix.lower()):
                path = first_line[len(prefix):].strip().strip("-->").strip()
                # 跳过明显的非路径条目（例如 "path:" 后面没跟实际路径）
                if path and not path.startswith("path:"):
                    return path
        return ""

    def write_all(self, project_root: Path) -> List[Path]:
        """将所有生成的文件写入磁盘。"""
        written = []
        for rel_path, content in self.generated_files.items():
            full_path = project_root / rel_path
            write_file(full_path, content)
            written.append(full_path)
        return written

    def apply_fix(self, architecture: Dict[str, Any], spec: Dict[str, Any],
                  test_feedback: str) -> Dict[str, str]:
        """根据测试反馈重新生成代码。"""
        return self.generate(architecture, spec, fix_feedback=test_feedback)
