#!/usr/bin/env python3
"""
记忆演化引擎 — 模拟人类睡眠中的记忆整理
每晚运行: 读取记忆 → 找关联 → 推理新认知 → 回写
"""
import sys, os, json, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from graph_store import GraphStore, full_name

NS = "Hermes记忆"

# DeepSeek API 配置
from config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL


def load_memories(store: GraphStore) -> list[dict]:
    """从图谱加载 Hermes记忆 命名空间的所有实体和关系"""
    entities = store.get_entities_by_ns(NS)
    memory_map = {}
    for r in entities:
        name = str(r[0]).split("::", 1)[-1]
        etype = str(r[1])
        desc = str(r[2])
        memory_map[name] = {"name": name, "type": etype, "description": desc}

    # 加载关系
    relations = []
    for name in memory_map:
        neighbors = store.get_neighbors(name, depth=1, namespace=NS)
        for n in neighbors:
            relations.append({
                "from": str(n[0]).split("::", 1)[-1],
                "relation": str(n[1]),
                "to": str(n[2]).split("::", 1)[-1],
            })

    return list(memory_map.values()), relations


def evolve(memories: list[dict], relations: list[dict]) -> dict:
    """用 DeepSeek 推理记忆演化"""
    import requests

    # 构建 prompt
    mem_text = "\n".join([
        f"- [{m['name']}] {m['description'][:200]}"
        for m in memories
    ])
    rel_text = "\n".join([
        f"- {r['from']} --[{r['relation']}]--> {r['to']}"
        for r in relations
    ])

    prompt = f"""你是 Hermes 的记忆演化引擎。请分析以下记忆片段和它们的关系，完成三项任务：

【当前记忆】
{mem_text}

【已知关系】
{rel_text}

请输出 JSON：
{{
  "new_relations": [
    {{"from": "记忆ID", "to": "记忆ID", "relation": "关系标签", "reason": "推理依据"}}
  ],
  "insights": [
    {{"summary": "一句话洞察", "confidence": 0.7}}
  ],
  "memory_updates": [
    {{"id": "记忆ID", "update": "需要更新的内容"}}
  ]
}}

规则：
1. 只输出 JSON，不要 markdown 或其他内容
2. new_relations 最多3条，发现跨领域的新连接
3. insights 最多2条，总结关键发现
4. memory_updates 标记需要修正或补充的记忆"""

    try:
        resp = requests.post(
            f"{DEEPSEEK_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {DEEPSEEK_API_KEY}"},
            json={
                "model": "deepseek-v4-flash",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.3,
                "max_tokens": 2000,
            },
            timeout=120,
        )
        content = resp.json()["choices"][0]["message"]["content"]
        # 提取 JSON
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]
        return json.loads(content.strip())
    except Exception as e:
        print(f"  ❌ 演化推理失败: {e}")
        return {"new_relations": [], "insights": [], "memory_updates": []}


def apply_evolution(store: GraphStore, evolution: dict):
    """将演化结果写回图谱"""
    ts = datetime.datetime.now().isoformat()

    # 添加新关系
    for rel in evolution.get("new_relations", []):
        try:
            store.add_relation(
                from_name=rel["from"], from_type="记忆片段",
                to_name=rel["to"], to_type="记忆片段",
                relation=rel["relation"],
                confidence=0.7,
                source=f"夜间演化 ({ts})",
                namespace=NS,
            )
            print(f"  🔗 {rel['from']} --[{rel['relation']}]--> {rel['to']}")
        except Exception as e:
            print(f"  ⚠️ 关系失败 {rel.get('from')}→{rel.get('to')}: {e}")

    # 记录洞察
    for ins in evolution.get("insights", []):
        print(f"  💡 {ins.get('summary', '?')} (置信度: {ins.get('confidence', 0)})")

    # 更新记忆（追加演化标记）
    for upd in evolution.get("memory_updates", []):
        mid = upd.get("id", "")
        update = upd.get("update", "")
        if mid and update:
            store.upsert_entity(
                name=mid,
                etype="记忆片段",
                description=update,
                source=f"夜间演化 ({ts})",
                version=2,
                namespace=NS,
            )
            print(f"  📝 更新 {mid}")


def main():
    start = datetime.datetime.now()
    print(f"🌙 记忆演化启动 — {start:%H:%M:%S}")
    print("=" * 40)

    store = GraphStore()
    memories, relations = load_memories(store)
    print(f"📊 加载: {len(memories)} 节点, {len(relations)} 边")

    print("\n🧠 推理中...")
    evolution = evolve(memories, relations)

    if evolution:
        print(f"\n🔗 新关系: {len(evolution.get('new_relations', []))} 条")
        print(f"💡 洞察: {len(evolution.get('insights', []))} 条")
        print(f"📝 更新: {len(evolution.get('memory_updates', []))} 条")

        apply_evolution(store, evolution)
    else:
        print("  (无可演化内容)")

    stats = store.stats(NS)
    store.close()

    elapsed = (datetime.datetime.now() - start).total_seconds()
    print(f"\n✅ 完成 ({elapsed:.1f}s) → 命名空间 '{NS}': {stats['entities']}节点/{stats['relations']}边")
    return stats


if __name__ == "__main__":
    main()
