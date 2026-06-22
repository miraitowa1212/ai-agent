"""
基础智能体 — 所有智能体都继承此类。
"""

import json
import re
from typing import Optional
from autoapi.utils.config import LLM_API_KEY
from autoapi.utils.llm import LLMClient


class BaseAgent:
    """AutoAPI 系统中所有智能体的基类。"""

    name: str = "base"

    def __init__(self, llm_client: Optional[LLMClient] = None):
        self.llm = llm_client or LLMClient()

    def _sys_prompt(self) -> str:
        return f"你是 {self.name}，AutoAPI 系统中的一个 AI 智能体。"

    def think(self, instruction: str, context: Optional[str] = None) -> str:
        """向 LLM 发送提示词并返回响应。"""
        user_msg = instruction
        if context:
            user_msg = f"[上下文]\n{context}\n\n[指令]\n{instruction}"
        return self.llm.chat(self._sys_prompt(), user_msg)

    def extract_json_block(self, text: str) -> dict:
        """从 LLM 输出中提取第一个 JSON 代码块。"""
        # 尝试 ```json ... ``` 代码块
        m = re.search(r"```(?:json)?\s*\n?(.*?)```", text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(1).strip())
            except json.JSONDecodeError:
                pass
        # 尝试裸 { ... }
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
        # 兜底：将原始文本作为字典返回
        return {"raw": text}

    def extract_markdown_sections(self, text: str) -> dict:
        """将 Markdown 标题解析为字典。"""
        sections = {}
        current_heading = None
        current_lines = []
        for line in text.split("\n"):
            if line.startswith("## "):
                if current_heading:
                    sections[current_heading] = "\n".join(current_lines).strip()
                current_heading = line[3:].strip()
                current_lines = []
            elif line.startswith("# "):
                if current_heading:
                    sections[current_heading] = "\n".join(current_lines).strip()
                current_heading = line[2:].strip()
                current_lines = []
            else:
                current_lines.append(line)
        if current_heading:
            sections[current_heading] = "\n".join(current_lines).strip()
        return sections
