"""
Ollama 本地模型管理 — 拉取、列表、信息查询、对话
==================================================

使用方式:
    from model import OllamaClient, list_models, pull_model

    client = OllamaClient()
    models = client.list()
    client.pull("qwen2.5:7b")
    reply = client.chat("qwen2.5:7b", "你好")
"""

from .client import OllamaClient, list_models, pull_model, check_ollama

__all__ = ["OllamaClient", "list_models", "pull_model", "check_ollama"]
