#!/usr/bin/env python3
"""
夜间知识整理脚本 — 凌晨 01:00-03:00 执行
阶段1: 全库审核（矛盾检测 + 语义去重）
阶段2: 推理新关联（举一反三）
阶段3: 统计报告

内存限制: 8GB（超限自动终止，避免拖垮 WSL）
"""
import sys
import os
import json
import resource
import datetime

# ── 内存说明 ─────────────────────
# 硬限制由 WSL .wslconfig 控制（当前 4GB）
# Python 级 RLIMIT_AS 与 Kuzu mmap 冲突，已移除
print(f"[{datetime.datetime.now():%H:%M:%S}] WSL 内存硬限制: 由 .wslconfig 控制")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# 同时添加 knowledge-brain 目录（解决从 ~/.hermes/scripts/ 运行时的导入问题）
KB_DIR = "/home/hermes/knowledge-brain"
if KB_DIR not in sys.path:
    sys.path.insert(0, KB_DIR)

from audit import full_audit, check_contradictions, derive_new_relations
from graph_store import GraphStore


def nightly():
    """夜间全量整理"""
    start = datetime.datetime.now()
    print("=" * 50)
    print(f"🌙 夜间知识整理启动 — {start:%Y-%m-%d %H:%M:%S}")
    print("=" * 50)

    store = GraphStore()
    stats_before = store.stats()
    store.close()
    print(f"\n📊 整理前: {stats_before['entities']} 实体, {stats_before['relations']} 关系")

    # 阶段1: 矛盾检测
    print("\n🔍 阶段 1/3: 矛盾检测...")
    contradictions = check_contradictions()
    contra_list = contradictions.get("contradictions", [])
    dup_list = contradictions.get("duplicates", [])
    print(f"   发现矛盾: {len(contra_list)} 条")
    print(f"   疑似重复: {len(dup_list)} 条")
    if contra_list:
        for c in contra_list[:5]:
            print(f"   ⚠️ {c.get('item1','?')} ↔ {c.get('item2','?')}: {c.get('reason','?')}")
    if dup_list:
        for d in dup_list[:5]:
            print(f"   🔄 {d.get('entity1','?')} ≈ {d.get('entity2','?')} → {d.get('suggestion','合并')}")

    # 阶段2: 推理新关联
    print("\n🧠 阶段 2/3: 推理新关联...")
    new_rels = derive_new_relations()
    rel_list = new_rels.get("new_relations", [])
    print(f"   推理出新关联: {len(rel_list)} 条")

    # 阶段3: 合并入库
    print("\n🔗 阶段 3/3: 合并推理结果...")
    store = GraphStore()
    merged = 0
    for rel in rel_list:
        try:
            store.add_relation(
                from_name=rel["from"], from_type="概念",
                to_name=rel["to"], to_type="概念",
                relation=rel["relation"],
                confidence=0.6,
                source=f"夜间推理"
            )
            merged += 1
        except Exception as e:
            print(f"   ❌ 合并失败: {rel.get('from','?')}→{rel.get('relation','?')}→{rel.get('to','?')}: {e}")

    stats_after = store.stats()
    store.close()
    print(f"   成功合并: {merged}/{len(rel_list)} 条")

    # 总结
    elapsed = (datetime.datetime.now() - start).total_seconds()
    print("\n" + "=" * 50)
    print("✅ 夜间整理完成！")
    print(f"   耗时: {elapsed:.1f} 秒")
    print(f"   实体: {stats_before['entities']} → {stats_after['entities']}")
    print(f"   关系: {stats_before['relations']} → {stats_after['relations']}")
    print(f"   矛盾: {len(contra_list)} | 重复: {len(dup_list)} | 新关联: {merged}")
    print("=" * 50)

    return {
        "time": start.isoformat(),
        "elapsed_sec": round(elapsed, 1),
        "stats_before": stats_before,
        "stats_after": stats_after,
        "contradictions_found": len(contra_list),
        "duplicates_found": len(dup_list),
        "new_relations_merged": merged,
    }


if __name__ == "__main__":
    result = nightly()
    # 输出 JSON 格式的结果，方便 cron 日志记录
    print("\n📋 JSON:")
    print(json.dumps(result, ensure_ascii=False, indent=2))
