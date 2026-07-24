"""
Embedding 工厂 — 为 ChromaDB / 知识库提供文本向量化
==============================================

支持两种方式（按优先级）：
  1. HuggingFace sentence-transformers（免费，本地运行，推荐）
  2. 简单词袋回退（零依赖，精度较低）

使用方式:
    from model.embeddings import create_embedding

    emb = create_embedding()
    vec = emb.embed_query("你好世界")
    vecs = emb.embed_documents(["文本1", "文本2"])
"""

import logging
import os
from pathlib import Path
from typing import Optional

logger = logging.getLogger("model.embeddings")


# ═══════════════════════════════════════════════════════════
# 统一 Embedding 接口
# ═══════════════════════════════════════════════════════════

try:
    from langchain_core.embeddings import Embeddings as _EmbeddingsBase
except ImportError:
    _EmbeddingsBase = object


class _SimpleEmbedding(_EmbeddingsBase):
    """
    零依赖的简单词袋 Embedding（回退方案）。
    基于字符 n-gram 频率的低维向量，精度有限但无需安装任何包。
    """

    def __init__(self, dim: int = 128):
        self.dim = dim
        logger.info("使用 SimpleEmbedding（零依赖回退方案，精度有限）")

    def _hash_features(self, text: str) -> list[float]:
        """将文本映射到 dim 维向量"""
        vec = [0.0] * self.dim
        text = text.lower()
        # unigram & bigram 哈希
        for i in range(len(text)):
            idx = hash(text[i]) % self.dim
            vec[idx] += 1.0
            if i + 1 < len(text):
                bigram = text[i:i + 2]
                idx2 = hash(bigram) % self.dim
                vec[idx2] += 0.5
        # L2 归一化
        norm = sum(v * v for v in vec) ** 0.5
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec

    def embed_query(self, text: str) -> list[float]:
        return self._hash_features(text)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._hash_features(t) for t in texts]


class _HuggingFaceEmbedding(_EmbeddingsBase):
    """HuggingFace sentence-transformers embedding"""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2", local_path: Optional[str] = None):
        """
        参数:
            model_name: HuggingFace 模型名称（联网下载用）
            local_path: 本地模型路径（优先使用，离线可用）
        """
        self.model_name = model_name
        from sentence_transformers import SentenceTransformer

        # 优先加载本地模型
        if local_path and os.path.isdir(local_path):
            logger.info(f"加载本地模型: {local_path}")
            self._model = SentenceTransformer(local_path)
            logger.info("本地模型加载完成")
        else:
            logger.info(f"加载 HuggingFace 模型: {model_name}")
            self._model = SentenceTransformer(model_name)
            logger.info("HuggingFace 模型加载完成")

    def embed_query(self, text: str) -> list[float]:
        return self._model.encode(text).tolist()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._model.encode(texts).tolist()


# ═══════════════════════════════════════════════════════════
# 工厂函数
# ═══════════════════════════════════════════════════════════

def create_embedding(prefer: Optional[str] = None):
    """
    创建 Embedding 实例。

    参数:
        prefer: 优先使用的类型
            - "huggingface": 优先 HuggingFace（先试本地路径 data/models/）
            - "simple": 使用简单回退
            - "auto": 自动选择（有本地模型用 HuggingFace，否则 Simple）
            - None: 默认使用 SimpleEmbedding（零依赖）

    返回:
        具有 embed_query() 和 embed_documents() 方法的对象
    """
    if prefer == "huggingface":
        # 优先从项目 data/models/ 加载本地模型，找不到则联网下载
        local_model_dir = Path(__file__).resolve().parent.parent / "data" / "models" / "all-MiniLM-L6-v2"
        if local_model_dir.is_dir():
            logger.info(f"使用本地模型: {local_model_dir}")
            return _HuggingFaceEmbedding(model_name="all-MiniLM-L6-v2", local_path=str(local_model_dir))
        return _HuggingFaceEmbedding(model_name="all-MiniLM-L6-v2")

    if prefer == "simple":
        return _SimpleEmbedding()

    if prefer == "auto":
        # 自动选择：本地有模型 → HuggingFace，否则 Simple
        local_model_dir = Path(__file__).resolve().parent.parent / "data" / "models" / "all-MiniLM-L6-v2"
        if local_model_dir.is_dir():
            logger.info("auto 模式：发现本地模型，使用 HuggingFace")
            return _HuggingFaceEmbedding(model_name="all-MiniLM-L6-v2", local_path=str(local_model_dir))
        logger.info("auto 模式：无本地模型，使用 SimpleEmbedding")
        return _SimpleEmbedding()

    # 自动选择: simple（零依赖+无网络） > HuggingFace（需下载模型）
    # 说明：SimpleEmbedding 基于字符 n-gram 哈希，无网络、无依赖
    #       HuggingFace 精度更高但需下载约 80MB 模型且受网络限制
    logger.info("默认使用 SimpleEmbedding（零依赖，无需网络），如需更高精度请指定 prefer='huggingface'")
    return _SimpleEmbedding()
