"""
统一配置管理 — 从环境变量 / .env 文件读取所有配置
"""

import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional

from dotenv import load_dotenv

# 自动加载 .env
_env_file = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_env_file)


@dataclass
class LLMProviderConfig:
    """单个 LLM 提供商的配置"""
    api_key: str = ""
    base_url: str = ""
    model: str = ""
    temperature: float = 0.3
    max_tokens: int = 8000
    timeout: int = 120
    max_retries: int = 2


@dataclass
class Settings:
    """全局配置"""
    # ── 项目路径 ──
    project_root: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent)
    data_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "data")
    output_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "outputs")
    log_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "logs")

    # ── 默认 Provider (deepseek = API 调用) ──
    default_provider: str = "deepseek"

    # ── Provider 配置 ──
    openai: LLMProviderConfig = field(default_factory=LLMProviderConfig)
    deepseek: LLMProviderConfig = field(default_factory=LLMProviderConfig)
    ollama: LLMProviderConfig = field(default_factory=LLMProviderConfig)
    local: LLMProviderConfig = field(default_factory=LLMProviderConfig)  # 兼容旧名

    # ── Agent 默认参数 ──
    default_temperature: float = 0.3
    default_max_tokens: int = 8000
    default_timeout: int = 120
    default_max_retries: int = 2
    default_recursion_limit: int = 25

    # ── 日志 ──
    log_level: str = "INFO"

    @classmethod
    def from_env(cls) -> "Settings":
        """从环境变量构建 Settings"""
        s = cls()

        # Provider
        s.default_provider = os.getenv("DEFAULT_PROVIDER", "deepseek")

        # OpenAI
        s.openai = LLMProviderConfig(
            api_key=os.getenv("OPENAI_API_KEY", ""),
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
            model=os.getenv("OPENAI_MODEL", "gpt-4o"),
        )

        # DeepSeek
        s.deepseek = LLMProviderConfig(
            api_key=os.getenv("DEEPSEEK_API_KEY", ""),
            base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
        )

        # Ollama (本地模型)
        s.ollama = LLMProviderConfig(
            api_key=os.getenv("OLLAMA_API_KEY", "ollama"),
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
            model=os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
            temperature=float(os.getenv("OLLAMA_TEMPERATURE", "0.7")),
            max_tokens=int(os.getenv("OLLAMA_MAX_TOKENS", "4096")),
            timeout=int(os.getenv("OLLAMA_TIMEOUT", "180")),
            max_retries=int(os.getenv("OLLAMA_MAX_RETRIES", "1")),
        )

        # Local (兼容旧配置)
        s.local = LLMProviderConfig(
            api_key=os.getenv("LOCAL_API_KEY", s.ollama.api_key),
            base_url=os.getenv("LOCAL_BASE_URL", s.ollama.base_url),
            model=os.getenv("LOCAL_MODEL", s.ollama.model),
        )

        # Agent 默认参数
        s.default_temperature = float(os.getenv("DEFAULT_TEMPERATURE", "0.3"))
        s.default_max_tokens = int(os.getenv("DEFAULT_MAX_TOKENS", "8000"))
        s.default_timeout = int(os.getenv("DEFAULT_TIMEOUT", "120"))
        s.default_max_retries = int(os.getenv("DEFAULT_MAX_RETRIES", "2"))
        s.default_recursion_limit = int(os.getenv("DEFAULT_RECURSION_LIMIT", "25"))

        # 日志
        s.log_level = os.getenv("LOG_LEVEL", "INFO")

        # 确保目录存在
        for d in [s.data_dir, s.output_dir, s.log_dir]:
            d.mkdir(parents=True, exist_ok=True)

        return s

    def get_provider_config(self, provider: Optional[str] = None) -> LLMProviderConfig:
        """获取指定 provider 的配置"""
        name = provider or self.default_provider
        config = getattr(self, name, None)
        if config is None:
            raise ValueError(f"未知的 Provider: {name}，可选: openai, deepseek, ollama, local")
        return config


# 全局单例
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """获取全局 Settings（单例）"""
    global _settings
    if _settings is None:
        _settings = Settings.from_env()
    return _settings
