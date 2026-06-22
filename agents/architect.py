"""
架构师智能体 — 设计 MVC/代码结构，生成 requirements.txt。
"""

from typing import Dict, Any
from .base_agent import BaseAgent


ARCHITECT_SYSTEM_PROMPT = """你是多智能体代码生成系统中的**架构师智能体**。
你的职责是接收调度员的规格说明，并生成：
1. 清晰的项目目录结构（树形）
2. 对于 FastAPI：包含所有依赖的 requirements.txt
3. 文件清单，列出所有需要生成的文件及其顺序

请严格按照以下格式输出：

## 目录结构
```
project/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── models/
│   ├── schemas/
│   ├── routers/
│   └── services/
├── tests/
├── requirements.txt
└── sql/
    └── init.sql
```

## 文件清单
1. relative/path/file.ext — 用途说明
2. ...

## 外部配置
- database: sqlite / postgres / mysql
- orm: sqlalchemy / peewee / jpa
- 其他依赖
"""


class ArchitectAgent(BaseAgent):
    name = "architect"

    def __init__(self, llm_client=None):
        super().__init__(llm_client)

    def _sys_prompt(self):
        return ARCHITECT_SYSTEM_PROMPT

    def design(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """根据调度员的规格说明设计项目架构。"""
        context = (
            f"项目类型: {spec.get('project_type', 'fastapi')}\n"
            f"API 规格:\n{spec.get('api_endpoints', '')}\n\n"
            f"数据库模式:\n{spec.get('db_schema', '')}\n\n"
            f"业务规则:\n{spec.get('business_rules', '')}\n\n"
            f"摘要:\n{spec.get('summary', '')}"
        )
        raw = self.think("设计完整的项目架构。", context)
        sections = self.extract_markdown_sections(raw)

        # 解析文件清单 — 处理带或不带反引号的路径
        files_to_generate = {}
        manifest_text = sections.get("文件清单", "")
        for line in manifest_text.split("\n"):
            line = line.strip()
            # 匹配编号行，例如 "1. path/file.py — 描述"
            # 或者 "1. `path/file.py` — 描述"
            if line and line[0].isdigit() and ". " in line:
                # 按第一个破折号分割
                sep = " — " if " — " in line else " - "
                parts = line.split(sep, 1) if sep in line else [line]
                if len(parts) >= 1:
                    path_part = parts[0].strip()
                    # 去掉 "N. " 或 "N." 前缀
                    for i in range(1, 10):
                        prefix = f"{i}. "
                        if path_part.startswith(prefix):
                            path_part = path_part[len(prefix):]
                            break
                    # 去掉反引号
                    path_part = path_part.strip("`").strip()
                    if path_part:
                        description = parts[1].strip() if len(parts) > 1 else ""
                        files_to_generate[path_part] = description

        return {
            "directory_structure": sections.get("目录结构", ""),
            "file_manifest": manifest_text,
            "files_to_generate": files_to_generate,
            "external_config": sections.get("外部配置", ""),
            "raw_design": raw,
        }
