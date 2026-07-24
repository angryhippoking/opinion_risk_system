"""
舆情知识库 — 基于 ChromaDB 的持久化向量存储
========================================

管理 data/chroma/ 目录下的持久化向量数据库，为 AnalyzerAgent
提供历史相似案例检索能力。

使用方式:
    from model.knowledge_base import KnowledgeBase

    kb = KnowledgeBase()
    kb.initialize()                              # 初始化（空则自动加载样本）
    results = kb.search_similar("污染问题严重")   # 检索相似案例
    kb.add_case(text="...", metadata={...})       # 添加新案例
"""

import json
import logging
import os
from pathlib import Path
from typing import Optional

logger = logging.getLogger("model.knowledge_base")

# 项目根目录 / data 路径
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CHROMA_DIR = DATA_DIR / "chroma"
SAMPLES_DIR = DATA_DIR / "samples"
SAMPLE_CASES_FILE = SAMPLES_DIR / "historical_cases.json"


class KnowledgeBase:
    """
    舆情知识库 — 管理和检索历史相似案例。

    使用 ChromaDB 持久化存储，第一次调用 initialize() 时会
    自动加载 samples/historical_cases.json 中的样本数据。
    """

    def __init__(self, persist_dir: Optional[str] = None):
        """
        参数:
            persist_dir: ChromaDB 持久化目录，默认 data/chroma/
        """
        self.persist_dir = Path(persist_dir) if persist_dir else CHROMA_DIR
        self.store = None
        self._available = False
        self._initialized = False

    # ── 初始化 ──────────────────────────────────────────────

    def initialize(self, force_reload: bool = False):
        """
        初始化知识库。

        如果 ChromaDB 目录为空（首次使用），自动加载样本案例。
        如果已有数据，直接加载。

        参数:
            force_reload: 强制重新加载样本案例（清空现有数据）
        """
        if self._initialized and not force_reload:
            return

        # 确保目录存在
        self.persist_dir.mkdir(parents=True, exist_ok=True)

        # 初始化 ChromaDB
        embedding = self._create_embedding()
        self.store = self._init_chroma(embedding)

        if self.store is None:
            logger.warning("ChromaDB 初始化失败，知识库不可用")
            self._available = False
            self._initialized = True
            return

        self._available = True

        # 检查是否为空，空则加载样本
        if force_reload or self._is_empty():
            logger.info("知识库为空，加载样本案例...")
            count = self._load_sample_cases(clear_first=force_reload)
            logger.info(f"已加载 {count} 条样本案例")

        self._initialized = True

    def _create_embedding(self):
        """创建 Embedding 实例"""
        from model.embeddings import create_embedding
        return create_embedding(prefer="auto")

    def _init_chroma(self, embedding):
        """初始化 ChromaDB 持久化存储"""
        try:
            from langchain_chroma import Chroma

            # 先尝试连接已有 collection
            store = Chroma(
                persist_directory=str(self.persist_dir),
                embedding_function=embedding,
                collection_name="opinion_cases",
            )
            # 尝试检索确认维度匹配
            try:
                store.similarity_search("test", k=1)
            except Exception as dim_err:
                if "dimension" in str(dim_err).lower() or "expecting" in str(dim_err).lower():
                    logger.warning(f"向量维度不匹配，删旧库重建: {dim_err}")
                    # 直接删除 chroma 目录重建
                    import shutil
                    try:
                        shutil.rmtree(str(self.persist_dir))
                        self.persist_dir.mkdir(parents=True, exist_ok=True)
                    except Exception:
                        pass
                    store = Chroma(
                        persist_directory=str(self.persist_dir),
                        embedding_function=embedding,
                        collection_name="opinion_cases",
                    )
                    logger.info("ChromaDB collection 已重建（更新维度）")
                else:
                    raise
            return store
        except Exception as e:
            logger.error(f"ChromaDB 初始化失败: {e}")
            return None

    def _get_collection(self):
        """安全获取底层 ChromaDB collection 对象"""
        if hasattr(self.store, "_collection"):
            coll = self.store._collection
            if callable(coll):
                return coll()
            return coll
        return None

    def _is_empty(self) -> bool:
        """检查知识库是否为空"""
        try:
            coll = self._get_collection()
            if coll is not None:
                return coll.count() == 0
            return True
        except Exception:
            return True

    # ── 样本加载 ───────────────────────────────────────────

    def _load_sample_cases(self, clear_first: bool = False) -> int:
        """
        从 samples/historical_cases.json 加载样本案例。

        返回: 加载条数
        """
        if not SAMPLE_CASES_FILE.exists():
            logger.warning(f"样本文件不存在: {SAMPLE_CASES_FILE}")
            return 0

        try:
            with open(SAMPLE_CASES_FILE, "r", encoding="utf-8") as f:
                cases = json.load(f)
        except Exception as e:
            logger.error(f"读取样本文件失败: {e}")
            return 0

        if not cases:
            return 0

        if clear_first:
            self._clear_all()

        texts = []
        metadatas = []
        ids = []

        for case in cases:
            texts.append(case.get("text", ""))
            metadatas.append({
                "id": case.get("id", 0),
                "title": case.get("title", ""),
                "lang": case.get("lang", ""),
                "source": case.get("source", ""),
                "risk_type": case.get("risk_type", ""),
                "risk_level": case.get("risk_level", ""),
                "sentiment_label": case.get("sentiment_label", ""),
                "sentiment_score": case.get("sentiment_score", 0.5),
                "date": case.get("date", ""),
            })
            ids.append(f"case_{case.get('id', 0)}")

        # 分批添加（ChromaDB 有 batch 限制）
        batch_size = 10
        added = 0
        for i in range(0, len(texts), batch_size):
            batch_end = min(i + batch_size, len(texts))
            try:
                self.store.add_texts(
                    texts=texts[i:batch_end],
                    metadatas=metadatas[i:batch_end],
                    ids=ids[i:batch_end],
                )
                added += (batch_end - i)
            except Exception as e:
                logger.warning(f"添加批次 {i} 失败: {e}")

        logger.info(f"案例库已加载 {added}/{len(cases)} 条")
        return added

    def _clear_all(self):
        """清空所有案例"""
        try:
            coll = self._get_collection()
            if coll is not None:
                result = coll.get()
                if isinstance(result, dict) and result.get("ids"):
                    coll.delete(result["ids"])
        except Exception:
            pass

    # ── 检索 ───────────────────────────────────────────────

    def search_similar(
        self,
        text: str,
        top_k: int = 3,
        min_score: float = 0.0,
    ) -> list[dict]:
        """
        检索与目标文本相似的历史案例。

        参数:
            text: 查询文本
            top_k: 返回最多条数（默认 3）
            min_score: 最小相似度阈值（暂未使用，仅保留接口）

        返回:
            [{"id": int, "title": str, "text": str, "score": float,
              "risk_type": str, "risk_level": str, "lang": str, ...}]
        """
        if not self._available or self.store is None:
            return []

        try:
            results = self.store.similarity_search_with_score(text, k=top_k)
        except Exception as e:
            logger.warning(f"检索失败: {e}")
            return []

        formatted = []
        for doc, score in results:
            meta = doc.metadata
            formatted.append({
                "id": meta.get("id", 0),
                "title": meta.get("title", ""),
                "text": doc.page_content[:300],  # 摘要展示
                "score": round(float(score), 4),
                "lang": meta.get("lang", ""),
                "source": meta.get("source", ""),
                "risk_type": meta.get("risk_type", ""),
                "risk_level": meta.get("risk_level", ""),
                "sentiment_label": meta.get("sentiment_label", ""),
                "sentiment_score": meta.get("sentiment_score", 0.0),
                "date": meta.get("date", ""),
            })

        return formatted

    def search_by_risk_type(self, risk_type: str, top_k: int = 5) -> list[dict]:
        """
        按风险类型检索案例。

        参数:
            risk_type: 风险类型（political / labor / environmental / quality / other）
            top_k: 返回最多条数
        """
        if not self._available or self.store is None:
            return []

        try:
            results = self.store.similarity_search(
                risk_type, k=top_k,
                filter={"risk_type": risk_type},
            )
        except Exception as e:
            logger.warning(f"按类型检索失败: {e}")
            return []

        return [
            {
                "id": d.metadata.get("id", 0),
                "title": d.metadata.get("title", ""),
                "text": d.page_content[:300],
                "risk_type": d.metadata.get("risk_type", ""),
                "risk_level": d.metadata.get("risk_level", ""),
                "date": d.metadata.get("date", ""),
            }
            for d in results
        ]

    # ── 写入 ───────────────────────────────────────────────

    def add_case(
        self,
        text: str,
        metadata: Optional[dict] = None,
        case_id: Optional[str] = None,
    ):
        """
        添加一条新案例到知识库。

        参数:
            text: 案例正文
            metadata: 元数据字典（title, lang, risk_type, risk_level 等）
            case_id: 自定义 ID，不传则自动生成
        """
        if not self._available or self.store is None:
            logger.warning("知识库不可用，无法添加案例")
            return

        try:
            self.store.add_texts(
                texts=[text],
                metadatas=[metadata or {}],
                ids=[case_id] if case_id else None,
            )
            logger.info(f"案例已添加: {metadata.get('title', '') if metadata else ''}")
        except Exception as e:
            logger.error(f"添加案例失败: {e}")

    # ── 状态 ───────────────────────────────────────────────

    @property
    def is_available(self) -> bool:
        """知识库是否可用"""
        return self._available

    @property
    def case_count(self) -> int:
        """案例总数"""
        if not self._available or self.store is None:
            return 0
        try:
            coll = self._get_collection()
            return coll.count() if coll is not None else 0
        except Exception:
            return 0

    def get_info(self) -> dict:
        """知识库状态信息"""
        return {
            "available": self._available,
            "case_count": self.case_count,
            "persist_dir": str(self.persist_dir),
            "chroma_collection": "opinion_cases",
        }


# ── 便捷函数 ─────────────────────────────────────────────

_kb_instance: Optional[KnowledgeBase] = None


def get_knowledge_base() -> KnowledgeBase:
    """获取全局知识库单例（自动初始化）"""
    global _kb_instance
    if _kb_instance is None:
        _kb_instance = KnowledgeBase()
        _kb_instance.initialize()
    return _kb_instance
