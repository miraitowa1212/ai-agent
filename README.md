# AutoAPI — 多智能体代码生成器

AutoAPI 是一个多智能体系统，能够根据自然语言需求自动生成可运行的 FastAPI 项目。

## 架构

```
用户需求
    │
    ▼
┌──────────────┐
│  调度员      │  🧠  分解需求 → API 规格、数据库模式、业务规则
└──────┬───────┘
       │
       ▼
┌──────────────┐
│  架构师      │  🏗️  设计 MVC 结构，生成 requirements.txt
└──────┬───────┘
       │
       ▼
┌──────────────┐     ┌──────────────┐
│  程序员      │ ◄── │  测试员      │  💻◄►🧪  修复循环（失败时自动重试）
└──────┬───────┘     └──────────────┘
       │
       ▼
   📦 ZIP 压缩包 + 测试报告 + 数据库脚本
```

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 设置 API 密钥
set AUTOAPI_API_KEY=你的_deepseek_api_密钥

# 以交互模式运行
python main.py -i

# 或直接传入需求
python main.py "用 FastAPI 构建一个用户管理 API，包含 CRUD 操作、SQLite 数据库"
```

## 智能体角色

| 智能体 | 职责 |
|-------|------|
| **调度员** | 分析用户需求，定义 API 端点、数据库模式、业务规则 |
| **架构师** | 设计项目 MVC 结构，生成依赖文件 |
| **程序员** | 编写控制器/服务/模型代码、数据库初始化脚本 |
| **测试员** | 生成单元测试 + HTTP 请求文件，执行测试，自动反馈给程序员 |

## 支持的项目类型

- **FastAPI**（Python）— SQLAlchemy、Pydantic、pytest

## 配置

`.env.example` 中列出了所有可选配置：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `AUTOAPI_API_KEY` | — | DeepSeek API 密钥 |
| `AUTOAPI_API_BASE` | `https://api.deepseek.com/v1` | API 地址 |
| `AUTOAPI_MODEL` | `deepseek-v4-flash` | 模型名称 |
| `AUTOAPI_TEMPERATURE` | `0.3` | LLM 温度参数 |
| `AUTOAPI_MAX_TOKENS` | `8192` | 每次响应的最大 token 数 |
| `AUTOAPI_MAX_CODER_RETRIES` | `3` | 最大代码修复迭代次数 |

## 输出

运行后，请查看 `outputs/` 目录：
- `outputs/autoapi_project_<timestamp>/` — 完整生成的项目目录
- `outputs/autoapi_<timestamp>.zip` — 打包后的项目压缩包
- `test-report.md` — 测试执行报告
