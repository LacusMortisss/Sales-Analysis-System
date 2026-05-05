# ============================================================================
# 客户分析核心模块
#
# 这个文件是整个系统的"大脑"，负责：
#   1. 设计分析提示词（prompt）告诉 AI 如何分析客户
#   2. 调用 DeepSeek API 获取分析结果
#   3. 解析 AI 返回的结果，提取出结构化数据
#
# 核心概念——什么是 Prompt（提示词）？
#   提示词就是你告诉 AI "你要扮演什么角色、帮我做什么事、如何做"
#   提示词写得越好，AI 的分析结果就越有用
#   我们这里的 SYSTEM_PROMPT 就是一段精心设计的提示词
# ============================================================================

import json
import re
from .deepseek_client import chat


# ============================================================================
# SYSTEM_PROMPT：系统提示词
# 这段文字会在每次分析时发给 AI，告诉它"你是谁、你要做什么、怎么做"
# ============================================================================

SYSTEM_PROMPT = """你是一位资深的农业销售分析专家，专注于玉米种子行业。你需要对销售与客户之间的对话进行深度分析。

## 文本预处理说明
- 输入的对话文本可能来自语音转录，未必有明确的说话人标注（如"销售：""客户："）
- 如果文本没有标注说话人，请先根据对话内容、语境和语气推断每句话的归属方（销售方 / 客户方），完成对话角色整理
- 如果文本已标注说话人，直接使用即可
- 角色整理完成后再进行后续分析维度

## 分析维度

### 1. 客户需求识别
- 显性需求：客户在对话中明确表达的需求，如特定品种、产量要求、抗病性、价格区间等
- 隐性需求：根据对话上下文推断的潜在需求，如种植规模暗示的机械化需求、气候条件暗示的抗逆需求等

### 2. 购买意向强度
- 综合评估客户购买意向，给出高/中/低三个等级
- 提供1-100的量化分数
- 列出支撑判断的具体依据

### 3. 性格特质（大五人格模型，每项1-10分）
- 开放性(openness)：对新品种、新技术的接受程度
- 尽责性(conscientiousness)：决策谨慎度、细节关注度
- 外向性(extraversion)：沟通主动性、表达意愿
- 宜人性(agreeableness)：合作倾向、信任程度
- 神经质(neuroticism)：焦虑程度、对风险的敏感度

### 4. 客户画像
- 客户类型标签（如：经验型种植户、新手农户、大规模农场主、价格敏感型、品质导向型等）
- 性格特征概述
- 沟通策略建议
- 跟进优先级（高/中/低）

### 5. 营销策略建议
- 推荐沟通方式
- 产品推荐方向
- 关键打动点
- 注意事项

## 输出要求

请严格按以下JSON格式输出，不要包含任何其他内容：

```json
{
  "needs": {
    "explicit": [],
    "implicit": [],
    "summary": ""
  },
  "purchase_intent": {
    "level": "",
    "score": 0,
    "evidence": [],
    "suggestion": ""
  },
  "personality": {
    "openness": 0,
    "conscientiousness": 0,
    "extraversion": 0,
    "agreeableness": 0,
    "neuroticism": 0,
    "summary": ""
  },
  "profile": {
    "type": "",
    "traits": "",
    "communication_style": "",
    "priority": ""
  },
  "marketing": {
    "communication_method": "",
    "product_direction": "",
    "key_points": [],
    "cautions": []
  }
}
```"""


# ============================================================================
# parse_response：解析 AI 返回的结果
#
# AI 的回复是纯文本，但我们需要的是结构化的数据（Python 字典）
# 这个函数负责把文本转换成字典，方便前端展示
# ============================================================================

def parse_response(raw_text: str) -> dict:
    """
    将 AI 返回的文本解析成 Python 字典
    
    为什么要解析？
      AI 返回的是类似这样的文本：
      ```
      好的，这是分析结果：
      {"needs": {"explicit": [...], ...}, ...}
      ```
      我们需要把里面 JSON 部分提取出来变成 Python 能直接用的字典
    
    参数：
        raw_text: AI 返回的原始文本
    
    返回值：
        成功 → 解析后的 Python 字典（包含所有分析结果）
        失败 → {"error": "failed_to_parse_response", "raw": "原始文本"}
    """
    # 第 1 步：去掉首尾的空白字符（空格、换行等）
    cleaned = raw_text.strip()

    # 第 2 步：尝试匹配 Markdown 代码块格式
    # AI 经常会用 ```json ... ``` 把 JSON 包起来
    # 正则表达式解释：
    #   ```          → 三个反引号
    #   (?:json)?    → 可能后面跟着 "json"（非捕获组，意思是如果有就匹配，没有也行）
    #   \s*          → 可能有一些空白字符
    #   ([\s\S]*?)   → 捕获组，匹配任意内容（包括换行），? 表示尽量少匹配
    #   ```          → 结束的三个反引号
    code_block_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if code_block_match:
        # group(1) 是第一个捕获组，即 ``` ``` 之间的内容
        cleaned = code_block_match.group(1).strip()

    # 第 3 步：尝试直接解析为 JSON
    # json.loads() 可以把 JSON 字符串转成 Python 字典/列表
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass  # 解析失败就继续尝试下一种方法

    # 第 4 步：如果上面的方法都失败了，尝试从文本中找出 {...} 花括号包裹的内容
    # 这是最后的兜底策略
    bracket_match = re.search(r"\{[\s\S]*\}", cleaned)
    if bracket_match:
        try:
            return json.loads(bracket_match.group(0))
        except json.JSONDecodeError:
            pass  # 还是失败，下面返回错误

    # 第 5 步：所有方法都失败了，返回错误信息
    return {"error": "failed_to_parse_response", "raw": raw_text}


# ============================================================================
# analyze_customer：核心分析函数
# 这是整个系统最关键的入口函数
# ============================================================================

async def analyze_customer(dialogue_text: str) -> dict:
    """
    分析一段销售对话，返回客户的心理分析结果
    
    工作流程：
        1. 构建消息（系统提示词 + 用户对话文本）
        2. 调用 DeepSeek API 进行分析
        3. 解析 AI 返回的结果
    
    参数：
        dialogue_text: 销售与客户之间的对话文本
                       格式建议：
                       客户：xxxx
                       销售：xxxx
                       客户：xxxx
                       ...
    
    返回值：
        成功 → 包含需求、意向、性格、画像、营销建议的完整字典
        失败 → {"error": "..."}
    """
    # 第 1 步：构建发给 AI 的消息列表
    # messages 是一个列表，包含两条消息：
    #   第 1 条：system 角色 → 告诉 AI 它是谁、该干什么（就是上面写好的 SYSTEM_PROMPT）
    #   第 2 条：user 角色   → 实际要分析的内容
    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        },
        {
            "role": "user",
            "content": f"请分析以下销售与客户的对话：\n\n{dialogue_text}"
        },
    ]

    # 第 2 步：调用 DeepSeek API
    # temperature=0.3 → 让 AI 回答得更稳定、更准确（分析任务不要太多创意）
    # max_tokens=4096 → 允许 AI 最多回复约 2000 个汉字（足够覆盖所有分析维度了）
    raw_response = await chat(messages, temperature=0.3, max_tokens=4096)

    # 第 3 步：解析结果并返回
    return parse_response(raw_response)
