"""
一键入库 → 审核 → 演化 全流程脚本
用法: python pipeline.py <pdf文件路径> [来源标签]
"""
import sys
import json
from ingest import ingest_pdf
from audit import full_audit


def pipeline(pdf_path: str, source_label: str = ""):
    """完整知识库流水线"""
    print("=" * 50)
    print("🧠 类脑知识库 — 全流程启动")
    print("=" * 50)

    # 第1阶段：文档入库
    print("\n📥 第1步：文档入库...")
    ingest_result = ingest_pdf(pdf_path, source_label)
    print(f"   新增实体: {ingest_result['entities_added']}, "
          f"新增关系: {ingest_result['relations_added']}")

    # 第2阶段：知识审核
    print("\n🔍 第2步：知识审核...")
    audit_result = full_audit()
    contradictions = len(audit_result.get("contradictions", {}).get("contradictions", []))
    new_rels = len(audit_result.get("new_relations", {}).get("new_relations", []))
    print(f"   发现矛盾: {contradictions} 条, 推理出新关联: {new_rels} 条")

    # 第3阶段：合并推理结果
    print("\n🔗 第3步：合并推理结果...")
    from graph_store import GraphStore
    store = GraphStore()
    merged = 0
    for rel in audit_result.get("new_relations", {}).get("new_relations", []):
        store.add_relation(
            from_name=rel["from"], from_type="概念",
            to_name=rel["to"], to_type="概念",
            relation=rel["relation"],
            confidence=0.7,
            source=f"推理:{source_label}"
        )
        merged += 1
    stats = store.stats()
    store.close()
    print(f"   已合并 {merged} 条新关系")

    # 总结
    print("\n" + "=" * 50)
    print("✅ 全流程完成！")
    print(f"   知识库当前: {stats['entities']} 个实体, {stats['relations']} 条关系")
    print("=" * 50)

    return {
        "ingest": ingest_result,
        "audit": {
            "contradictions_found": contradictions,
            "new_relations_inferred": new_rels,
            "relations_merged": merged,
        },
        "final_stats": stats
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python pipeline.py <pdf文件路径> [来源标签]")
        sys.exit(1)
    result = pipeline(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "")
    print(json.dumps(result, ensure_ascii=False, indent=2))
