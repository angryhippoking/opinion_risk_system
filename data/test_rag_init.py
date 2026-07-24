"""RAG 向量库诊断 — 直接运行看完整报错"""
import sys, traceback
from pathlib import Path
# data/ 下级 → parent.parent = 项目根目录
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
ROOT = Path(__file__).resolve().parent.parent

print("=" * 60)
print("RAG 向量库初始化诊断")
print("=" * 60)

# 1. 测试 embedding
print("\n[1/4] 测试 Embedding...")
try:
    from model.embeddings import create_embedding
except Exception as e:
    print(f"  ✗ model.embeddings 导入失败: {e}")
    traceback.print_exc()

try:
    emb = create_embedding(prefer="simple")
    v = emb.embed_query("test")
    print(f"  ✓ SimpleEmbedding 就绪 (dim={len(v)})")
except Exception as e:
    print(f"  ✗ SimpleEmbedding 失败: {e}")
    traceback.print_exc()

# 2. 测试 ChromaDB
print("\n[2/4] 测试 ChromaDB...")
try:
    from langchain_chroma import Chroma
    print("  ✓ langchain_chroma 导入成功")
except ImportError as e:
    print(f"  ✗ langchain_chroma 未安装: {e}")
except Exception as e:
    print(f"  ✗ langchain_chroma 导入异常: {e}")

try:
    import chromadb
    print(f"  ✓ chromadb {chromadb.__version__}")
except Exception as e:
    print(f"  ✗ chromadb 异常: {e}")

# 3. 测试 ChromaDB 实际创建
print("\n[3/4] 测试 ChromaDB 持久化创建...")
try:
    from langchain_core.documents import Document
    from langchain_chroma import Chroma

    emb = create_embedding(prefer="simple")
    persist_dir = str(ROOT / "data" / "chroma_rag_test")
    print(f"  目录: {persist_dir}")

    docs = [Document(page_content="测试文档内容", metadata={"source": "test"})]
    store = Chroma.from_documents(
        documents=docs, embedding=emb,
        persist_directory=persist_dir, collection_name="rag_diag",
    )
    results = store.similarity_search("测试", k=1)
    print(f"  ✓ ChromaDB 创建+检索成功 ({len(results)} 条结果)")
except Exception as e:
    print(f"  ✗ ChromaDB 创建失败:")
    traceback.print_exc()

# 4. 测试 FAISS
print("\n[4/4] 测试 FAISS...")
try:
    from langchain_community.vectorstores import FAISS
    emb = create_embedding(prefer="simple")
    docs = [Document(page_content="测试文档", metadata={"source": "test"})]
    store = FAISS.from_documents(docs, emb)
    results = store.similarity_search("测试", k=1)
    print(f"  ✓ FAISS 就绪 ({len(results)} 条结果)")
except ImportError as e:
    print(f"  ✗ FAISS 未安装: {e}")
except Exception as e:
    print(f"  ✗ FAISS 异常:")
    traceback.print_exc()

print("\n" + "=" * 60)
print("诊断完成")
