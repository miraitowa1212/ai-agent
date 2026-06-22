# AutoAPI 多智能体生成系统 — 技术白皮书

> **版本**: 1.0.0  
> **LLM 后端**: DeepSeek v4 Flash (OpenAI 兼容 API)  
> **目标输出**: 可运行的 Spring Boot / FastAPI 项目压缩包 + 数据库脚本 + 测试报告

---

## 目录

1. [系统架构总览](#1-系统架构总览)
2. [智能体 (Agent) 设计](#2-智能体-agent-设计)
3. [流水线编排 (Orchestrator)](#3-流水线编排-orchestrator)
4. [LLM 通信层](#4-llm-通信层)
5. [文件工具层](#5-文件工具层)
6. [编码-测试-修复闭环](#6-编码-测试-修复闭环)
7. [项目类型支持](#7-项目类型支持)
8. [配置体系](#8-配置体系)
9. [异常处理与降级](#9-异常处理与降级)
10. [扩展与自定义](#10-扩展与自定义)

---

## 1. 系统架构总览

### 1.1 整体拓扑

```
┌─────────────────────────────────────────────────────────────┐
│                    用户需求 (自然语言)                         │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│                     Orchestrator (编排器)                    │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐     │
│  │Dispatcher│→ │Architect │→ │  Coder   │←→│  Tester  │     │
│  │ 调度员    │  │ 架构师    │  │  编码     │  │  测试     │     │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘     │
│                                           ↻ (修复循环)       │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                    输出产出                                   │
│  📁 项目目录  │  📦 ZIP 压缩包  │  📄 测试报告                  │
└─────────────────────────────────────────────────────────────┘
```

### 1.2 关键设计原则

| 原则 | 说明 |
|------|------|
| **单一职责** | 每个 Agent 只负责一个明确的子任务 |
| **顺序依赖** | Dispatcher → Architect → Coder，后依赖前 |
| **反馈闭环** | Coder ↔ Tester 形成修复循环，自动迭代 |
| **LLM 无关** | LLM 客户端封装为统一接口，可切换任意 OpenAI 兼容模型 |
| **项目类型无关** | 通过 spec 中 `project_type` 字段区分 FastAPI / Spring Boot |

---

## 2. 智能体 (Agent) 设计

### 2.1 基类 `BaseAgent`

**文件**: `agents/base_agent.py`

所有 Agent 继承自 `BaseAgent`，提供以下核心能力：

```python
class BaseAgent:
    name: str = "base"

    def __init__(self, llm_client: Optional[LLMClient] = None)
    def think(self, instruction: str, context: Optional[str] = None) -> str
    def extract_json_block(self, text: str) -> dict
    def extract_markdown_sections(self, text: str) -> dict
```

**技术要点**:

- **`think()` 方法**: 统一的消息构造器，将 instruction 与 context 拼接后发送给 LLM。context 作为前置信息，instruction 作为最终指令，符合 Chat Completion 的最佳实践。
- **`extract_markdown_sections()`**: 基于 `## ` 和 `# ` 标题分割的轻量级 Markdown 解析器，无外部依赖。每一对标题之间的内容作为一个 section，按标题名存入字典。
- **`extract_json_block()`**: 使用正则从 LLM 输出中提取 JSON 代码块 (````json ... ```` 或裸 `{...}`)，支持容错降级。

### 2.2 调度员 Dispatcher

**文件**: `agents/dispatcher.py`

```
职责: 自然语言需求 → 结构化规格说明
```

**系统提示词结构**:
```
You are the Dispatcher Agent...
Output in this exact Markdown format:

## API Endpoints
- METHOD /path — description
  - Request: {json}
  - Response: {json}

## Database Schema
- table_name: col1 TYPE, col2 TYPE, FK -> ref_table

## Business Rules
- rule description

## Summary
- project_type: fastapi | spring-boot
- description: one-line summary
```

**技术要点**:

- **输出格式约束**: 系统提示词明确规定了 Markdown 格式，使得后续 Agent 和代码都能稳定解析。
- **项目类型判定**: 从 `Summary` 段中扫描 `spring` / `java` 关键字，默认兜底为 `fastapi`。
- **返回结构**: `analyze()` 返回一个包含 `raw_spec`, `api_endpoints`, `db_schema`, `business_rules`, `summary`, `project_type` 的字典。

### 2.3 架构师 Architect

**文件**: `agents/architect.py`

```
职责: 规格说明 → MVC 代码结构设计 + 依赖文件
```

**系统提示词约束**:

- 输出目录树 (`## Directory Structure`)
- 输出文件清单 (`## File Manifest`) — 每行格式: `序号. 路径 — 描述`
- 输出外部配置 (`## External Configuration`) — 数据库、ORM、测试框架

**文件清单解析算法**:

```
1. 按行分割
2. 每行匹配 "数字. " 前缀
3. 分割描述符 " — " 或 " - "
4. 路径部分去除反引号 `` ` `` 和空白
5. 存入 {path: description} 字典
```

**路径清理**: 由于 LLM 可能输出带反引号的路径如 `` `app/main.py` ``，解析器使用 `.strip("`")` 进行清洗。

### 2.4 编码员 Coder

**文件**: `agents/coder.py`

```
职责: 结构设计 → 完整的项目代码文件
```

**输出格式约定**: 要求 LLM 为每个文件输出代码块，首行为路径注释：

```python
# path: app/routers/todos.py
from fastapi import APIRouter
...
```

```java
// path: src/main/java/com/example/controller/UserController.java
package com.example.controller;
...
```

**代码块解析算法** (`_parse_code_blocks`):

```python
pattern = r"```(\w+)\s*\n(.*?)```"
# 使用 re.DOTALL 跨行匹配
```

1. 用 `re.finditer` 找到所有 ```lang ... ``` 块
2. 对每块的 content，提取首行
3. 检查 `# path:` / `// path:` / `<!-- path:` 等前缀
4. 提取相对路径作为字典 key
5. 内容作为字典 value

**容错机制**:
- 空 manifest 时不短路，而是生成包含 `main.py`, `models`, `schemas`, `routes`, `database.py`, `requirements.txt`, `tests/` 的完整项目
- `apply_fix()` 复用 `generate()`，传入 `fix_feedback` 参数追加到 context

### 2.5 测试员 Tester

**文件**: `agents/tester.py`

```
职责: 生成测试 + 运行测试 + 错误反馈
```

**三类输出**:

| 类型 | 扩展名 | 用途 |
|------|--------|------|
| 单元测试 | `.py` (Python) / `.java` (Java) | pytest / JUnit 自动化测试 |
| HTTP 请求 | `.http` / `.sh` | 手动 API 测试 (VS Code REST Client / curl) |
| 数据库脚本 | `.sql` | 数据库初始化 DDL |

**测试执行流程** (`run_tests`):

```
FastAPI:
  └─ python -m pytest tests/ -v --tb=short

Spring Boot:
  └─ mvn test   (或 ./mvnw.cmd test)
```

**错误反馈提取** (`_build_feedback`):

```python
def _build_feedback(self, result):
    lines = ["## Test Failure Report\n"]
    # 从 stdout 提取 FAILED / ERROR / AssertionError 行
    # 从 stderr 提取最后 30 行
    return "\n".join(lines)
```

---

## 3. 流水线编排 (Orchestrator)

**文件**: `orchestrator.py`

### 3.1 PipelineState

贯穿全流程的状态对象：

```python
class PipelineState:
    user_request: str       # 原始用户需求
    spec: dict              # Dispatcher 输出
    architecture: dict      # Architect 输出
    generated_code: dict    # Coder 生成的 {path: content}
    test_results: dict      # Tester 执行结果
    test_report: str        # 测试报告 Markdown
    zip_path: Path          # 最终 ZIP 路径
    project_root: Path      # 项目目录
    fix_attempts: int       # 修复循环次数
    success: bool           # 最终状态
```

### 3.2 执行流程

```python
def run(self, user_request):
    # 1. 创建项目目录 (提前创建，确保后续写入安全)
    state.project_root.mkdir(parents=True, exist_ok=True)

    # 2. Dispatcher 分析需求
    state.spec = self.dispatcher.analyze(user_request)

    # 3. Architect 设计架构
    state.architecture = self.architect.design(state.spec)

    # 4. Coder 生成代码
    state.generated_code = self.coder.generate(...)
    self.coder.write_all(state.project_root)

    # 5. Tester 生成并运行测试 (含修复循环)
    while fix_loop_active and state.fix_attempts < MAX_CODER_RETRIES:
        state.test_results = self.tester.run_tests(...)
        if passed: break
        state.generated_code = self.coder.apply_fix(..., feedback)
        self.coder.write_all(...)

    # 6. 生成测试报告
    state.test_report = self.tester.generate_report(...)

    # 7. 打包为 ZIP
    state.zip_path = create_zip(state.project_root, ...)
```

### 3.3 资源清理

`_cleanup()` 方法在打包前移除构建产物：

```python
def _cleanup(self, root):
    for pattern in ["__pycache__", ".pytest_cache", "*.pyc", "*.class"]:
        for p in root.rglob(pattern):
            shutil.rmtree(p, ignore_errors=True)  # 目录
            p.unlink(missing_ok=True)             # 文件
```

---

## 4. LLM 通信层

**文件**: `utils/llm.py`

### 4.1 客户端设计

```python
class LLMClient:
    def __init__(self, api_key, model):
        self.api_key = api_key or LLM_API_KEY
        self.model = model or LLM_MODEL

    def chat(self, system_prompt, user_prompt) -> str
```

**技术细节**:

- **HTTP 客户端**: 使用 `httpx` 库而非 `requests`，因其原生支持 `timeout` 和异步接口
- **端点**: `POST {api_base}/chat/completions` (OpenAI 兼容格式)
- **超时**: 120 秒 (应对 DeepSeek 长思考链)
- **重试**: 不在客户端层重试 — 交由 Orchestrator 的业务逻辑处理

### 4.2 Mock 模式

当 `api_key` 为空或为 `"mock"` 时自动启用。MockReplies 类包含四个静态方法，每个返回与真实 LLM 输出结构一致的 Markdown/代码块，用于：

- 无网环境开发调试
- 流水线集成测试
- 演示和教学

**关键词匹配优先级** (避免跨 Agent 误触发):

```
1. "tester agent" in system  →  tester 回复
2. "architect agent" in system →  architect 回复
3. "coder agent" in system   →  coder 回复
4. "dispatcher agent" in system →  dispatcher 回复
```

---

## 5. 文件工具层

**文件**: `utils/file_ops.py`

### 5.1 核心函数

| 函数 | 说明 |
|------|------|
| `write_file(path, content)` | 自动创建父目录，写入 UTF-8 文件 |
| `scaffold_project(root, files)` | 批量写入 {相对路径: 内容} |
| `create_zip(project_root, name)` | 递归压缩项目目录到 `outputs/` |
| `run_shell(cmd, cwd, timeout)` | 执行 shell 命令，返回结构化结果 |
| `save_test_report(root, report)` | 写入测试报告 Markdown 文件 |

### 5.2 `run_shell` 设计

```python
def run_shell(cmd, cwd, timeout=60) -> dict:
    result = subprocess.run(cmd, cwd=cwd, capture_output=True,
                           text=True, timeout=timeout)
    return {
        "stdout": result.stdout,
        "stderr": result.stderr,
        "returncode": result.returncode,
    }
```

**异常处理**:
- `TimeoutExpired`: 返回 `{"stderr": "TIMEOUT", "returncode": -1}`
- `FileNotFoundError`: 返回错误描述，`returncode = -1`

---

## 6. 编码-测试-修复闭环

### 6.1 循环流程

```
                    ┌──────────┐
                    │  Coder   │
                    │ 生成代码  │
                    └────┬─────┘
                         │
                         ▼
                    ┌──────────┐
                    │  Tester  │
                    │ 运行测试  │
                    └────┬─────┘
                         │
               ┌─────────┴─────────┐
               ▼                   ▼
          测试通过             测试失败
               │                   │
               │           ┌───────▼────────┐
               │           │ 提取错误反馈    │
               │           │ (stdout/stderr) │
               │           └───────┬────────┘
               │                   │
               │           ┌───────▼────────┐
               │           │  Coder.apply_fix│
               │           │  (加 fix_feedback│
               │           │   上下文重生成)  │
               │           └───────┬────────┘
               │                   │
               │           ┌───────▼────────┐
               │           │  重写文件 +     │
               │           │  重新运行测试    │
               │           └───────┬────────┘
               │                   │
               ▼                   ▼
            ✅ 成功         ❌ 已达最大重试 (3次)
```

### 6.2 终止条件

- **成功终止**: 测试全部通过 (`returncode == 0`)
- **环境终止**: 检测到 `TIMEOUT` / `not found` / `No module` 等环境问题，跳过继续修复
- **资源终止**: 达最大重试次数 (`MAX_CODER_RETRIES`，默认 3)
- **空结果终止**: Coder 返回空字典时停止

### 6.3 反馈格式

Tester 将失败信息格式化为以下结构传递给 Coder：

```
## Test Failure Report
FAILED tests/test_todos.py::test_create_todo - AssertionError: ...
FAILED tests/test_todos.py::test_list_todos - TypeError: ...

### stderr (last 30 lines)
...
```

Coder 将此信息作为 `fix_feedback` 附加到 context 末尾，LLM 在生成时即可感知错误并进行修正。

---

## 7. 项目类型支持

### 7.1 FastAPI (Python)

**自动生成的依赖** (`requirements.txt`):
```
fastapi>=0.110.0
uvicorn>=0.27.0
sqlalchemy>=2.0.0
pydantic>=2.0.0
pytest>=7.4.0
httpx>=0.27.0
pytest-asyncio>=0.21.0
```

**MVC 结构**:
```
project/
├── app/
│   ├── __init__.py
│   ├── main.py             # FastAPI app entry
│   ├── models.py           # SQLAlchemy ORM models
│   ├── schemas.py          # Pydantic request/response
│   ├── database.py         # Engine + SessionLocal
│   └── routers/            # API route handlers
├── tests/
│   ├── test_*.py           # pytest unit tests
│   └── test_*.http         # HTTP request files
├── sql/
│   └── init.sql            # DDL scripts
└── requirements.txt
```

**测试命令**: `python -m pytest tests/ -v --tb=short`

### 7.2 Spring Boot (Java)

**自动生成的依赖** (`pom.xml`):
```xml
<dependencies>
    <dependency>spring-boot-starter-web</dependency>
    <dependency>spring-boot-starter-data-jpa</dependency>
    <dependency>h2</dependency>
    <dependency>spring-boot-starter-test</dependency>
</dependencies>
```

**MVC 结构**:
```
project/
├── src/main/java/com/example/
│   ├── Application.java     # @SpringBootApplication
│   ├── controller/          # @RestController
│   ├── service/             # @Service
│   ├── repository/          # JPA Repository
│   └── model/               # @Entity
├── src/test/java/
│   └── controller/          # @WebMvcTest / @SpringBootTest
├── sql/
│   └── init.sql
└── pom.xml
```

**测试命令**: `mvn test` 或 `./mvnw.cmd test`

---

## 8. 配置体系

**文件**: `utils/config.py`

### 8.1 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `AUTOAPI_LLM_PROVIDER` | `deepseek` | LLM 提供商标识 |
| `AUTOAPI_MODEL` | `deepseek-v4-flash` | 模型名 |
| `AUTOAPI_API_KEY` | `""` | API 密钥 |
| `AUTOAPI_API_BASE` | `https://api.deepseek.com/v1` | API 端点 |
| `AUTOAPI_TEMPERATURE` | `0.3` | 生成温度 (低=确定性高) |
| `AUTOAPI_MAX_TOKENS` | `8192` | 最大输出 token |
| `AUTOAPI_MAX_CODER_RETRIES` | `3` | 修复循环最大次数 |
| `AUTOAPI_MAX_TESTER_RETRIES` | `3` | 测试重试最大次数 |

### 8.2 加载优先级

```
命令行 --api-key > 环境变量 AUTOAPI_API_KEY > config.py 默认值
```

### 8.3 .env 模板

提供了 `.env.example` 文件作为配置模板，用户复制为 `.env` 后填入密钥即可。

---

## 9. 异常处理与降级

### 9.1 异常场景矩阵

| 场景 | 处理方式 |
|------|----------|
| 无 API Key | 自动降级 Mock 模式，提示用户配置 |
| LLM API 超时 | 异常捕获 → 降级 Mock 回复 + 日志输出 |
| 网络错误 (DNS/SSL) | `httpx` 异常捕获 → 返回错误信息 + Mock 降级 |
| 测试文件不存在 | `subprocess.run` → `FileNotFoundError` → 返回错误描述 |
| 测试执行超时 | `TimeoutExpired` → 返回 TIMEOUT 信息 |
| 编译错误 | pytest / Maven 输出到 stdout/stderr → 反馈循环处理 |
| 项目目录创建失败 | 提前 `mkdir(parents=True)` + Orchestrator 捕获 |

### 9.2 Mock 降级链

```
api_key 为空或 "mock"
    └─ LLMClient.chat()
        └─ _mock_reply()
            └─ 根据 System Prompt 关键词分发到对应 Agent 的 MockReplies
```

### 9.3 修复循环终止保护

```python
if any(kw in feedback for kw in ["TIMEOUT", "not found", "No module"]):
    fix_loop_active = False
    break
```

防止环境配置问题导致无限重试。

---

## 10. 扩展与自定义

### 10.1 添加新的项目类型

1. 在 `agents/dispatcher.py` 的 `DISPATCHER_SYSTEM_PROMPT` 中添加新的 `project_type` 选项
2. 在 `agents/architect.py` 中为新的项目类型设计目录结构和依赖
3. 在 `agents/tester.py` 的 `run_tests()` 中添加对应的测试命令

### 10.2 切换 LLM 模型

任何 OpenAI 兼容 API 均可：

```bash
set AUTOAPI_API_BASE=https://api.openai.com/v1
set AUTOAPI_MODEL=gpt-4o
set AUTOAPI_API_KEY=sk-...
```

### 10.3 调整 Agent 行为

- **修改系统提示词**: 重写对应 Agent 的 `_sys_prompt()` 方法
- **自定义输出格式**: 修改 Agent 的 `_sys_prompt()` 中的格式约束
- **添加新 Agent**: 继承 `BaseAgent`，实现 `_sys_prompt()` 和业务方法，在 `Orchestrator` 中注册

### 10.4 扩展输出内容

- 在 `file_ops.py` 中添加新的打包格式 (tar.gz, 7z 等)
- 在 `templates/` 目录下添加预设项目模板，供 Architect 引用

---

## 附录: 文件索引

| 文件 | 行数 (约) | 核心作用 |
|------|-----------|----------|
| `main.py` | 90 | CLI 入口、参数解析、交互模式 |
| `orchestrator.py` | 160 | 工作流编排、状态管理、资源清理 |
| `agents/base_agent.py` | 65 | Agent 基类、LLM 通信、Markdown/JSON 解析 |
| `agents/dispatcher.py` | 50 | 需求分析、结构化规格输出 |
| `agents/architect.py` | 80 | MVC 设计、文件清单解析 |
| `agents/coder.py` | 130 | 代码生成、代码块解析、路径提取 |
| `agents/tester.py` | 190 | 测试生成、执行、反馈提取、报告生成 |
| `utils/config.py` | 30 | 环境变量加载、默认配置 |
| `utils/llm.py` | 250 | LLM 客户端、Mock 回复系统 |
| `utils/file_ops.py` | 65 | 文件 I/O、ZIP 打包、Shell 执行 |
