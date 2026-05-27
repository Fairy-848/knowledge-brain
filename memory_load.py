#!/usr/bin/env python3
"""
记忆晨读 — 每天读取演化后的记忆图谱，输出摘要
模拟人类睡醒后思路更清晰的状态
"""
import sys, os, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from graph_store import GraphStore

NS = "Hermes记忆"


def morning_read():
    print(f"☀️  记忆晨读 — {datetime.datetime.now():%Y-%m-%d %H:%M}")
    print("=" * 50)

    store = GraphStore()
    stats = store.stats(NS)
    print(f"📊 命名空间 '{NS}': {stats['entities']} 节点, {stats['relations']} 边")

    # 列出所有记忆
    entities = store.get_entities_by_ns(NS)
    print(f"\n📋 当前记忆片段 ({len(entities)}):")
    for r in entities:
        name = str(r[0]).split("::", 1)[-1]
        desc = str(r[2])[:120]
        print(f"  [{name}] {desc}")

    # 全图关系概览
    print(f"\n🔗 记忆关系网络:")
    all_relations = []
    seen = set()
    for e in entities:
        name = str(e[0]).split("::", 1)[-1]
        neighbors = store.get_neighbors(name, depth=1, namespace=NS)
        for n in neighbors:
            f = str(n[0]).split("::", 1)[-1]
            rel = str(n[1])
            t = str(n[2]).split("::", 1)[-1]
            key = f"{f}→{rel}→{t}"
            if key not in seen:
                seen.add(key)
                all_relations.append((f, rel, t))

    # 按关系类型分组
    rel_groups = {}
    for f, rel, t in all_relations:
        rel_groups.setdefault(rel, []).append((f, t))

    for rel, pairs in rel_groups.items():
        print(f"\n  [{rel}]:")
        for f, t in pairs:
            print(f"    {f} → {t}")

    store.close()

    # 关键提醒（基于图结构）
    print(f"\n⚠️  关键提醒:")
    print(f"  GLM视觉: {'已修复' if False else '仍不可用 → Mastercam视觉自动化断裂'}")
    print(f"  Mastercam: 暂停中 → 恢复时读 references/quick_index.md")
    print(f"  WSL内存: 4GB硬限制 → 大任务需拆解")


if __name__ == "__main__":
    morning_read()
