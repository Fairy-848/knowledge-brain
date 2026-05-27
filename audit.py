"""
DeepSeek 知识审核流水线
定期巡检知识库：矛盾检测、语义去重、关系补全
"""
import os
import json
import re
from typing import List, Dict

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from config import LLM_MODEL, DEEPSEEK_BASE_URL
from graph_store import GraphStore

from config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, LLM_MODEL, LLM_MODEL_FAST


def get_llm(model: str = LLM_MODEL):
    """获取 LLM 客户端实例"""
    return ChatOpenAI(
        model=model,
        openai_api_key=DEEPSEEK_API_KEY,
        openai_api_base=DEEPSEEK_BASE_URL,
        temperature=0.0,
    )


def check_contradictions() -> List[Dict]:
    """检测知识库中的逻辑矛盾"""
    store = GraphStore()
    llm = get_llm()

    # 1. 获取所有实体间的关系
    all_relations = store.query(
        "MATCH (a:Entity)-[r:RELATES]->(b:Entity) "
        "RETURN a.name, a.description, r.relation, b.name, b.description "
        "LIMIT 200"
    )

    if not all_relations:
        store.close()
        return []

    # 2. 构造审核提示词
    kb_snapshot = []
    for rel in all_relations:
        kb_snapshot.append(
            f"({rel[0]}) --[{rel[2]}]--> ({rel[3]})"
        )

    prompt = f"""你是知识库审核专家。检查以下知识图谱是否有逻辑矛盾或语义重复：

知识库片段（{len(kb_snapshot)} 条关系）：
{chr(10).join(kb_snapshot[:100])}

请找出：
1. 矛盾关系（两个关系互相冲突）
2. 语义重复（不同名字但含义相同的实体）

输出 JSON：
{{"contradictions": [{{"item1": "...", "item2": "...", "reason": "..."}}],
 "duplicates": [{{"entity1": "...", "entity2": "...", "suggestion": "合并"}}],
 "suggestions": ["建议1", "建议2"]}}
只输出 JSON"""

    try:
        msg = [HumanMessage(content=prompt)]
        response = llm.invoke(msg)
        content = response.content.strip()
        content = re.sub(r'^```(?:json)?\s*', '', content)
        content = re.sub(r'\s*```$', '', content)
        result = json.loads(content)
    except Exception as e:
        result = {"contradictions": [], "duplicates": [], "error": str(e)}

    store.close()
    return result


def derive_new_relations() -> List[Dict]:
    """基于已有知识推理新关联（举一反三）"""
    store = GraphStore()
    llm = get_llm()

    # 随机取一批实体（Kuzu 无 RAND，取全部后用 Python 抽样）
    import random
    all_entities = store.query(
        "MATCH (e:Entity) RETURN e.name, e.type, e.description"
    )
    entities = random.sample(all_entities, min(30, len(all_entities))) if all_entities else []

    if not entities:
        store.close()
        return []

    kb_snapshot = [f"- [{e[1]}] {e[0]}: {str(e[2])[:200]}" for e in entities]

    prompt = f"""你是知识推理专家。基于以下知识片段，推理出新的跨概念关联：

{chr(10).join(kb_snapshot)}

请推理 3-5 个新关系（跨不同概念的关联），输出 JSON：
{{"new_relations": [
  {{"from": "实体A", "to": "实体B", "relation": "新关系", "reason": "推理依据"}}
]}}
只输出 JSON"""

    try:
        msg = [HumanMessage(content=prompt)]
        response = llm.invoke(msg)
        content = response.content.strip()
        content = re.sub(r'^```(?:json)?\s*', '', content)
        content = re.sub(r'\s*```$', '', content)
        result = json.loads(content)
    except Exception as e:
        result = {"new_relations": [], "error": str(e)}

    store.close()
    return result


def full_audit() -> dict:
    """全库审核：矛盾检测 + 关系推理"""
    print("[审核] 开始知识库审核...")

    print("[审核] 第1步：矛盾检测...")
    contradictions = check_contradictions()

    print("[审核] 第2步：推理新关联...")
    new_rels = derive_new_relations()

    return {
        "contradictions": contradictions,
        "new_relations": new_rels,
        "audit_time": __import__('datetime').datetime.now().isoformat()
    }


if __name__ == "__main__":
    result = full_audit()
    print(json.dumps(result, ensure_ascii=False, indent=2))
