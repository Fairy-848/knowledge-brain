"""
向量存储 — 基于 ChromaDB
用于语义搜索和混合检索
当 Embedding 服务不可用时自动降级为关键词匹配
"""
import os
from typing import List, Dict

import chromadb
from chromadb.config import Settings
from langchain_openai import OpenAIEmbeddings

from config import CHROMA_PATH, DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL


class VectorStore:
    """ChromaDB 向量存储，支持语义向量搜索 + 关键词降级模式"""

    def __init__(self, persist_path: str = CHROMA_PATH):
        os.makedirs(persist_path, exist_ok=True)
        self.client = chromadb.PersistentClient(
            path=persist_path,
            settings=Settings(anonymized_telemetry=False)
        )
        self._embeddings = None
        self._embedding_ok = False
        self._collection = None
        self._init_embeddings()

    def _init_embeddings(self):
        """初始化 Embedding 服务，失败则启用降级模式"""
        try:
            self._embeddings = OpenAIEmbeddings(
                model="text-embedding-3-small",
                openai_api_key=DEEPSEEK_API_KEY,
                openai_api_base=DEEPSEEK_BASE_URL,
            )
            # 快速连通性测试
            self._embeddings.embed_query("test")
            self._embedding_ok = True
            print("[向量库] Embedding 服务就绪 ✓")
        except Exception as e:
            print(f"[向量库] Embedding 不可用 ({e})，启用关键词降级模式")
            self._embedding_ok = False

    @property
    def collection(self):
        """懒加载获取 ChromaDB 集合"""
        if self._collection is None:
            self._collection = self.client.get_or_create_collection(
                "knowledge_docs",
                metadata={"hnsw:space": "cosine"}
            )
        return self._collection

    def add_documents(self, texts: List[str],
                      metadatas: List[Dict] = None,
                      ids: List[str] = None):
        """添加文档向量到向量库"""
        if not texts:
            return
        if self._embedding_ok:
            embeddings = self._embeddings.embed_documents(texts)
            self.collection.add(
                embeddings=embeddings,
                documents=texts,
                metadatas=metadatas or [{}] * len(texts),
                ids=ids or [str(hash(t)) for t in texts]
            )
        else:
            # 降级模式：存文本，用关键词匹配检索
            self.collection.add(
                embeddings=[[0.0]] * len(texts),  # 占位向量
                documents=texts,
                metadatas=metadatas or [{}] * len(texts),
                ids=ids or [str(hash(t)) for t in texts]
            )

    def search(self, query: str, limit: int = 5) -> List[Dict]:
        """语义搜索（向量模式）或降级为关键词匹配"""
        if self._embedding_ok:
            query_embedding = self._embeddings.embed_query(query)
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=limit
            )
        else:
            # 降级：直接在文档文本中匹配关键词
            all_docs = self.collection.get()
            matched = []
            q_lower = query.lower()
            for i, doc in enumerate(all_docs.get("documents", [])):
                if q_lower in doc.lower():
                    matched.append(i)
            if matched:
                results = {
                    "documents": [[all_docs["documents"][i] for i in matched[:limit]]],
                    "metadatas": [[all_docs["metadatas"][i] for i in matched[:limit]]],
                    "distances": [[0.0] * len(matched[:limit])]
                }
            else:
                results = {"documents": [[]], "metadatas": [[]], "distances": [[]]}
        docs = []
        for i, doc in enumerate(results.get("documents", [[]])[0]):
            docs.append({
                "content": doc,
                "metadata": results.get("metadatas", [[]])[0][i]
                if results.get("metadatas") else {},
                "score": 1 - results.get("distances", [[]])[0][i]
                if results.get("distances") else 0
            })
        return docs

    def count(self) -> int:
        """返回向量库中的文档数"""
        return self.collection.count()

    def clear(self):
        """清空向量库"""
        self.client.delete_collection("knowledge_docs")
        self._collection = None


if __name__ == "__main__":
    vs = VectorStore()
    vs.add_documents(
        ["Mastercam 是一款 CAM 软件", "Python 是一门编程语言"],
        [{"source": "测试"}, {"source": "测试"}],
        ["doc1", "doc2"]
    )
    results = vs.search("CAM 软件")
    for r in results:
        print(f"  [相关度 {r['score']:.3f}] {r['content']}")
    print(f"向量总数: {vs.count()}")
