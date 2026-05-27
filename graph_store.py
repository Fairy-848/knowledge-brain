"""
图数据库封装 — 基于 Kuzu 嵌入式图数据库
支持命名空间隔离：实体名 = 命名空间::实际名称
Kuzu 0.11 Cypher 兼容子集
"""
import kuzu
from config import KUZU_PATH

NS_SEP = "::"  # 命名空间分隔符


def full_name(namespace: str, name: str) -> str:
    """拼接命名空间和实体名"""
    return f"{namespace}{NS_SEP}{name}"


def parse_name(full: str) -> tuple:
    """解析实体全名 → (命名空间, 实体名)"""
    if NS_SEP in full:
        ns, name = full.split(NS_SEP, 1)
        return ns, name
    return "默认", full


class GraphStore:
    """Kuzu 图数据库封装类"""

    def __init__(self, db_path: str = KUZU_PATH):
        self.db_path = db_path
        self.db = kuzu.Database(db_path)
        self.conn = kuzu.Connection(self.db)
        self._init_schema()

    def _init_schema(self):
        """初始化图数据库模式（节点表 + 关系表）"""
        try:
            self.conn.execute(
                "CREATE NODE TABLE Entity(name STRING, type STRING, "
                "description STRING, source STRING, version INT64, "
                "created_at STRING, PRIMARY KEY(name))"
            )
        except Exception:
            pass  # 表已存在则跳过
        try:
            self.conn.execute(
                "CREATE REL TABLE RELATES(FROM Entity TO Entity, "
                "relation STRING, confidence DOUBLE, source STRING, "
                "created_at STRING)"
            )
        except Exception:
            pass  # 表已存在则跳过

    # ── 写入操作 ──────────────────────────

    def upsert_entity(self, name: str, etype: str, description: str = "",
                      source: str = "", version: int = 1,
                      namespace: str = "默认"):
        """插入新实体（已存在则跳过）。name 会自动加上命名空间前缀"""
        import datetime
        fname = full_name(namespace, name)
        ts = datetime.datetime.now().isoformat()
        # 检查实体是否已存在
        existing = self.query(
            "MATCH (e:Entity) WHERE e.name = $name RETURN e.name",
            {"name": fname}
        )
        if existing:
            return
        desc_esc = description.replace("'", "''")
        src_esc = source.replace("'", "''")
        self.conn.execute(
            f"CREATE (e:Entity {{name: '{fname}', type: '{etype}', "
            f"description: '{desc_esc}', source: '{src_esc}', "
            f"version: {version}, created_at: '{ts}'}})"
        )
        self.conn.execute(
            "MATCH (e:Entity) WHERE e.name = $name "
            "SET e.version = $ver, e.created_at = $ts",
            {"name": fname, "ver": version, "ts": ts}
        )

    def add_relation(self, from_name: str, from_type: str,
                     to_name: str, to_type: str,
                     relation: str, confidence: float = 1.0,
                     source: str = "",
                     namespace: str = "默认"):
        """在两个实体之间添加关系（自动加命名空间前缀）"""
        import datetime
        fn = full_name(namespace, from_name)
        tn = full_name(namespace, to_name)
        ts = datetime.datetime.now().isoformat()
        try:
            self.conn.execute(
                "MATCH (a:Entity), (b:Entity) "
                "WHERE a.name = $fn AND b.name = $tn "
                "CREATE (a)-[:RELATES {relation: $rel, confidence: $conf, "
                "source: $src, created_at: $ts}]->(b)",
                {"fn": fn, "tn": tn,
                 "rel": relation, "conf": confidence,
                 "src": source, "ts": ts}
            )
        except Exception as e:
            print(f"[图谱] 添加关系失败: {e}")

    # ── 查询操作 ──────────────────────────

    def query(self, cypher: str, params: dict = None):
        """执行原始 Cypher 查询"""
        result = self.conn.execute(cypher, params or {})
        rows = []
        while result.has_next():
            rows.append(result.get_next())
        return rows

    def _ns_prefix(self, namespace: str = None) -> str:
        """生成命名空间前缀过滤字符串"""
        if namespace is None:
            return ""
        return f"{namespace}{NS_SEP}"

    def search_entity(self, keyword: str, limit: int = 10,
                      namespace: str = None):
        """关键词搜索实体（支持命名空间过滤）"""
        prefix = self._ns_prefix(namespace)
        all_rows = self.query(
            "MATCH (e:Entity) RETURN e.name, e.type, e.description "
            "ORDER BY e.name"
        )
        tokens = keyword.lower().split()
        matched = []
        for r in all_rows:
            full = str(r[0])
            # 命名空间过滤
            if prefix and not full.startswith(prefix):
                continue
            name_lower = full.lower()
            desc_lower = str(r[2]).lower() if r[2] else ""
            if any(t in name_lower or t in desc_lower for t in tokens):
                matched.append(r)
            elif name_lower in keyword.lower():
                matched.append(r)
        return matched[:limit]

    def get_neighbors(self, name: str, depth: int = 1,
                      namespace: str = None):
        """获取指定实体的邻居节点"""
        fname = full_name(namespace, name) if namespace else name
        if depth == 1:
            return self.query(
                "MATCH (a:Entity)-[r:RELATES]->(b:Entity) "
                "WHERE a.name = $name "
                "RETURN a.name, r.relation, b.name, b.type, b.description "
                "LIMIT 50",
                {"name": fname}
            )
        results = []
        visited = {fname}
        current = [fname]
        for _ in range(depth):
            next_names = []
            for n in current:
                rows = self.query(
                    "MATCH (a:Entity)-[r:RELATES]->(b:Entity) "
                    "WHERE a.name = $name "
                    "RETURN a.name, r.relation, b.name, b.type, b.description "
                    "LIMIT 30",
                    {"name": n}
                )
                for row in rows:
                    results.append(row)
                    if row[2] not in visited:
                        visited.add(row[2])
                        next_names.append(row[2])
            current = next_names
        return results

    def list_namespaces(self) -> list:
        """列出所有命名空间及其统计"""
        all_entities = self.query(
            "MATCH (e:Entity) RETURN e.name"
        )
        ns_count = {}
        for r in all_entities:
            ns, _ = parse_name(str(r[0]))
            ns_count[ns] = ns_count.get(ns, 0) + 1
        return [{"命名空间": ns, "实体数": cnt}
                for ns, cnt in sorted(ns_count.items())]

    def stats(self, namespace: str = None) -> dict:
        """获取知识库统计信息"""
        if namespace:
            prefix = self._ns_prefix(namespace)
            # 手动过滤计数（Kuzu 不支持 LIKE）
            all_names = self.query("MATCH (e:Entity) RETURN e.name")
            entity_count = sum(1 for r in all_names
                             if str(r[0]).startswith(prefix))
            relations = self.query(
                "MATCH (a:Entity)-[r:RELATES]->(b:Entity) "
                "RETURN a.name"
            )
            rel_count = sum(1 for r in relations
                          if str(r[0]).startswith(prefix))
            return {"entities": entity_count, "relations": rel_count}

        nodes = self.query("MATCH (e:Entity) RETURN count(e)")
        edges = self.query("MATCH ()-[r:RELATES]->() RETURN count(r)")
        return {
            "entities": nodes[0][0] if nodes else 0,
            "relations": edges[0][0] if edges else 0
        }

    def get_entities_by_ns(self, namespace: str = "默认") -> list:
        """获取某命名空间下的所有实体"""
        prefix = self._ns_prefix(namespace)
        all_rows = self.query(
            "MATCH (e:Entity) RETURN e.name, e.type, e.description "
            "ORDER BY e.name"
        )
        return [r for r in all_rows if str(r[0]).startswith(prefix)]

    def close(self):
        """关闭数据库连接"""
        self.conn.close()
        self.db.close()
