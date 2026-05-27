"""
类脑知识库 - 配置文件
双配置: lite(4GB) / full(GPU服务器)
API Key 优先级：环境变量 > knowledge-brain/.env > Hermes .env
"""
import os

# ── 加载 .env ──────────────────────────
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
    load_dotenv(os.path.expanduser("~/.hermes/profiles/mastercam/.env"))
except ImportError:
    pass

# ── 运行配置 ───────────────────────────
PROFILE = os.getenv("KB_PROFILE", "lite")  # "lite" | "full"

# ── DeepSeek API ────────────────────────
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"

# ── 配置表：Lite vs Full ───────────────
PROFILES = {
    "lite": {
        "evolve_interval_sec": 86400,     # 每天演化一次（夜间批处理）
        "embedding_model": None,          # 不使用embedding（关键词匹配）
        "vector_search": "keyword",       # 关键词简单匹配
        "max_graph_nodes": 10000,         # 图谱节点上限
        "llm_model": "deepseek-v4-flash", # 便宜模型
        "llm_max_tokens": 2000,
        "chunk_size": 2000,
        "chunk_overlap": 200,
        "description": "4GB WSL / 树莓派 — 轻量级知识脑",
    },
    "full": {
        "evolve_interval_sec": 300,       # 每5分钟增量演化
        "embedding_model": "text-embedding-3-large",  # OpenAI兼容
        "vector_search": "semantic",      # 语义向量搜索
        "max_graph_nodes": 100000,        # 10万节点
        "llm_model": "deepseek-v4-pro",   # 强模型推理
        "llm_max_tokens": 8000,
        "chunk_size": 4000,
        "chunk_overlap": 400,
        "description": "GPU服务器 — 企业级知识脑",
    },
}

CFG = PROFILES.get(PROFILE, PROFILES["lite"])

# ── 导出配置 ───────────────────────────
LLM_MODEL = CFG["llm_model"]
LLM_MODEL_FAST = CFG["llm_model"]
MAX_LLM_TOKENS = CFG["llm_max_tokens"]
CHUNK_SIZE = CFG["chunk_size"]
CHUNK_OVERLAP = CFG["chunk_overlap"]
EVOLVE_INTERVAL_SEC = CFG["evolve_interval_sec"]

# ── Kuzu 图数据库 ───────────────────────
KUZU_PATH = os.path.join(os.path.dirname(__file__), "data", "kuzu_db")

# ── ChromaDB 向量存储 ───────────────────
CHROMA_PATH = os.path.join(os.path.dirname(__file__), "data", "chroma")

# ── 文档目录 ────────────────────────────
DOCS_PATH = os.path.join(os.path.dirname(__file__), "docs")

# ── 服务配置 ────────────────────────────
API_HOST = "127.0.0.1"
API_PORT = int(os.getenv("API_PORT", "8700"))

# ── 多模态配置 ─────────────────────────
MULTIMODAL_BACKEND = os.getenv("MULTIMODAL_BACKEND", "glm")  # glm | ollama | openai

# GLM-4V（智谱，默认）
GLM_API_KEY = os.getenv("GLM_API_KEY", "")
GLM_MODEL = os.getenv("GLM_MODEL", "glm-5v-turbo")

# Ollama LLaVA（本地）
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llava:7b")

# OpenAI GPT-4V
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
OPENAI_VISION_MODEL = os.getenv("OPENAI_VISION_MODEL", "gpt-4o")

# ── 处理参数 ────────────────────────────
MAX_LLM_CALLS_PER_RUN = 50 if PROFILE == "lite" else 500

# ── 启动信息 ────────────────────────────
if __name__ == "__main__":
    print(f"配置: {PROFILE} ({CFG['description']})")
    for k, v in CFG.items():
        print(f"  {k}: {v}")
