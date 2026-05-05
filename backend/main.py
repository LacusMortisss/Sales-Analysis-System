# ============================================================================
# FastAPI 应用主入口
#
# FastAPI 是什么？
#   FastAPI 是一个现代化的 Python Web 框架，用来快速构建 API 接口
#   "API 接口" 就是前端网页和后端程序之间沟通的桥梁
#   前端（网页）← 通过 HTTP 请求 → API 接口 → 后端（Python 程序）
#
# 启动命令（在项目根目录 d:\gongju\gongju2 下执行）：
#   E:\anaconda\envs\lianxi\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
# 启动后浏览器打开 http://localhost:8000 即可使用
#
# 项目结构：
#   d:\gongju\gongju2\
#   ├── .env                    # 环境变量配置文件（API Key 等敏感信息放这里）
#   ├── requirements.txt        # Python 依赖包列表
#   ├── backend/                # 后端代码目录
#   │   ├── __init__.py         # 包初始化文件（空文件，让 Python 知道这是一个包）
#   │   ├── main.py             # 本文件：FastAPI 入口，定义 API 接口
#   │   ├── deepseek_client.py  # DeepSeek API 客户端封装
#   │   └── analyzer.py         # 客户分析核心逻辑
#   └── frontend/               # 前端代码目录
#       └── index.html          # 前端页面（HTML + CSS + JavaScript）
# ============================================================================

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, field_validator
from dotenv import load_dotenv

# ⚠️ 注意：load_dotenv 必须放在 import analyzer 之前！
# 原因是 analyzer 会导入 deepseek_client，而 deepseek_client 需要读取环境变量
# 如果 .env 还没加载就去读环境变量，会读到空值，导致"API Key 未配置"的错误
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=True)

from .analyzer import analyze_customer, SYSTEM_PROMPT
from .deepseek_client import chat_stream
import json

# 创建 FastAPI 应用实例
# 整个 Web 服务就是从这个 app 对象开始的
app = FastAPI()

# ============================================================================
# CORS 中间件配置
#
# CORS（跨域资源共享）是什么？
#   浏览器出于安全考虑，默认不允许一个域名下的网页请求另一个域名的 API
#   我们前后端都在 localhost，本不需要 CORS，但为了灵活性和开发方便
#   这里配置为允许所有来源访问
# ============================================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # 允许所有域名访问（开发阶段方便，生产环境建议限制）
    allow_credentials=True,       # 允许携带认证信息（如 Cookie）
    allow_methods=["*"],          # 允许所有 HTTP 方法（GET、POST、PUT、DELETE 等）
    allow_headers=["*"],          # 允许所有请求头
)

# 配置前端静态文件目录的路径
frontend_dir = os.path.join(os.path.dirname(__file__), "..", "frontend")

# 挂载静态文件服务
# 当你访问 http://localhost:8000/static/xxx 时
# 实际上访问的是 frontend 目录下的 xxx 文件
app.mount("/static", StaticFiles(directory=frontend_dir), name="static")


# ============================================================================
# 数据模型定义
#
# Pydantic BaseModel 是什么？
#   Pydantic 可以用来定义"数据的形状"——比如一个请求体里应该有哪些字段，
#   每个字段是什么类型，有什么限制条件。FastAPI 会自动根据定义做校验。
# ============================================================================

class AnalyzeRequest(BaseModel):
    """
    分析请求的数据模型
    
    前端发来 POST 请求时，请求体的格式必须符合这个模型：
    {
        "text": "客户：... 销售：..."
    }
    """
    # text 字段：字符串类型，代表用户输入的对话文本
    text: str

    # @field_validator 是 Pydantic 的"字段校验器"
    # 它会在 FastAPI 接收到数据后、进入业务逻辑之前自动执行校验
    # 如果校验不通过，FastAPI 会自动返回 422 错误，无需手动处理
    @field_validator("text")
    @classmethod
    def validate_text(cls, v: str) -> str:
        """
        校验输入的文本是否合法
        
        校验规则：
            1. 不能为空
            2. 不能太短（至少 20 个字，太短无法分析）
            3. 不限制最大长度（DeepSeek V4 支持 100 万 token 上下文）
        
        参数：
            v: 用户提交的文本
        返回：
            去掉首尾空格后的文本
        """
        v = v.strip()  # 先去掉首尾的空格和换行

        if not v:  # 如果去掉空格后是空字符串
            raise ValueError("请输入对话内容")

        if len(v) < 20:  # 太短的文本无法有效分析
            raise ValueError("对话内容过短，至少20字以上才能有效分析")

        # 注意：这里故意不加字数上限
        # DeepSeek V4 的上下文窗口是 100 万 token（约 75 万汉字），完全够用
        # 如果真的超出模型能力，API 自己会返回错误，我们会在下面 catch 住

        return v


# ============================================================================
# 路由定义（API 接口）
#
# 路由 = URL 路径 + HTTP 方法，决定了"访问什么地址做什么事"
# @app.xxx 是 FastAPI 的"装饰器"，用来把一个 Python 函数注册为 API 接口
# ============================================================================

@app.get("/")
async def root():
    """
    访问首页（http://localhost:8000/）时，返回前端页面
    
    FileResponse 是 FastAPI 提供的文件响应类型，
    会读取 frontend/index.html 的内容并返回给浏览器
    """
    return FileResponse(os.path.join(frontend_dir, "index.html"))


@app.get("/api/health")
async def health_check():
    """
    健康检查接口（http://localhost:8000/api/health）
    
    用途：检查服务器是否正常运行
    返回：{"status": "ok"}
    
    GET 请求可以直接在浏览器地址栏访问，方便快速验证
    """
    return {"status": "ok"}


@app.post("/api/analyze")
async def analyze(request: AnalyzeRequest):
    """
    客户分析接口（POST http://localhost:8000/api/analyze）
    
    这是整个系统最核心的接口！
    前端把用户输入的对话文本发过来，
    后端调用 DeepSeek API 分析后返回结构化的分析结果。
    
    请求体格式（JSON）：
        {"text": "客户：你好... 销售：你好..."}
    
    返回格式（JSON）：
        {
            "needs": {...},           # 客户需求分析
            "purchase_intent": {...}, # 购买意向分析
            "personality": {...},     # 性格特质分析
            "profile": {...},         # 客户画像
            "marketing": {...}        # 营销策略建议
        }
    """
    # 第 1 步：检查 API Key 是否已配置
    # 如果没有配置真实 key，直接返回 503 错误，避免程序卡死
    api_key = os.getenv("DEEPSEEK_API_KEY", "")

    # 检查三种无效情况：
    #   1. api_key 为空字符串（没配置）
    #   2. api_key 等于占位符 "your_deepseek_api_key_here"（忘记替换了）
    if not api_key or api_key == "your_deepseek_api_key_here":
        # HTTPException 会立即中断请求处理，返回指定的状态码和错误信息
        # 503 = Service Unavailable（服务不可用）
        raise HTTPException(
            status_code=503,
            detail="DeepSeek API Key 未配置，请在 .env 文件中设置真实的 DEEPSEEK_API_KEY"
        )

    # 第 2 步：调用分析模块
    try:
        # analyze_customer 是异步函数，所以用 await 调用
        # 它会调用 DeepSeek API 并返回完整分析结果
        result = await analyze_customer(request.text)

        # 如果解析失败，result 中会有 "error" 字段
        # 例如：{"error": "failed_to_parse_response", "raw": "..."}
        if "error" in result:
            raise HTTPException(
                status_code=500,
                detail="分析结果解析失败，请稍后重试"
            )

        # 一切正常，返回分析结果给前端
        return result

    # 第 3 步：错误处理
    except HTTPException:
        # 如果是我们主动抛出的 HTTPException（上面的 503 或 500）
        # 直接向上抛出，不要重复包装
        raise
    except Exception as e:
        # 捕获所有其他未知异常（如网络问题、API 超时等）
        # 500 = Internal Server Error（服务器内部错误）
        # detail 字段会告诉前端具体出了什么问题
        raise HTTPException(
            status_code=500,
            detail=f"分析服务异常：{str(e)}"
        )


@app.get("/api/analyze/stream")
async def analyze_stream(text: str = Query(..., min_length=1, description="要分析的对话文本")):
    """
    流式分析接口 (SSE) — GET /api/analyze/stream?text=...

    与 /api/analyze 的区别：
      该端点将 LLM 输出以 Server-Sent Events 流式推送，
      前端可以实时展示 AI 的思考过程。

    事件格式：
      data: {"token":"..."}   — 模型输出的每个文本块
      data: [DONE]             — 流结束标记
      data: {"error":"..."}    — 错误信息
    """
    api_key = os.getenv("DEEPSEEK_API_KEY", "")
    if not api_key or api_key == "your_deepseek_api_key_here":
        async def error_stream():
            yield f"data: {json.dumps({'error': 'DeepSeek API Key 未配置，请在 .env 文件中设置真实的 DEEPSEEK_API_KEY'})}\n\n"
        return StreamingResponse(
            error_stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
        )

    text = text.strip()
    if len(text) < 20:
        async def error_stream():
            yield f"data: {json.dumps({'error': '对话内容过短，至少20字以上才能有效分析'})}\n\n"
        return StreamingResponse(
            error_stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
        )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"请分析以下销售与客户的对话：\n\n{text}"},
    ]

    async def sse_stream():
        try:
            async for token in chat_stream(messages, temperature=0.3, max_tokens=4096):
                yield f"data: {json.dumps({'token': token})}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(
        sse_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )
