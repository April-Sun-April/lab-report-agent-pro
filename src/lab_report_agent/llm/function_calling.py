"""LLM 函数调用（function-calling）封装
此模块提供一个轻量客户端 FunctionCallingClient：
封装 OpenAI Chat Completions 的 function-calling 接口。
解析模型返回的 tool_calls 并将其标准化为 ToolCall 对象。
提供重试策略以提高网络与模型调用的鲁棒性（使用 tenacity）。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from lab_report_agent.config import settings


@dataclass(slots=True)
class ToolCall:
    """表示模型要求调用的一个工具（函数）。

    字段：
    id：模型生成的该工具调用的唯一 ID（用于对话追踪）。
    name：工具名（与 registry 中注册的工具对应）。
    arguments：调用参数（JSON 反序列化后的 dict）。
    """

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(slots=True)
class LLMResponse:
    """封装模型回复的内容与解析出的工具调用列表。"""

    content: str
    tool_calls: list[ToolCall]


class FunctionCallingClient:
    """用于与 OpenAI 模型交互并解析工具调用的封装客户端。

    注意：构造时会检查 OPENAI_API_KEY 是否存在，否则抛出错误以避免隐式失败。
    """

    def __init__(self) -> None:
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required to run the LLM orchestration loop.")
        client_kwargs: dict[str, Any] = {"api_key": settings.openai_api_key}
        if settings.openai_base_url:
            client_kwargs["base_url"] = settings.openai_base_url
        self.client = OpenAI(**client_kwargs)
        self.model = settings.openai_model

    @retry(wait=wait_exponential(multiplier=1, min=1, max=12), stop=stop_after_attempt(3))
    def create(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMResponse:
        """发送对话消息给模型并返回解析后的结果。
        输入：
        messages：标准的 OpenAI 聊天消息列表（system/user/assistant/tool）
        tools：从 ToolRegistry.list_openai_tools() 获取的函数 schema 列表
        输出：
        一个 LLMResponse，其中 tool_calls 为模型要求的函数调用列表。
        """
        completion = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            tools=tools,  # type: ignore[call-overload]
            tool_choice="auto",
            temperature=0.2,
        )
        msg = completion.choices[0].message

        text = msg.content or ""
        parsed_calls: list[ToolCall] = []
        for call in msg.tool_calls or []:
            args = json.loads(call.function.arguments or "{}")
            parsed_calls.append(
                ToolCall(
                    id=call.id,
                    name=call.function.name,
                    arguments=args,
                )
            )

        return LLMResponse(content=text, tool_calls=parsed_calls)
