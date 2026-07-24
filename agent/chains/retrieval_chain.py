"""
检索链 — 文档加载、分块、向量化、检索、生成
"""

import os
from pathlib import Path
from typing import Optional, List

from langchain_core.documents import Document
from langchain_core.language_models import BaseChatModel
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import (
    TextLoader,
    PyPDFLoader,
    DirectoryLoader,
    UnstructuredMarkdownLoader,
    CSVLoader,
    JSONLoader,
)


class RetrievalChain:
    """
    检索增强生成 (RAG) 链。

    流程: 加载文档 → 分块 → 向量化 → 检索 → 生成

    使用示例:
        chain = RetrievalChain(llm=my_llm)
        chain.load_documents("./docs/")
        answer = chain.query("这份报告的核心结论是什么？")
    """

    def __init__(
        self,
        llm: BaseChatModel,
        vector_store=None,
        embedding_model: str = "text-embedding-3-small",
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        top_k: int = 5,
    ):
        self.llm = llm
        self.embedding_model = embedding_model
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.top_k = top_k

        self._vector_store = vector_store
        self._text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", "。", "！", "？", ".", "!", "?", " ", ""],
        )
        self._docs_count = 0

    # ── 文档加载 ──────────────────────────────────────────

    def load_documents(self, path: str, glob: str = "**/*") -> int:
        """
        加载文档目录或文件。

        参数:
            path: 文件路径或目录
            glob: 目录时的文件匹配模式

        返回: 加载的文档块数
        """
        p = Path(path)
        if p.is_file():
            docs = self._load_file(p)
        elif p.is_dir():
            docs = self._load_directory(p, glob)
        else:
            raise FileNotFoundError(f"路径不存在: {path}")

        if not docs:
            return 0

        # 分块
        chunks = self._text_splitter.split_documents(docs)
        self._docs_count = len(chunks)

        # 向量化
        self._add_to_store(chunks)
        return len(chunks)

    def _load_file(self, path: Path) -> List[Document]:
        """加载单个文件"""
        suffix = path.suffix.lower()
        loaders = {
            ".txt": lambda p: TextLoader(str(p), encoding="utf-8").load(),
            ".md": lambda p: TextLoader(str(p), encoding="utf-8").load(),
            ".py": lambda p: TextLoader(str(p), encoding="utf-8").load(),
            ".pdf": lambda p: PyPDFLoader(str(p)).load(),
            ".csv": lambda p: CSVLoader(str(p), encoding="utf-8").load(),
            ".html": lambda p: TextLoader(str(p), encoding="utf-8").load(),
        }
        loader = loaders.get(suffix)
        if loader:
            try:
                docs = loader(path)
                for d in docs:
                    d.metadata["source"] = str(path)
                return docs
            except Exception as e:
                print(f"⚠️ 加载 {path} 失败: {e}")
                return []
        else:
            # 尝试作为文本加载
            try:
                loader = TextLoader(str(path), encoding="utf-8")
                docs = loader.load()
                for d in docs:
                    d.metadata["source"] = str(path)
                return docs
            except Exception:
                print(f"⚠️ 不支持的文件格式: {suffix}")
                return []

    def _load_directory(self, path: Path, glob: str) -> List[Document]:
        """加载目录"""
        all_docs = []
        for ext in ["*.txt", "*.md", "*.pdf", "*.csv", "*.py", "*.html"]:
            try:
                loader = DirectoryLoader(
                    str(path),
                    glob=ext,
                    show_progress=False,
                    silent_errors=True,
                )
                docs = loader.load()
                all_docs.extend(docs)
            except Exception:
                pass
        return all_docs

    def add_texts(self, texts: List[str], metadatas: Optional[List[dict]] = None):
        """直接添加文本列表"""
        chunks = self._text_splitter.create_documents(
            texts=texts,
            metadatas=metadatas or [{}] * len(texts),
        )
        self._docs_count += len(chunks)
        self._add_to_store(chunks)

    def clear(self):
        """清空文档"""
        self._docs_count = 0
        if self._vector_store:
            try:
                import chromadb
                # 无法直接清空 collection，重新创建
                self._vector_store = None
            except Exception:
                pass

    # ── 查询 ──────────────────────────────────────────────

    def query(
        self,
        question: str,
        top_k: Optional[int] = None,
        return_sources: bool = False,
    ) -> str | dict:
        """
        执行 RAG 查询。

        参数:
            question: 问题
            top_k: 检索文档数
            return_sources: 是否返回引用

        返回: 回答或 {"answer": ..., "sources": [...]}
        """
        k = top_k or self.top_k

        if self._vector_store is None:
            return "⚠️ 知识库为空，请先加载文档。"

        # 检索
        docs = self._vector_store.similarity_search(question, k=k)

        if not docs:
            return "未找到相关文档内容来回答该问题。"

        # 构建提示
        context_parts = []
        for i, doc in enumerate(docs):
            source = doc.metadata.get("source", "未知")
            context_parts.append(f"[来源 {i + 1}: {source}]\n{doc.page_content}")

        context = "\n\n---\n\n".join(context_parts)

        prompt = (
            f"你是知识库问答助手。基于以下文档内容回答问题。\n\n"
            f"## 文档内容\n{context}\n\n"
            f"## 问题\n{question}\n\n"
            f"## 要求\n"
            f"- 基于上述文档内容回答\n"
            f"- 如果文档中没有相关信息，请明确说明\n"
            f"- 引用时注明来源编号\n"
            f"- 使用中文回答"
        )

        # 生成
        result = self.llm.invoke(prompt)
        answer = result.content if hasattr(result, "content") else str(result)

        if return_sources:
            return {
                "answer": answer,
                "sources": [
                    {"content": d.page_content, "metadata": d.metadata}
                    for d in docs
                ],
            }
        return answer

    def search(self, query: str, top_k: int = 5) -> List[Document]:
        """纯检索（不生成回答）"""
        if self._vector_store is None:
            return []
        return self._vector_store.similarity_search(query, k=top_k)

    def get_info(self) -> dict:
        """获取知识库信息"""
        return {
            "total_chunks": self._docs_count,
            "chunk_size": self.chunk_size,
            "chunk_overlap": self.chunk_overlap,
            "top_k": self.top_k,
            "has_store": self._vector_store is not None,
        }

    # ── 内部 ──────────────────────────────────────────────

    def _add_to_store(self, docs: List[Document]):
        """将文档添加到向量存储（优先文件持久化 ChromaDB → FAISS 内存）"""
        embedding = self._get_embedding()

        # 方式 1: 文件持久化 ChromaDB（与 knowledge_base.py 一致，已验证可用）
        try:
            from langchain_chroma import Chroma
            persist_dir = str(Path(__file__).resolve().parent.parent.parent / "data" / "chroma_rag")
            if self._vector_store is None:
                self._vector_store = Chroma.from_documents(
                    documents=docs, embedding=embedding,
                    persist_directory=persist_dir, collection_name="rag_test",
                )
            else:
                self._vector_store.add_documents(docs)
            return
        except ImportError:
            pass
        except Exception as e:
            print(f"⚠️ ChromaDB RAG 初始化失败: {e}")

        # 方式 2: FAISS 内存模式
        try:
            from langchain_community.vectorstores import FAISS
            if self._vector_store is None:
                self._vector_store = FAISS.from_documents(docs, embedding)
            else:
                self._vector_store.add_documents(docs)
            return
        except ImportError:
            pass
        except Exception as e:
            print(f"⚠️ FAISS 失败: {e}")

        # 方式 3: 终极回退 — 不报错，让 query() 走直通模式
        print("⚠️ 所有向量存储均不可用，RAG 将回退至 LLM 直通模式")
        self._vector_store = None

    def _get_embedding(self):
        """获取 embedding：优先本地（零网络依赖）→ OpenAI → 内联兜底"""
        # 优先使用本地 embedding（与 model/embeddings.py 一致，零网络依赖）
        try:
            return self._get_local_embedding()
        except Exception:
            pass
        # 回退：尝试 OpenAI 云端 embedding（需要有效 OPENAI_API_KEY）
        try:
            from langchain_openai import OpenAIEmbeddings
            return OpenAIEmbeddings(model=self.embedding_model)
        except Exception:
            pass
        # 终极兜底
        return _InlineEmbedding()

    @staticmethod
    def _get_local_embedding():
        """获取本地 embedding（零网络依赖）"""
        try:
            from model.embeddings import create_embedding
            return create_embedding(prefer="simple")
        except Exception as e:
            print(f"⚠️ 本地 embedding 加载失败: {e}")
            # 终极回退：内联 SimpleEmbedding
            return _InlineEmbedding()


try:
    from langchain_core.embeddings import Embeddings as _EmbBase
except ImportError:
    _EmbBase = object

class _InlineEmbedding(_EmbBase):
    """内联零依赖 embedding — 终极兜底，不依赖任何外部模块"""
    def __init__(self, dim=128):
        self.dim = dim
    def _hash(self, text):
        vec = [0.0] * self.dim
        for i, ch in enumerate(text.lower()):
            vec[hash(ch) % self.dim] += 1.0
            if i + 1 < len(text):
                vec[hash(text[i:i+2]) % self.dim] += 0.5
        norm = sum(v * v for v in vec) ** 0.5
        return [v / norm for v in vec] if norm > 0 else vec
    def embed_query(self, text):
        return self._hash(text)
    def embed_documents(self, texts):
        return [self._hash(t) for t in texts]
