"""
LLM API 封装 — 用于 DeepSeek（兼容 OpenAI 格式）。
"""
import json
import httpx
from typing import Optional
from .config import LLM_API_KEY, LLM_API_BASE, LLM_MODEL, LLM_TEMPERATURE, LLM_MAX_TOKENS


class LLMClient:
    """一个轻量级的 OpenAI 兼容 LLM 客户端（用于 DeepSeek 等）。"""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or LLM_API_KEY
        self.model = model or LLM_MODEL
        self.api_base = LLM_API_BASE
        self.temperature = LLM_TEMPERATURE
        self.max_tokens = LLM_MAX_TOKENS

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        """发送聊天补全请求并返回响应文本。"""
        if not self.api_key or self.api_key == "mock":
            return self._mock_reply(system_prompt, user_prompt)

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }

        try:
            resp = httpx.post(
                f"{self.api_base}/chat/completions",
                headers=headers,
                json=payload,
                timeout=120,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
        except Exception as e:
            return f"[LLM 错误: {e}]\n{self._mock_reply(system_prompt, user_prompt)}"

    def _mock_reply(self, system: str, user: str) -> str:
        """生成结构化的模拟输出用于测试。
        优先检查更具体的角色关键词，避免部分关键词误匹配。
        """
        s = system.lower()
        # 先检查最具体的
        if "tester agent" in s:
            return MockReplies.tester(user)
        if "architect agent" in s:
            return MockReplies.architect()
        if "coder agent" in s:
            return MockReplies.coder(user)
        if "dispatcher" in s and "agent" in s:
            return MockReplies.dispatcher()
        # 更宽泛的兜底匹配
        if "tester" in s:
            return MockReplies.tester(user)
        if "architect" in s:
            return MockReplies.architect()
        if "coder" in s:
            return MockReplies.coder(user)
        if "dispatcher" in s:
            return MockReplies.dispatcher()
        return f"# 模拟回复: {system[:50]}..."


class MockReplies:
    """用于测试流水线的真实模拟回复。"""

    @staticmethod
    def dispatcher():
        return """## API 端点
- `POST /api/todos` — 创建新的待办事项
  - 请求: {"title": "string", "description": "string", "completed": false}
  - 响应: {"id": 1, "title": "string", "description": "string", "completed": false}
- `GET /api/todos` — 获取所有待办事项
  - 响应: [{"id": 1, "title": "string", "description": "string", "completed": false}]
- `GET /api/todos/{id}` — 根据 ID 获取单个待办事项
  - 响应: {"id": 1, "title": "string", "description": "string", "completed": false}
- `PUT /api/todos/{id}` — 更新待办事项
  - 请求: {"title": "string", "description": "string", "completed": false}
  - 响应: {"id": 1, "title": "string", "description": "string", "completed": false}
- `DELETE /api/todos/{id}` — 删除待办事项
  - 响应: {"message": "deleted"}

## 数据库模式
- **todos**: id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, description TEXT, completed BOOLEAN DEFAULT 0, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

## 业务规则
- title 为必填项（最少 1 字符，最多 200 字符）
- completed 默认为 false
- GET 列表支持 ?completed=true/false 过滤
- DELETE 在 ID 不存在时返回 404

## 摘要
- project_type: fastapi
- description: 基于 FastAPI 和 SQLite 的待办事项列表 API"""

    @staticmethod
    def architect():
        return """## 目录结构
```
project/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   ├── database.py
│   └── routers/
│       ├── __init__.py
│       └── todos.py
├── tests/
│   └── test_todos.py
├── requirements.txt
└── sql/
    └── init.sql
```

## 文件清单
1. `app/__init__.py` — 包初始化
2. `app/main.py` — FastAPI 应用入口
3. `app/models.py` — SQLAlchemy 待办事项模型
4. `app/schemas.py` — Pydantic 请求/响应模式
5. `app/database.py` — 数据库连接和会话管理
6. `app/routers/__init__.py` — 路由包初始化
7. `app/routers/todos.py` — 待办事项 CRUD 端点
8. `tests/test_todos.py` — 待办事项 API 的单元测试
9. `requirements.txt` — Python 依赖
10. `sql/init.sql` — 数据库初始化 DDL

## 外部配置
- database: sqlite
- orm: sqlalchemy
- 其他: fastapi, uvicorn, pydantic"""

    @staticmethod
    def coder(user_prompt: str):
        return """```python
# path: app/__init__.py
```

```python
# path: app/main.py
from fastapi import FastAPI
from app.routers import todos

app = FastAPI(title="Todo API", description="一个简单的待办事项 API")

app.include_router(todos.router, prefix="/api")

@app.get("/")
def root():
    return {"message": "Todo API 已启动，访问 /docs 查看交互式文档"}
```

```python
# path: app/models.py
from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.ext.declarative import declarative_base
import datetime

Base = declarative_base()

class Todo(Base):
    __tablename__ = "todos"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    description = Column(String, nullable=True)
    completed = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
```

```python
# path: app/schemas.py
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class TodoCreate(BaseModel):
    title: str
    description: Optional[str] = None
    completed: Optional[bool] = False

class TodoUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    completed: Optional[bool] = None

class TodoResponse(BaseModel):
    id: int
    title: str
    description: Optional[str] = None
    completed: bool
    created_at: datetime

    class Config:
        from_attributes = True
```

```python
# path: app/database.py
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

SQLALCHEMY_DATABASE_URL = "sqlite:///./todos.db"

engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

```python
# path: app/routers/__init__.py
```

```python
# path: app/routers/todos.py
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
from app import models, schemas
from app.database import get_db

router = APIRouter()

@router.post("/todos", response_model=schemas.TodoResponse, status_code=201)
def create_todo(todo: schemas.TodoCreate, db: Session = Depends(get_db)):
    db_todo = models.Todo(**todo.model_dump())
    db.add(db_todo)
    db.commit()
    db.refresh(db_todo)
    return db_todo

@router.get("/todos", response_model=list[schemas.TodoResponse])
def list_todos(completed: Optional[bool] = Query(None), db: Session = Depends(get_db)):
    query = db.query(models.Todo)
    if completed is not None:
        query = query.filter(models.Todo.completed == completed)
    return query.all()

@router.get("/todos/{todo_id}", response_model=schemas.TodoResponse)
def get_todo(todo_id: int, db: Session = Depends(get_db)):
    todo = db.query(models.Todo).filter(models.Todo.id == todo_id).first()
    if not todo:
        raise HTTPException(status_code=404, detail="未找到该待办事项")
    return todo

@router.put("/todos/{todo_id}", response_model=schemas.TodoResponse)
def update_todo(todo_id: int, todo: schemas.TodoUpdate, db: Session = Depends(get_db)):
    db_todo = db.query(models.Todo).filter(models.Todo.id == todo_id).first()
    if not db_todo:
        raise HTTPException(status_code=404, detail="未找到该待办事项")
    for key, val in todo.model_dump(exclude_unset=True).items():
        setattr(db_todo, key, val)
    db.commit()
    db.refresh(db_todo)
    return db_todo

@router.delete("/todos/{todo_id}", status_code=200)
def delete_todo(todo_id: int, db: Session = Depends(get_db)):
    db_todo = db.query(models.Todo).filter(models.Todo.id == todo_id).first()
    if not db_todo:
        raise HTTPException(status_code=404, detail="未找到该待办事项")
    db.delete(db_todo)
    db.commit()
    return {"message": "已删除"}
```

```text
# path: requirements.txt
fastapi>=0.110.0
uvicorn>=0.27.0
sqlalchemy>=2.0.0
pydantic>=2.0.0
pytest>=7.4.0
httpx>=0.27.0
pytest-asyncio>=0.21.0
```

```sql
# path: sql/init.sql
CREATE TABLE IF NOT EXISTS todos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT,
    completed BOOLEAN DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```"""

    @staticmethod
    def tester(user_prompt: str):
        return """```python
# path: tests/test_todos.py
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import get_db, engine
from app.models import Base

@pytest.fixture
def client():
    Base.metadata.create_all(bind=engine)
    yield TestClient(app)
    Base.metadata.drop_all(bind=engine)

def test_create_todo(client):
    resp = client.post("/api/todos", json={"title": "测试待办", "description": "一个测试项"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "测试待办"
    assert data["completed"] is False
    assert "id" in data

def test_list_todos(client):
    client.post("/api/todos", json={"title": "事项 1"})
    client.post("/api/todos", json={"title": "事项 2"})
    resp = client.get("/api/todos")
    assert resp.status_code == 200
    assert len(resp.json()) == 2

def test_get_todo(client):
    create = client.post("/api/todos", json={"title": "找到我"}).json()
    resp = client.get(f"/api/todos/{create['id']}")
    assert resp.status_code == 200
    assert resp.json()["title"] == "找到我"

def test_get_todo_not_found(client):
    resp = client.get("/api/todos/999")
    assert resp.status_code == 404

def test_update_todo(client):
    create = client.post("/api/todos", json={"title": "旧标题"}).json()
    resp = client.put(f"/api/todos/{create['id']}", json={"title": "新标题", "completed": True})
    assert resp.status_code == 200
    assert resp.json()["title"] == "新标题"
    assert resp.json()["completed"] is True

def test_delete_todo(client):
    create = client.post("/api/todos", json={"title": "删除我"}).json()
    resp = client.delete(f"/api/todos/{create['id']}")
    assert resp.status_code == 200
    get_resp = client.get(f"/api/todos/{create['id']}")
    assert get_resp.status_code == 404
```

```python
# path: tests/test_requests.http
### 创建待办事项
POST http://localhost:8000/api/todos
Content-Type: application/json

{"title": "买日用品", "description": "牛奶、鸡蛋、面包"}

### 获取所有待办事项
GET http://localhost:8000/api/todos

### 根据 ID 获取待办事项
GET http://localhost:8000/api/todos/1

### 更新待办事项
PUT http://localhost:8000/api/todos/1
Content-Type: application/json

{"completed": true}

### 删除待办事项
DELETE http://localhost:8000/api/todos/1
```

```sql
# path: sql/init.sql
CREATE TABLE IF NOT EXISTS todos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT,
    completed BOOLEAN DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```"""
