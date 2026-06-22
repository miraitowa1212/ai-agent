"""
AutoAPI — 多智能体系统配置文件
"""
import os
from pathlib import Path

# === 基础路径 ===
PROJECT_ROOT = Path(__file__).parent.parent.resolve()
OUTPUT_DIR = PROJECT_ROOT / "outputs"
TEMPLATES_DIR = PROJECT_ROOT / "templates"

# === LLM 配置 ===
# 默认：DeepSeek v4 Flash
LLM_PROVIDER = os.getenv("AUTOAPI_LLM_PROVIDER", "deepseek")
LLM_MODEL = os.getenv("AUTOAPI_LLM_MODEL", "deepseek-v4-flash")
LLM_API_KEY = os.getenv("AUTOAPI_API_KEY", "sk-0373a4fec959492b99602a862d274553")
LLM_API_BASE = os.getenv("AUTOAPI_API_BASE", "https://api.deepseek.com")
LLM_TEMPERATURE = float(os.getenv("AUTOAPI_TEMPERATURE", "0.3"))
LLM_MAX_TOKENS = int(os.getenv("AUTOAPI_MAX_TOKENS", "8192"))

# === 工作流 ===
MAX_CODER_RETRIES = int(os.getenv("AUTOAPI_MAX_CODER_RETRIES", "3"))
MAX_TESTER_RETRIES = int(os.getenv("AUTOAPI_MAX_TESTER_RETRIES", "3"))

# === 项目类型 ===
SUPPORTED_PROJECT_TYPES = ["fastapi"]
