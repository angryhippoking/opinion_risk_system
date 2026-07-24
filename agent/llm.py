"""
LLM 工厂 — 统一创建各种 LLM 实例
支持: OpenAI / DeepSeek / Ollama 本地模型 / OpenAI 兼容端点
"""

import os
import uuid
from typing import Optional, Literal

from langchain_openai import ChatOpenAI
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage

from utils.config import get_settings, LLMProviderConfig

# Ollama 原生 SDK（可选依赖）
try:
    from langchain_ollama import ChatOllama
    _HAS_OLLAMA_SDK = True
except ImportError:
    ChatOllama = None
    _HAS_OLLAMA_SDK = False


# ═══════════════════════════════════════════════════════════
# DeepSeek 兼容修复
# ═══════════════════════════════════════════════════════════

def _patch_tool_call_id():
    """兼容修复：确保 ToolCall.id 有默认值"""
    try:
        from langchain_core.messages.tool import ToolCall
        _original_validate = ToolCall.model_validate

        def _patched_validate(obj, **kwargs):
            if isinstance(obj, dict) and "id" not in obj:
                obj = dict(obj)
                obj["id"] = str(uuid.uuid4())
            return _original_validate(obj, **kwargs)

        ToolCall.model_validate = classmethod(_patched_validate)
    except Exception:
        pass


def _fix_tool_message_ordering(messages: list) -> list:
    """
    DeepSeek API 要求 tool_calls ↔ tool_result 严格紧邻配对
    """
    tool_msgs = {}
    for m in messages:
        if isinstance(m, ToolMessage):
            tool_msgs[m.tool_call_id] = m

    result = []
    for m in messages:
        if isinstance(m, AIMessage) and m.tool_calls:
            ids = {tc["id"] for tc in m.tool_calls}
            matched = [tool_msgs[tid] for tid in ids if tid in tool_msgs]
            if matched:
                result.append(m)
                result.extend(matched)
        elif not isinstance(m, ToolMessage):
            result.append(m)
    return result


class DeepSeekChatOpenAI(ChatOpenAI):
    """ChatOpenAI 子类，自动修复 DeepSeek API 消息顺序"""

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        messages = _fix_tool_message_ordering(list(messages))
        return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        messages = _fix_tool_message_ordering(list(messages))
        return await super()._agenerate(messages, stop=stop, run_manager=run_manager, **kwargs)


# ═══════════════════════════════════════════════════════════
# LLM 工厂
# ═══════════════════════════════════════════════════════════

def create_llm(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    timeout: Optional[int] = None,
    max_retries: Optional[int] = None,
    streaming: bool = False,
    **kwargs,
) -> BaseChatModel:
    """
    创建 LLM 实例。

    参数:
        provider: 提供商名称 (openai / deepseek / ollama / local)，默认从配置读取
        model: 模型名称，默认使用该 provider 的默认模型
        temperature: 温度参数 (0-1)
        max_tokens: 最大输出 token
        timeout: 请求超时（秒）
        max_retries: 失败重试次数
        streaming: 是否启用流式输出
        **kwargs: 传递给 ChatOpenAI 的其他参数

    返回:
        BaseChatModel 实例
    """
    settings = get_settings()
    provider = provider or settings.default_provider
    cfg: LLMProviderConfig = settings.get_provider_config(provider)

    _patch_tool_call_id()

    model_kwargs = {
        "model": model or cfg.model,
        "temperature": temperature if temperature is not None else cfg.temperature,
        "max_tokens": max_tokens or cfg.max_tokens,
        "timeout": timeout or cfg.timeout,
        "max_retries": max_retries or cfg.max_retries,
        "streaming": streaming,
    }

    if cfg.api_key:
        model_kwargs["api_key"] = cfg.api_key
    if cfg.base_url:
        model_kwargs["base_url"] = cfg.base_url

    model_kwargs.update(kwargs)

    # Ollama 本地模型 — 优先使用原生 SDK，否则走 OpenAI 兼容端点
    if provider == "ollama":
        if _HAS_OLLAMA_SDK:
            return ChatOllama(
                model=model_kwargs["model"],
                temperature=model_kwargs["temperature"],
                num_predict=model_kwargs.get("max_tokens"),
                timeout=model_kwargs.get("timeout", 180),
                base_url=model_kwargs.get("base_url", cfg.base_url).replace("/v1", ""),
            )
        else:
            # 回退: Ollama 的 OpenAI 兼容端点
            return DeepSeekChatOpenAI(**model_kwargs)

    # DeepSeek / 本地 OpenAI 兼容端点
    if provider in ("deepseek", "local"):
        return DeepSeekChatOpenAI(**model_kwargs)

    return ChatOpenAI(**model_kwargs)


def create_llm_from_config(cfg: LLMProviderConfig, **kwargs) -> BaseChatModel:
    """从 LLMProviderConfig 直接创建 LLM"""
    _patch_tool_call_id()

    model_kwargs = {
        "model": cfg.model,
        "temperature": kwargs.pop("temperature", cfg.temperature),
        "max_tokens": kwargs.pop("max_tokens", cfg.max_tokens),
        "timeout": kwargs.pop("timeout", cfg.timeout),
        "max_retries": kwargs.pop("max_retries", cfg.max_retries),
    }

    if cfg.api_key:
        model_kwargs["api_key"] = cfg.api_key
    if cfg.base_url:
        model_kwargs["base_url"] = cfg.base_url

    model_kwargs.update(kwargs)
    return DeepSeekChatOpenAI(**model_kwargs)


# ═══════════════════════════════════════════════════════════
# 快捷方法
# ═══════════════════════════════════════════════════════════

def get_default_llm(streaming: bool = False) -> BaseChatModel:
    """获取默认 LLM"""
    return create_llm(streaming=streaming)


def get_fast_llm(streaming: bool = False) -> BaseChatModel:
    """获取快速/廉价 LLM（temperature=0, 用于简单任务）"""
    return create_llm(temperature=0, streaming=streaming)


def get_creative_llm(streaming: bool = False) -> BaseChatModel:
    """获取高创意 LLM（temperature=0.8）"""
    return create_llm(temperature=0.8, streaming=streaming)
