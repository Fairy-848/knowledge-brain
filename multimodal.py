"""
多模态知识摄入 — 抽象接口
支持: GLM-4V / Ollama LLaVA / OpenAI GPT-4V / 未来 DeepSeek 多模态
切换方式: config.py → MULTIMODAL_BACKEND = "glm" / "ollama" / "openai"
"""
import base64, os, json
import requests


def _encode_image(path: str) -> str:
    """图片 → base64 data URL"""
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    ext = os.path.splitext(path)[1].lower().replace(".", "")
    if ext == "jpg":
        ext = "jpeg"
    return f"data:image/{ext};base64,{b64}"


def analyze_image(image_path: str, question: str = "请详细描述这张图片中的内容。",
                  backend: str = None) -> str:
    """
    分析单张图片，返回文字描述。
    backend: "glm" | "ollama" | "openai"，不传则用 config 默认值
    """
    from config import MULTIMODAL_BACKEND
    backend = backend or MULTIMODAL_BACKEND

    if backend == "glm":
        return _glm_vision(image_path, question)
    elif backend == "ollama":
        return _ollama_vision(image_path, question)
    elif backend == "openai":
        return _openai_vision(image_path, question)
    else:
        raise ValueError(f"不支持的多模态后端: {backend}，可选: glm / ollama / openai")


# ── GLM-4V 后端 ──────────────────────────

def _glm_vision(image_path: str, question: str) -> str:
    """智谱 GLM-4V API（模型: glm-5v-turbo）"""
    from config import GLM_API_KEY, GLM_MODEL

    if not GLM_API_KEY:
        raise RuntimeError("GLM_API_KEY 未配置，请设置环境变量或 .env 文件")

    data_url = _encode_image(image_path)

    resp = requests.post(
        "https://open.bigmodel.cn/api/paas/v4/chat/completions",
        headers={"Authorization": f"Bearer {GLM_API_KEY}"},
        json={
            "model": GLM_MODEL,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text", "text": question},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ]
            }],
            "max_tokens": 1024,
        },
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


# ── Ollama LLaVA 后端 ─────────────────────

def _ollama_vision(image_path: str, question: str) -> str:
    """本地 Ollama + LLaVA 模型"""
    from config import OLLAMA_BASE_URL, OLLAMA_MODEL

    data_url = _encode_image(image_path)

    resp = requests.post(
        f"{OLLAMA_BASE_URL}/api/generate",
        json={
            "model": OLLAMA_MODEL,
            "prompt": question,
            "images": [data_url.split(",", 1)[1]],  # 只取 base64 部分
            "stream": False,
        },
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["response"]


# ── OpenAI GPT-4V 后端 ────────────────────

def _openai_vision(image_path: str, question: str) -> str:
    """OpenAI GPT-4V（或兼容接口）"""
    from config import OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_VISION_MODEL

    data_url = _encode_image(image_path)

    resp = requests.post(
        f"{OPENAI_BASE_URL}/chat/completions",
        headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
        json={
            "model": OPENAI_VISION_MODEL,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text", "text": question},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ]
            }],
            "max_tokens": 1024,
        },
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


# ── 便捷函数 ─────────────────────────────

def ingest_image(image_path: str, namespace: str = "默认") -> dict:
    """
    图片知识入库：分析图片 → 提取知识 → 存入 Kuzu 图谱
    """
    desc = analyze_image(image_path, "详细描述这张图片中的内容、结构、关键信息。")

    # 用 DeepSeek 从描述中提取结构化知识
    from config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, LLM_MODEL
    resp = requests.post(
        f"{DEEPSEEK_BASE_URL}/chat/completions",
        headers={"Authorization": f"Bearer {DEEPSEEK_API_KEY}"},
        json={
            "model": LLM_MODEL,
            "messages": [{
                "role": "user",
                "content": f"从以下图片描述中提取关键实体和概念（JSON格式，entity+description）：\n\n{desc}"
            }],
            "max_tokens": 1000,
        },
        timeout=60,
    )
    result = resp.json()["choices"][0]["message"]["content"]

    # 存入图谱
    from graph_store import GraphStore
    store = GraphStore()
    entities_added = 0
    try:
        data = json.loads(result.strip().split("```json")[1].split("```")[0]
                         if "```json" in result else result.strip())
        for item in data if isinstance(data, list) else data.get("entities", []):
            store.upsert_entity(
                name=item.get("entity", item.get("name", "unknown")),
                etype=item.get("type", "概念"),
                description=item.get("description", ""),
                source=f"图片: {os.path.basename(image_path)}",
                namespace=namespace,
            )
            entities_added += 1
    except Exception as e:
        print(f"[多模态入库] 解析失败: {e}")

    store.close()
    return {"description": desc, "entities_added": entities_added}


# ── 测试 ─────────────────────────────────
if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("用法: python multimodal.py <图片路径> [命名空间]")
        sys.exit(1)

    result = ingest_image(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "默认")
    print(json.dumps(result, ensure_ascii=False, indent=2))
