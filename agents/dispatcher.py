"""
调度员智能体 — 将用户需求分解为 API 规格、数据库模式、业务规则。
"""
from typing import Dict, Any
from .base_agent import BaseAgent


DISPATCHER_SYSTEM_PROMPT = """你是多智能体代码生成系统中的**调度员智能体**。
你的职责是分析用户需求，生成结构化的规格说明，包括：
1. API 端点（方法、路径、请求/响应格式）
2. 数据库模式（表、列、类型、关系）
3. 业务规则（校验、权限、工作流）

请严格按照以下 Markdown 格式输出：

## API 端点
- `METHOD /path` — 描述
  - 请求: {json}
  - 响应: {json}

## 数据库模式
- **表名**: 列1 类型, 列2 类型, 外键 -> 关联表

## 业务规则
- 规则描述

## 摘要
- project_type: fastapi
- description: 一行总结
"""


class DispatcherAgent(BaseAgent):
    name = "dispatcher"

    def __init__(self, llm_client=None):
        super().__init__(llm_client)

    def _sys_prompt(self):
        return DISPATCHER_SYSTEM_PROMPT

    def analyze(self, user_request: str) -> Dict[str, Any]:
        """分析用户需求并返回结构化的规格说明。"""
        raw = self.think(f"分析以下需求并生成完整的规格说明：\n\n{user_request}")
        sections = self.extract_markdown_sections(raw)

        # 确定项目类型
        summary = sections.get("摘要", "")
        proj_type = "fastapi"

        return {
            "raw_spec": raw,
            "api_endpoints": sections.get("API 端点", ""),
            "db_schema": sections.get("数据库模式", ""),
            "business_rules": sections.get("业务规则", ""),
            "summary": summary,
            "project_type": proj_type,
        }
