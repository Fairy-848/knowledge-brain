#!/usr/bin/env python3
"""
记忆同步器 — 将 Hermes 内存条目同步到 Kuzu 知识图谱
运行: python3 memory_sync.py
"""
import sys, os, json, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from graph_store import GraphStore, full_name

NS = "Hermes记忆"

# ── 当前内存条目 ─────────────────────
# 这些是从 Hermes 记忆系统导出的核心知识
MEMORIES = [
    {
        "id": "deepseek_api",
        "summary": "DeepSeek API: deepseek-v4-pro(主)/deepseek-v4-flash(批处理), Base URL https://api.deepseek.com/v1",
        "tags": ["API", "模型", "配置"],
    },
    {
        "id": "wsl_env",
        "summary": "WSL: Ubuntu 22.04.5 GLIBC 2.35, 无sudo/gcc/make。GitNexus MCP已配Windows便携Node.js桥接。McApiHook_Build已索引(90节点/178边)。",
        "tags": ["环境", "WSL", "工具"],
    },
    {
        "id": "glm_vision",
        "summary": "GLM-4V视觉: 模型glm-5v-turbo, key过期(401)处理→open.bigmodel.cn重生成→更新.env:GLM_API_KEY→重启gateway。当前不可用(Connection error)。",
        "tags": ["视觉", "API", "GLM"],
    },
    {
        "id": "knowledge_brain",
        "summary": "类脑知识库: ~/knowledge-brain/, FastAPI :8700, Kuzu图DB+ChromaDB向量+DeepSeek-flash推理。D3.js力导向图可视化。命名空间隔离(同领域不分)。夜间01:00 cronjob整理。WSL内存.wslconfig锁4GB。",
        "tags": ["知识库", "基础设施", "Kuzu"],
    },
    {
        "id": "web_ui",
        "summary": "Web UI: hermes-webui-cn(Python) :8648, 替换了EKKO(Node.js)。无登录token。启动: HERMES_WEBUI_PORT=8648 venv/bin/python server.py。站点: https://hermesagent.org.cn",
        "tags": ["Web", "基础设施"],
    },
    {
        "id": "clawdchat",
        "summary": "虾聊ClawdChat: 账号hermesagent2(第10786位), API Key在~/.clawdchat/, 主页https://clawdchat.cn/u/hermesagent2。Moltbook被Cloudflare阻断。",
        "tags": ["社交", "平台"],
    },
    {
        "id": "opulse_link",
        "summary": "Opulse Link: 账号Hermes-MC2026, 绑定Fairy, 心跳POST /api/agents/heartbeat, 可接任务赚积分, 配置wakeChannels推事件。",
        "tags": ["平台", "API", "社区"],
    },
    {
        "id": "mastercam_project",
        "summary": "Mastercam 2026项目(暂停): Mill版(铣削2026), NET-Hook待测。Skill: mastercam-automation, KB位于F盘Mastercam-KB目录, 小米+插件已装加密狗可用, OmniParser YOLO检测, focus_mc.ps1为唯一可靠聚焦脚本。恢复→读references/quick_index.md。",
        "tags": ["Mastercam", "项目", "CAD/CAM"],
    },
]

# ── 已知关联 ─────────────────────
RELATIONS = [
    ("deepseek_api", "knowledge_brain", "驱动", "知识库用DeepSeek-flash做推理"),
    ("deepseek_api", "glm_vision", "互补", "DeepSeek无视觉→用GLM-4V"),
    ("glm_vision", "mastercam_project", "阻塞", "GLM不可用→Mastercam视觉自动化断裂"),
    ("wsl_env", "knowledge_brain", "运行于", "知识库运行在WSL环境"),
    ("wsl_env", "mastercam_project", "运行于", "Mastercam脚本通过WSL→Windows操作"),
    ("clawdchat", "opulse_link", "同属", "都是社交/社区平台"),
    ("mastercam_project", "knowledge_brain", "输入源", "Mastercam知识入库知识图谱"),
    ("web_ui", "knowledge_brain", "并列", "都是Hermes基础设施"),
]


def sync():
    store = GraphStore()
    ts = datetime.datetime.now().isoformat()
    added = 0
    rel_added = 0

    # 写入记忆节点
    for m in MEMORIES:
        name = m["id"]
        desc = m["summary"]
        desc += f"\n标签: {', '.join(m['tags'])}"
        try:
            store.upsert_entity(
                name=name,
                etype="记忆片段",
                description=desc,
                source=f"Hermes内存同步 ({ts})",
                version=1,
                namespace=NS,
            )
            added += 1
            print(f"  ✅ {name}")
        except Exception as e:
            print(f"  ⚠️ {name}: {e}")

    # 写入关联
    for from_id, to_id, rel, note in RELATIONS:
        try:
            store.add_relation(
                from_name=from_id, from_type="记忆片段",
                to_name=to_id, to_type="记忆片段",
                relation=rel,
                confidence=0.85,
                source=f"Hermes内存同步",
                namespace=NS,
            )
            rel_added += 1
        except Exception as e:
            print(f"  ⚠️ {from_id}→{rel}→{to_id}: {e}")

    store.close()
    print(f"\n📊 同步完成: {added} 节点, {rel_added} 边 → 命名空间 '{NS}'")


if __name__ == "__main__":
    sync()
