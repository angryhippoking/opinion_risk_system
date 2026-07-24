"""
向量记忆 — 基于向量存储的长期记忆
存储任意文本并支持语义检索
"""

import os
import json
import time
from typing import Optional, List
from dataclasses import dataclass, field


@dataclass
class MemoryItem:
    """记忆条目"""
    id: str
    content: str
    metadata: dict = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    importance: float = 1.0  # 重要性评分 0-1


class VectorMemory:
    """
    向量记忆 — 基于向量存储的语义记忆。

    支持:
        - 语义搜索历史记忆
        - 按重要性排序
        - 持久化到磁盘
        - 遗忘旧记忆

    使用示例:
        vmem = VectorMemory(collection="agent_memory")
        vmem.remember("用户喜欢 Python 编程")
        vmem.remember("用户正在学习机器学习")
        results = vmem.recall("编程语言偏好")
    """

    def __init__(
        self,
        collection: str = "default_memory",
        persist_dir: Optional[str] = None,
        embedding_model: str = "text-embedding-3-small",
        max_items: int = 10000,
    ):
        self.collection_name = collection
        self.max_items = max_items
        self._items: dict[str, MemoryItem] = {}
        self._store = None
        self._embedding_model = embedding_model

        if persist_dir:
            self._persist_dir = persist_dir
        else:
            self._persist_dir = os.path.join(
                os.path.dirname(__file__), "..", "data", "memory"
            )
        os.makedirs(self._persist_dir, exist_ok=True)

        self._load_store()
        self._load()

    def remember(
        self,
        content: str,
        metadata: Optional[dict] = None,
        importance: float = 1.0,
    ) -> str:
        """
        存储一条记忆。

        参数:
            content: 记忆内容
            metadata: 附加元数据
            importance: 重要性 (0-1)

        返回: 记忆 ID
        """
        import uuid
        item_id = str(uuid.uuid4())[:8]

        item = MemoryItem(
            id=item_id,
            content=content,
            metadata=metadata or {},
            importance=importance,
        )
        self._items[item_id] = item

        # 添加到向量存储
        if self._store is not None:
            try:
                self._store.add_texts(
                    texts=[content],
                    metadatas=[{"id": item_id, "importance": importance,
                               **(metadata or {})}],
                    ids=[item_id],
                )
            except Exception:
                pass

        # 限制数量
        if len(self._items) > self.max_items:
            self._forget_oldest()

        self._save()
        return item_id

    def recall(self, query: str, top_k: int = 5, min_importance: float = 0.0) -> List[MemoryItem]:
        """
        语义检索记忆。

        参数:
            query: 查询文本
            top_k: 返回条数
            min_importance: 最低重要性

        返回: 匹配的记忆列表
        """
        results = []

        if self._store is not None:
            try:
                docs = self._store.similarity_search(query, k=top_k)
                for doc in docs:
                    item_id = doc.metadata.get("id", "")
                    if item_id in self._items:
                        item = self._items[item_id]
                        if item.importance >= min_importance:
                            results.append(item)
            except Exception:
                pass

        # 回退：简单的关键词匹配
        if not results:
            query_lower = query.lower()
            scored = []
            for item in self._items.values():
                if item.importance < min_importance:
                    continue
                score = sum(
                    1 for word in query_lower.split()
                    if word in item.content.lower()
                )
                if score > 0:
                    scored.append((score, item))
            scored.sort(key=lambda x: (-x[0], -x[1].importance))
            results = [item for _, item in scored[:top_k]]

        return results

    def forget(self, item_id: str) -> bool:
        """删除一条记忆"""
        if item_id in self._items:
            del self._items[item_id]
            if self._store:
                try:
                    self._store.delete(ids=[item_id])
                except Exception:
                    pass
            self._save()
            return True
        return False

    def clear(self):
        """清空所有记忆"""
        self._items.clear()
        if self._store:
            try:
                # 重新创建 collection
                import chromadb
                self._load_store(reset=True)
            except Exception:
                pass
        self._save()

    def get_all(self) -> List[MemoryItem]:
        """获取所有记忆（按时间排序）"""
        return sorted(self._items.values(), key=lambda x: x.created_at, reverse=True)

    def get_stats(self) -> dict:
        """获取记忆统计"""
        return {
            "total": len(self._items),
            "avg_importance": (
                sum(i.importance for i in self._items.values()) / len(self._items)
                if self._items else 0
            ),
            "oldest": (
                min(i.created_at for i in self._items.values())
                if self._items else None
            ),
            "newest": (
                max(i.created_at for i in self._items.values())
                if self._items else None
            ),
        }

    # ── 内部方法 ──────────────────────────────────────────

    def _load_store(self, reset: bool = False):
        """初始化向量存储"""
        try:
            import chromadb
            client = chromadb.PersistentClient(
                path=os.path.join(self._persist_dir, "chroma")
            )
            if reset:
                try:
                    client.delete_collection(self.collection_name)
                except Exception:
                    pass

            from langchain_chroma import Chroma
            from langchain_openai import OpenAIEmbeddings

            embedding = OpenAIEmbeddings(model=self._embedding_model)

            self._store = Chroma(
                client=client,
                collection_name=self.collection_name,
                embedding_function=embedding,
            )
        except ImportError:
            # chromadb 不可用时降级为纯内存
            self._store = None
        except Exception:
            self._store = None

    def _save(self):
        """持久化到 JSON"""
        filepath = os.path.join(self._persist_dir, f"{self.collection_name}.json")
        try:
            data = {
                item_id: {
                    "id": item.id,
                    "content": item.content,
                    "metadata": item.metadata,
                    "created_at": item.created_at,
                    "importance": item.importance,
                }
                for item_id, item in self._items.items()
            }
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _load(self):
        """从 JSON 恢复"""
        filepath = os.path.join(self._persist_dir, f"{self.collection_name}.json")
        if os.path.exists(filepath):
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self._items = {
                    item_id: MemoryItem(**item_data)
                    for item_id, item_data in data.items()
                }
            except Exception:
                pass

    def _forget_oldest(self):
        """遗忘最旧的记忆"""
        if not self._items:
            return
        sorted_items = sorted(self._items.values(), key=lambda x: x.created_at)
        # 优先删除重要性低的
        sorted_items.sort(key=lambda x: x.importance)
        to_remove = sorted_items[:max(1, len(sorted_items) // 10)]
        for item in to_remove:
            del self._items[item.id]
