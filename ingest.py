"""
PDF 入库流水线：PDF → 文本提取 → 分块 → DeepSeek 提取实体 → Kuzu 图数据库
"""
import os
import re
from typing import List, Dict

import fitz  # PyMuPDF

from config import CHUNK_SIZE, CHUNK_OVERLAP, DOCS_PATH, MAX_LLM_CALLS_PER_RUN, DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL
from graph_store import GraphStore


def extract_text_from_pdf(pdf_path: str) -> str:
    """从 PDF 文件中提取纯文本"""
    doc = fitz.open(pdf_path)
    text = ""
    for page in doc:
        text += page.get_text() + "\n"
    doc.close()
    return text


def chunk_text(text: str, size: int = CHUNK_SIZE,
               overlap: int = CHUNK_OVERLAP) -> List[str]:
    """滑动窗口文本分块"""
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start += size - overlap
    return chunks


def extract_with_deepseek(text: str, model: str = "deepseek-v4-flash") -> List[Dict]:
    """
    用 DeepSeek API 从文本中提取 实体 + 关系
    返回格式: {"entities": [...], "relations": [...]}
    """
    from langchain_openai import ChatOpenAI
    from langchain_core.messages import HumanMessage, SystemMessage
    import json

    llm = ChatOpenAI(
        model=model,
        openai_api_key=DEEPSEEK_API_KEY,
        openai_api_base=DEEPSEEK_BASE_URL,
        temperature=0.1,
    )

    system_prompt = """你是一个知识图谱构建专家。从文本中提取：
1. 实体（概念/人物/方法/工具/术语），每个实体有 name 和 type
2. 关系（实体之间的关联），格式为 (实体A) -> [关系名] -> (实体B)

严格输出 JSON 格式：
{
  "entities": [{"name": "实体名", "type": "概念/人物/方法/工具/术语"}],
  "relations": [{"from": "实体A", "to": "实体B", "relation": "关系描述"}]
}
只输出 JSON，不要其他内容。"""

    result = {"entities": [], "relations": []}

    try:
        msg = [SystemMessage(content=system_prompt),
               HumanMessage(content=f"从以下文本提取知识图谱：\n\n{text[:3000]}")]
        response = llm.invoke(msg)
        content = response.content.strip()

        # 清理可能包裹的 ```json ... ```
        content = re.sub(r'^```(?:json)?\s*', '', content)
        content = re.sub(r'\s*```$', '', content)

        data = json.loads(content)
        result["entities"] = data.get("entities", [])
        result["relations"] = data.get("relations", [])
    except Exception as e:
        print(f"[入库] 提取失败: {e}")

    return result


def ingest_pdf(pdf_path: str, source_label: str = "",
               use_itext2kg: bool = False,
               namespace: str = "默认") -> dict:
    """
    完整 PDF 入库流程

    参数:
        pdf_path: PDF 文件的完整路径
        source_label: 来源标签（如 "机械设计手册"）
        use_itext2kg: 是否使用 iText2KG（需 Neo4j）
        namespace: 命名空间，隔离不同领域知识（如 "数控"、"机械"）

    返回:
        {"entities_added": N, "relations_added": N, "chunks_processed": N}
    """
    store = GraphStore()
    filename = os.path.basename(pdf_path)

    print(f"[入库] 开始处理: {filename} (命名空间: {namespace})")
    print(f"[入库] 提取文本...")
    text = extract_text_from_pdf(pdf_path)
    print(f"[入库] 共 {len(text)} 字符")

    print(f"[入库] 分块...")
    chunks = chunk_text(text)
    print(f"[入库] {len(chunks)} 个文本块")

    total_entities = 0
    total_relations = 0
    processed = 0

    for i, chunk in enumerate(chunks):
        if processed >= MAX_LLM_CALLS_PER_RUN:
            print(f"[入库] 已达单次上限 {MAX_LLM_CALLS_PER_RUN} 次调用，暂停")
            break

        print(f"[入库] 处理块 {i+1}/{len(chunks)}...")
        data = extract_with_deepseek(chunk)

        for ent in data.get("entities", []):
            store.upsert_entity(
                name=ent["name"],
                etype=ent.get("type", "概念"),
                description=chunk[:500],
                source=source_label or filename,
                namespace=namespace
            )
            total_entities += 1

        for rel in data.get("relations", []):
            store.add_relation(
                from_name=rel["from"], from_type="概念",
                to_name=rel["to"], to_type="概念",
                relation=rel["relation"],
                source=source_label or filename,
                namespace=namespace
            )
            total_relations += 1

        processed += 1

    stats = store.stats()
    store.close()

    return {
        "entities_added": total_entities,
        "relations_added": total_relations,
        "chunks_processed": processed,
        "total_entities": stats["entities"],
        "total_relations": stats["relations"],
        "namespace": namespace,
    }


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        result = ingest_pdf(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "")
        print(f"\n✅ 入库完成: {result}")
    else:
        print("用法: python ingest.py <pdf文件路径> [来源标签]")
