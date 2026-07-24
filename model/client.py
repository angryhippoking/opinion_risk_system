"""Ollama REST API 客户端 — 管理本地 Ollama 模型
==============================================

提供:
  - 列出已安装模型
  - 拉取新模型（带进度）
  - 删除模型
  - 模型信息查询
  - 直接对话接口
  - 服务健康检查

依赖: Ollama 服务需已在本地运行（默认 http://localhost:11434）
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import Optional

import requests


# ═══════════════════════════════════════════════════════════
# 工具函数
# ═══════════════════════════════════════════════════════════

def check_ollama(base_url: str = "http://localhost:11434") -> bool:
    """检查 Ollama 服务是否可用"""
    try:
        resp = requests.get(f"{base_url}/api/tags", timeout=5)
        return resp.status_code == 200
    except Exception:
        return False


def list_models(base_url: str = "http://localhost:11434") -> list[dict]:
    """列出本地已安装的所有 Ollama 模型"""
    try:
        resp = requests.get(f"{base_url}/api/tags", timeout=10)
        resp.raise_for_status()
        return resp.json().get("models", [])
    except Exception as e:
        print(f"⚠️ 无法获取模型列表: {e}")
        return []


def pull_model(model_name: str, base_url: str = "http://localhost:11434") -> bool:
    """拉取 Ollama 模型（命令行，带进度条）"""
    print(f"⬇️  正在拉取模型: {model_name}")
    try:
        result = subprocess.run(
            ["ollama", "pull", model_name],
            check=True,
            stdout=sys.stdout,
            stderr=sys.stderr,
        )
        print(f"✅ 模型 {model_name} 拉取完成")
        return result.returncode == 0
    except subprocess.CalledProcessError as e:
        print(f"❌ 拉取失败: {e}")
        return False
    except FileNotFoundError:
        print("❌ 未找到 ollama 命令，请先安装 Ollama: https://ollama.com")
        return False


# ═══════════════════════════════════════════════════════════
# Ollama 客户端
# ═══════════════════════════════════════════════════════════

class OllamaClient:
    """
    Ollama REST API 客户端。

    使用示例:
        client = OllamaClient()
        client.list()                        # 列出模型
        client.pull("qwen2.5:7b")            # 拉取模型
        client.chat("qwen2.5:7b", "你好")     # 直接对话
    """

    def __init__(self, base_url: Optional[str] = None):
        self.base_url = base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self._session = requests.Session()

    # ── 模型管理 ──────────────────────────────────────────

    def list(self) -> list[dict]:
        """列出本地已安装模型"""
        return list_models(self.base_url)

    def list_names(self) -> list[str]:
        """列出模型名称"""
        return [m.get("name", "unknown") for m in self.list()]

    def pull(self, model_name: str) -> bool:
        """
        拉取模型（HTTP 流式，带进度）。

        返回: 是否成功
        """
        print(f"⬇️  正在拉取模型: {model_name}")
        try:
            resp = self._session.post(
                f"{self.base_url}/api/pull",
                json={"name": model_name},
                stream=True,
                timeout=600,  # 大模型可能很久
            )
            resp.raise_for_status()
            for line in resp.iter_lines(decode_unicode=True):
                if line:
                    try:
                        data = json.loads(line)
                        status = data.get("status", "")
                        if "digest" in data:
                            pct = data.get("completed", 0) / data.get("total", 1) * 100
                            print(f"\r  下载中... {pct:.0f}%", end="", flush=True)
                        elif status:
                            print(f"\r  {status:<40}", end="", flush=True)
                    except json.JSONDecodeError:
                        pass
            print(f"\n✅ 模型 {model_name} 拉取完成")
            return True
        except Exception as e:
            print(f"\n❌ 拉取失败: {e}")
            return False

    def delete(self, model_name: str) -> bool:
        """删除模型"""
        try:
            resp = self._session.delete(
                f"{self.base_url}/api/delete",
                json={"name": model_name},
                timeout=30,
            )
            resp.raise_for_status()
            print(f"🗑️  已删除模型: {model_name}")
            return True
        except Exception as e:
            print(f"❌ 删除失败: {e}")
            return False

    def info(self, model_name: str) -> dict:
        """获取模型详细信息"""
        try:
            resp = self._session.post(
                f"{self.base_url}/api/show",
                json={"name": model_name},
                timeout=10,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            print(f"❌ 获取模型信息失败: {e}")
            return {}

    def check(self) -> bool:
        """检查 Ollama 服务是否运行"""
        return check_ollama(self.base_url)

    # ── 对话接口 ──────────────────────────────────────────

    def chat(
        self,
        model: str,
        prompt: str,
        system: Optional[str] = None,
        temperature: float = 0.7,
        stream: bool = False,
    ) -> str:
        """
        使用指定模型对话（直接调用 Ollama API，不走 LangChain）。

        参数:
            model: 模型名（如 qwen2.5:7b）
            prompt: 用户提示
            system: 系统提示词
            temperature: 温度
            stream: 是否流式输出

        返回: 模型回复文本
        """
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": stream,
            "options": {"temperature": temperature},
        }
        if system:
            payload["system"] = system

        try:
            resp = self._session.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=120,
            )

            if stream:
                # 流式响应 => 逐行拼接
                resp.raise_for_status()
                text_parts = []
                for line in resp.iter_lines(decode_unicode=True):
                    if line:
                        try:
                            chunk = json.loads(line)
                            text_parts.append(chunk.get("response", ""))
                            if chunk.get("done", False):
                                break
                        except json.JSONDecodeError:
                            pass
                return "".join(text_parts)
            else:
                resp.raise_for_status()
                return resp.json().get("response", "")

        except Exception as e:
            return f"❌ Ollama 对话出错: {e}"

    def chat_stream(self, model: str, prompt: str, **kwargs):
        """
        流式对话生成器。

        使用方式:
            for token in client.chat_stream("qwen2.5:7b", "你好"):
                print(token, end="", flush=True)
        """
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": True,
            "options": {"temperature": kwargs.get("temperature", 0.7)},
        }
        if "system" in kwargs:
            payload["system"] = kwargs["system"]

        try:
            resp = self._session.post(
                f"{self.base_url}/api/generate",
                json=payload,
                stream=True,
                timeout=120,
            )
            resp.raise_for_status()
            for line in resp.iter_lines(decode_unicode=True):
                if line:
                    try:
                        chunk = json.loads(line)
                        yield chunk.get("response", "")
                        if chunk.get("done", False):
                            break
                    except json.JSONDecodeError:
                        pass
        except Exception as e:
            yield f"❌ 错误: {e}"


# ═══════════════════════════════════════════════════════════
# 命令行入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Ollama 模型管理工具")
    parser.add_argument("action", nargs="?", default="list",
                       choices=["list", "pull", "delete", "info", "chat", "check"])
    parser.add_argument("--model", "-m", type=str, help="模型名称")
    parser.add_argument("--prompt", "-p", type=str, help="对话提示词")
    args = parser.parse_args()

    client = OllamaClient()

    if args.action == "list":
        models = client.list()
        if not models:
            print("📭 本地无 Ollama 模型，请先拉取")
            print("  示例: python -m model.client pull -m qwen2.5:7b")
        else:
            print(f"📦 本地模型 ({len(models)} 个):")
            for m in models:
                name = m.get("name", "?")
                size = m.get("size", 0) / 1e9
                mod = m.get("modified_at", "")[:10]
                print(f"  🧠 {name:<30} {size:.1f} GB  {mod}")

    elif args.action == "pull":
        if not args.model:
            print("❌ 请指定模型名: --model qwen2.5:7b")
        else:
            client.pull(args.model)

    elif args.action == "delete":
        if not args.model:
            print("❌ 请指定模型名: --model qwen2.5:7b")
        else:
            client.delete(args.model)

    elif args.action == "info":
        if not args.model:
            print("❌ 请指定模型名: --model qwen2.5:7b")
        else:
            info = client.info(args.model)
            for k, v in info.items():
                print(f"  {k}: {v}")

    elif args.action == "chat":
        if not args.model or not args.prompt:
            print("❌ 请指定: --model qwen2.5:7b --prompt '你好'")
        else:
            reply = client.chat(args.model, args.prompt)
            print(reply)

    elif args.action == "check":
        if client.check():
            print("✅ Ollama 服务运行中")
        else:
            print("❌ Ollama 服务未运行")
