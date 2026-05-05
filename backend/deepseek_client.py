# ============================================================================
# DeepSeek API 客户端模块
# 
# 这个文件负责与 DeepSeek 大模型进行通信
# 你需要了解的背景知识：
#   - DeepSeek 是一家 AI 公司，提供了和 OpenAI 兼容的 API 接口
#   - 我们使用 openai 这个 Python 库来调用 DeepSeek 的 API（两家接口兼容）
#   - Async（异步）意味着程序在等待 AI 回复时不会卡死，可以同时处理其他事
# ============================================================================

import os
from openai import AsyncOpenAI


def _get_client() -> AsyncOpenAI:
    """
    获取 DeepSeek API 客户端实例
    
    每次调用 chat 函数时都会新建一个客户端，
    这样当 .env 文件更新了 API Key 后无需重启服务就能生效
    """
    # os.getenv("DEEPSEEK_API_KEY") 会从系统环境变量中读取你的 API 密钥
    # 这个密钥在 .env 文件中定义，启动时由 main.py 加载到环境变量
    # 如果没配置，第二个参数 "" 是默认值（空字符串）
    return AsyncOpenAI(
        api_key=os.getenv("DEEPSEEK_API_KEY", ""),
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        timeout=60.0,  # 等待 AI 回复的超时时间（秒），超过 60 秒没回复就报错
    )


async def chat(
    messages: list[dict],
    temperature: float = 0.7,
    max_tokens: int = 8192,
) -> str:
    """
    向 DeepSeek 发送消息并获取 AI 的回复
    
    参数说明：
        messages: 消息列表，每条消息是一个字典，包含 role（角色）和 content（内容）
                  例如 [{"role": "system", "content": "你是一个专家"},
                         {"role": "user",   "content": "帮我分析..."}]
        temperature: 创造力参数，范围 0~2
                     0 = 回答最保守/确定（适合需要精确结果的场景）
                     1 = 回答最有创意（适合需要灵感的场景）
                     0.3 = 我们的默认值，分析类任务需要相对准确的输出
        max_tokens: AI 回复的最大长度（token 数）
                    1 个中文字约等于 2 个 token
                    8192 大约等于 4000 个汉字
    
    返回值：
        AI 回复的纯文本内容
    """
    # 第 1 步：获取 API 客户端
    client = _get_client()

    # 第 2 步：调用 API，向 DeepSeek 发送请求
    # chat.completions.create 是 OpenAI 兼容接口的核心方法
    response = await client.chat.completions.create(
        model="deepseek-v4-flash",  # 使用 DeepSeek V4 Flash 模型（速度快、性价比高）
        messages=messages,           # 发送的消息内容
        temperature=temperature,     # 创造力控制
        max_tokens=max_tokens,       # 最大回复长度
    )

    # 第 3 步：从返回结果中提取 AI 的回复文字
    # response.choices 是一个列表，通常取第一个（第 0 个）
    # message.content 就是 AI 回复的文本
    # or "" 是一个兜底：万一 AI 没回复内容，返回空字符串而不是 None
    return response.choices[0].message.content or ""


async def chat_stream(
    messages: list[dict],
    temperature: float = 0.7,
    max_tokens: int = 8192,
):
    """
    流式版本：逐 token 返回 AI 的回复

    与 chat() 的区别：
      chat() 等待完整回复后一次返回
      chat_stream() 边生成边返回，适合实时展示思考过程

    返回值：
      异步生成器，逐个 yield token 文本块
    """
    client = _get_client()
    response = await client.chat.completions.create(
        model="deepseek-v4-flash",
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
        stream=True,
    )
    async for chunk in response:
        delta = chunk.choices[0].delta if chunk.choices else None
        if delta and delta.content:
            yield delta.content
