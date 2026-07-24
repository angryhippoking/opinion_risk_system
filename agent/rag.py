"""
RAG Agent — 检索增强生成 Agent
基于本地文档/知识库回答问题
"""

import os
from typing import Optional, List

from langchain_core.language_models import BaseChatModel
from langchain_core.documents import Document

from .base import BaseAgent
from .chains.retrieval_chain import RetrievalChain
from .prompts.system_prompts import RAG_SYSTEM_PROMPT


class RAGAgent(BaseAgent):
    """
    RAG (Retrieval-Augmented Generation) Agent。

    先检索相关文档片段，再基于检索结果生成回答。

    特性:
        - 支持多种文档格式（PDF, TXT, MD, HTML）
        - 自动分块和向量化
        - 支持 ChromaDB / FAISS
        - 可切换检索策略

    使用示例:
        # 从文件加载
        agent = RAGAgent()
        agent.load_documents("docs/")
        agent.run("这份文档的核心观点是什么？")

        # 从已有向量库加载
        agent = RAGAgent(vector_store=existing_store)
        agent.run("查询...")
    """

    def __init__(
        self,
        vector_store=None,
        llm: Optional[BaseChatModel] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.1,
        recursion_limit: int = 15,
        name: str = "RAGAgent",
        embedding_model: str = "text-embedding-3-small",
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        top_k: int = 5,
        **kwargs,
    ):
        super().__init__(
            llm=llm, provider=provider, model=model,
            temperature=temperature, recursion_limit=recursion_limit,
            name=name, **kwargs,
        )
        self._system_prompt: str = RAG_SYSTEM_PROMPT
        self._tools: list = []

        self.retrieval_chain = RetrievalChain(
            llm=self._llm,
            vector_store=vector_store,
            embedding_model=embedding_model,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            top_k=top_k,
        )

    @property
    def system_prompt(self) -> str:
        return self._system_prompt

    @property
    def tools(self) -> list:
        return self._tools

    def set_system_prompt(self, prompt: str):
        self._system_prompt = prompt
        self._built = False

    # ── 文档加载 ──────────────────────────────────────────

    def load_documents(self, path: str, glob: str = "**/*"):
        """
        加载文档。

        参数:
            path: 文件路径或目录
            glob: 文件匹配模式（目录时有效）

        支持格式: .pdf, .txt, .md, .html, .csv, .json
        """
        count = self.retrieval_chain.load_documents(path, glob)
        self.logger.info(f"已加载 {count} 个文档块")
        return count

    def add_texts(self, texts: List[str], metadatas: Optional[List[dict]] = None):
        """直接添加文本"""
        self.retrieval_chain.add_texts(texts, metadatas)

    def clear_documents(self):
        """清空文档库"""
        self.retrieval_chain.clear()

    # ── 查询 ──────────────────────────────────────────────

    def query(
        self,
        question: str,
        top_k: Optional[int] = None,
        return_sources: bool = False,
    ) -> str | dict:
        """
        基于知识库回答问题。

        参数:
            question: 问题
            top_k: 检索文档数
            return_sources: 是否返回引用来源

        返回:
            回答文本，或 {"answer": "...", "sources": [...]}
        """
        result = self.retrieval_chain.query(
            question=question,
            top_k=top_k,
            return_sources=return_sources,
        )

        if isinstance(result, dict):
            answer = result["answer"]
            if return_sources:
                return result
            return answer
        return result

    def run(self, user_message: str, chat_history=None, **kwargs) -> str:
        """默认使用 RAG 查询模式"""
        return self.query(user_message)

    # ── 检索 ──────────────────────────────────────────────

    def search(self, query: str, top_k: int = 5) -> List[Document]:
        """仅检索相关文档（不生成回答）"""
        return self.retrieval_chain.search(query, top_k)

    def get_store_info(self) -> dict:
        """获取向量库信息"""
        return self.retrieval_chain.get_info()
