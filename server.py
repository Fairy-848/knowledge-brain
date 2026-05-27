"""
类脑知识库 — FastAPI 查询服务
提供 Hermes 可调用的 HTTP API
"""
import os
import sys

from fastapi import FastAPI, HTTPException, Query, UploadFile, File as FastAPIFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import API_HOST, API_PORT
from graph_store import GraphStore
from vector_store import VectorStore

app = FastAPI(
    title="🧠 类脑知识库",
    description="""基于图数据库的 AI 知识库系统。

**核心能力：**
- 📚 自动消化 PDF/文档，拆解为知识图谱
- 🔗 实体关联查询，展开关系网络
- 🔍 混合检索：图谱匹配 + 语义搜索
- 🧠 AI 逻辑审核，发现矛盾、推导新知
""",
    version="0.1.0",
    openapi_tags=[
        {"name": "系统", "description": "服务状态与统计信息"},
        {"name": "查询", "description": "知识检索：图谱匹配 + 语义搜索"},
        {"name": "编辑", "description": "手动增删知识点与关系"},
        {"name": "入库", "description": "[📤 拖放上传知识文件 →](/upload-page)"},
        {"name": "可视化",
         "description": "[🕸️ 打开知识图谱可视化 →](/visual)"},
    ]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── 静态文件 ──────────────────────────
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse

# ── 数据模型 ──────────────────────────

class 查询请求(BaseModel):
    """知识查询请求"""
    问题: str = Field(..., description="自然语言问题", example="Mastercam怎么用")
    返回数量: int = Field(10, description="最多返回几条结果", ge=1, le=50)
    命名空间: str = Field(None, description="限定领域（如'数控'），留空则搜全部")


class 入库请求(BaseModel):
    """文档入库请求"""
    文件路径: str = Field(..., description="PDF 文件的完整路径", example="/home/hermes/docs/机械设计.pdf")
    来源标签: str = Field("", description="文档来源名称，如「机械设计手册」")
    命名空间: str = Field("默认", description="知识领域，如'数控'、'机械'，用于隔离不同领域")


# ── API 端点 ──────────────────────────

@app.get("/", tags=["系统"], summary="服务信息", response_class=HTMLResponse)
def 首页():
    """导航首页"""
    return HTMLResponse(content="""
<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="UTF-8"><title>🧠 类脑知识库</title>
<style>
body { background:#0d1117; color:#c9d1d9; font-family:system-ui,sans-serif; display:flex; flex-direction:column; align-items:center; justify-content:center; min-height:100vh; margin:0; }
h1 { font-size:36px; margin:0 0 8px; }
p.sub { color:#8b949e; margin:0 0 40px; }
.cards { display:flex; gap:16px; flex-wrap:wrap; justify-content:center; }
.card { background:#161b22; border:1px solid #30363d; border-radius:12px; padding:24px 32px; width:240px; text-align:center; transition:border-color .2s, transform .2s; cursor:pointer; color:inherit; text-decoration:none; }
.card:hover { border-color:#58a6ff; transform:translateY(-2px); }
.card .icon { font-size:40px; margin-bottom:12px; }
.card .title { font-size:18px; font-weight:600; margin-bottom:8px; }
.card .desc { font-size:13px; color:#8b949e; }
</style>
</head>
<body>
<h1>🧠 类脑知识库</h1>
<p class="sub">v0.1.0 · 运行中</p>
<div class="cards">
  <a class="card" href="/visual">
    <div class="icon">🕸️</div>
    <div class="title">知识图谱</div>
    <div class="desc">力导向可视化 · 拖拽探索</div>
  </a>
  <a class="card" href="/docs">
    <div class="icon">📖</div>
    <div class="title">API 文档</div>
    <div class="desc">Swagger · 调试接口</div>
  </a>
  <a class="card" href="/health">
    <div class="icon">💚</div>
    <div class="title">健康检查</div>
    <div class="desc">数据库状态</div>
  </a>
</div>
</body>
</html>
""")


@app.get("/health", tags=["系统"], summary="健康检查")
def 健康检查(命名空间: str = None):
    """检查数据库连接和统计信息"""
    store = GraphStore()
    stats = store.stats(命名空间)
    ns_list = store.list_namespaces()
    store.close()
    return {"状态": "正常", "实体数": stats["entities"], "关系数": stats["relations"],
            "命名空间": ns_list}


@app.get("/stats", tags=["系统"], summary="知识库统计")
def 统计(命名空间: str = None):
    """查看知识库中有多少实体和关系"""
    store = GraphStore()
    s = store.stats(命名空间)
    store.close()
    return {"实体总数": s["entities"], "关系总数": s["relations"]}


@app.get("/namespaces", tags=["系统"], summary="命名空间列表")
def 命名空间列表():
    """列出所有命名空间及其实体数量"""
    store = GraphStore()
    ns = store.list_namespaces()
    store.close()
    return {"命名空间": ns}


@app.post("/query", tags=["查询"], summary="智能查询（图谱+语义）")
def 知识查询(req: 查询请求):
    """输入自然语言问题，系统会从知识图谱中查找相关实体及其关联关系"""
    store = GraphStore()
    vs = VectorStore()

    vec_results = vs.search(req.问题, limit=req.返回数量)
    entities = store.search_entity(req.问题, req.返回数量, namespace=req.命名空间)

    neighbors = []
    if entities and len(entities) > 0:
        first_entity = entities[0]
        name = first_entity[0] if hasattr(first_entity, '__getitem__') else str(first_entity)
        neighbors = store.get_neighbors(str(name), depth=1, namespace=req.命名空间)

    store.close()

    return {
        "你的问题": req.问题,
        "语义匹配": [
            {"内容片段": v["content"][:300], "相关度": round(v["score"], 3),
             "来源": v["metadata"].get("source", "")}
            for v in vec_results
        ],
        "图谱实体": [
            {"名称": str(e[0]), "类型": str(e[1]), "描述": str(e[2])}
            for e in entities
        ],
        "关联关系": [
            {"起点": str(n[0]), "关系": str(n[1]), "终点": str(n[2]),
             "终点类型": str(n[3]), "终点描述": str(n[4])}
            for n in neighbors[:20]
        ],
        "实体命中": len(entities),
        "语义命中": len(vec_results)
    }


@app.get("/search", tags=["查询"], summary="关键词搜索")
def 搜索(关键词: str = Query(..., description="要搜索的关键词", example="Mastercam"),
         数量: int = Query(10, description="返回数量"),
         命名空间: str = Query(None, description="限定领域")):
    """在知识图谱中搜索包含指定关键词的实体"""
    store = GraphStore()
    results = store.search_entity(关键词, 数量, namespace=命名空间)
    store.close()
    return {
        "搜索词": 关键词,
        "命名空间": 命名空间,
        "结果": [
            {"名称": str(r[0]), "类型": str(r[1]), "描述": str(r[2])}
            for r in results
        ]
    }


class 添加实体(BaseModel):
    """手动添加知识点"""
    名称: str = Field(..., description="实体/概念名称", example="数控机床")
    类型: str = Field("概念", description="分类：概念/人物/方法/工具/术语", example="工具")
    描述: str = Field("", description="详细说明")
    来源: str = Field("", description="知识来源")
    命名空间: str = Field("默认", description="知识领域")


class 添加关系(BaseModel):
    """手动添加关系"""
    起点: str = Field(..., description="起始实体名称", example="Mastercam")
    终点: str = Field(..., description="目标实体名称", example="CNC加工")
    关系: str = Field(..., description="关系描述", example="用于编程")
    置信度: float = Field(1.0, description="0~1，越接近1越可信")
    命名空间: str = Field("默认", description="知识领域")


@app.post("/entity", tags=["编辑"], summary="添加知识点")
def 添加知识点(req: 添加实体):
    """手动向知识库添加一个实体/概念"""
    store = GraphStore()
    store.upsert_entity(req.名称, req.类型, req.描述, req.来源, namespace=req.命名空间)
    store.close()
    return {"状态": "已添加", "实体": req.名称, "命名空间": req.命名空间}


@app.post("/relation", tags=["编辑"], summary="添加关系")
def 添加关系(req: 添加关系):
    """在两个实体之间建立关系"""
    store = GraphStore()
    store.add_relation(req.起点, "概念", req.终点, "概念",
                       req.关系, req.置信度, namespace=req.命名空间)
    store.close()
    return {"状态": "已添加", "关系": f"{req.起点} → {req.关系} → {req.终点}",
            "命名空间": req.命名空间}


@app.post("/ingest", tags=["入库"], summary="导入PDF文档")
def 导入文档(req: 入库请求):
    """上传 PDF 文件路径，系统会自动提取文本、拆解知识点、构建知识图谱"""
    from ingest import ingest_pdf

    if not os.path.exists(req.文件路径):
        raise HTTPException(404, f"文件不存在: {req.文件路径}")

    try:
        result = ingest_pdf(req.文件路径, req.来源标签, namespace=req.命名空间)
        return {"状态": "入库完成", **result}
    except Exception as e:
        raise HTTPException(500, f"入库失败: {str(e)}")


@app.post("/upload", tags=["入库"], summary="拖放上传文件并入库")
async def 上传文件(文件: UploadFile = FastAPIFile(...), 来源标签: str = "",
                命名空间: str = "默认"):
    """拖放 PDF/TXT 文件到这里，自动提取知识并构建图谱"""
    from ingest import ingest_pdf, extract_text_from_pdf, chunk_text, extract_with_deepseek
    import tempfile, shutil

    # 检查文件类型
    fname = 文件.filename or "unknown"
    if not fname.lower().endswith(('.pdf', '.txt', '.md')):
        raise HTTPException(400, f"暂不支持此格式: {fname}，请上传 PDF/TXT/MD")

    # 保存到临时文件
    suffix = os.path.splitext(fname)[1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        shutil.copyfileobj(文件.file, tmp)
        tmp_path = tmp.name

    try:
        if fname.lower().endswith('.pdf'):
            result = ingest_pdf(tmp_path, 来源标签 or fname)
        else:
            # TXT/MD 直接读取
            with open(tmp_path, 'r', encoding='utf-8', errors='replace') as f:
                text = f.read()
            # 简易入库：分块提取
            store = GraphStore()
            chunks = chunk_text(text)
            total_e, total_r = 0, 0
            for chunk in chunks[:50]:  # 限制块数
                data = extract_with_deepseek(chunk)
                for ent in data.get("entities", []):
                    store.upsert_entity(ent["name"], ent.get("type", "概念"),
                                       chunk[:500], 来源标签 or fname)
                    total_e += 1
                for rel in data.get("relations", []):
                    store.add_relation(rel["from"], "概念", rel["to"], "概念",
                                      rel["relation"], source=来源标签 or fname)
                    total_r += 1
            stats = store.stats()
            store.close()
            result = {"entities_added": total_e, "relations_added": total_r,
                     "total_entities": stats["entities"], "total_relations": stats["relations"]}
    finally:
        os.unlink(tmp_path)

    return {"状态": "入库完成", "文件名": fname, **result}


@app.get("/upload-page", tags=["入库"], summary="拖放上传页面", response_class=HTMLResponse)
def 上传页面():
    """打开拖放上传页面"""
    return HTMLResponse(content="""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>📤 知识入库 — 拖放上传</title>
<style>
* { margin:0; padding:0; box-sizing:border-box; }
body { background:#0d1117; color:#c9d1d9; font-family:system-ui,sans-serif; min-height:100vh; display:flex; flex-direction:column; align-items:center; justify-content:center; }
h1 { color:#58a6ff; margin-bottom:8px; }
p.sub { color:#8b949e; margin-bottom:32px; }
.drop-zone { width:520px; height:220px; border:2px dashed #30363d; border-radius:16px; display:flex; flex-direction:column; align-items:center; justify-content:center; transition:border-color .3s, background .3s; cursor:pointer; position:relative; }
.drop-zone.drag-over { border-color:#58a6ff; background:rgba(88,166,255,0.06); }
.drop-zone .icon { font-size:56px; margin-bottom:12px; }
.drop-zone .text { font-size:18px; color:#8b949e; }
.drop-zone .hint { font-size:13px; color:#484f58; margin-top:8px; }
#file-input { display:none; }
.source-row { margin-top:20px; display:flex; gap:12px; align-items:center; }
.source-row input { background:#161b22; border:1px solid #30363d; border-radius:8px; padding:8px 14px; color:#c9d1d9; font-size:14px; width:260px; outline:none; }
.source-row input:focus { border-color:#58a6ff; }
.source-row label { color:#8b949e; font-size:14px; }
#status { margin-top:20px; padding:12px 24px; border-radius:8px; font-size:14px; display:none; }
#status.uploading { display:block; background:#161b22; border:1px solid #30363d; color:#d2a8ff; }
#status.success { display:block; background:#0d3320; border:1px solid #238636; color:#7ee787; }
#status.error { display:block; background:#3d1111; border:1px solid #da3633; color:#f85149; }
.back-link { position:absolute; top:20px; left:24px; color:#8b949e; text-decoration:none; font-size:14px; }
.back-link:hover { color:#58a6ff; }
</style>
</head>
<body>
<a class="back-link" href="/docs">← API 文档</a>
<h1>📤 知识入库</h1>
<p class="sub">拖放 PDF / TXT / MD 文件到这里，自动提取知识构建图谱</p>

<div class="drop-zone" id="drop-zone">
  <div class="icon">📂</div>
  <div class="text">拖放文件到这里</div>
  <div class="hint">或点击选择文件</div>
</div>
<input type="file" id="file-input" accept=".pdf,.txt,.md">

<div class="source-row">
  <label>来源标签：</label>
  <input type="text" id="source-label" placeholder="如：机械设计手册">
</div>

<div id="status"></div>

<script>
const dropZone = document.getElementById('drop-zone');
const fileInput = document.getElementById('file-input');
const statusEl = document.getElementById('status');
const sourceLabel = document.getElementById('source-label');

dropZone.addEventListener('click', () => fileInput.click());

dropZone.addEventListener('dragover', e => {
  e.preventDefault();
  dropZone.classList.add('drag-over');
});
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('drag-over'));
dropZone.addEventListener('drop', e => {
  e.preventDefault();
  dropZone.classList.remove('drag-over');
  const file = e.dataTransfer.files[0];
  if (file) uploadFile(file);
});
fileInput.addEventListener('change', () => {
  const file = fileInput.files[0];
  if (file) uploadFile(file);
});

async function uploadFile(file) {
  statusEl.className = 'uploading';
  statusEl.textContent = '⏳ 正在处理: ' + file.name + ' ...';

  const form = new FormData();
  form.append('文件', file);
  form.append('来源标签', sourceLabel.value.trim());

  try {
    const resp = await fetch('/upload', { method:'POST', body:form });
    const data = await resp.json();
    if (resp.ok) {
      statusEl.className = 'success';
      statusEl.innerHTML = `
        ✅ 入库完成！<br>
        📄 ${data['文件名']}<br>
        📍 新增实体: ${data['entities_added']} 个<br>
        🔗 新增关系: ${data['relations_added']} 条<br>
        📊 知识库总计: ${data['total_entities']} 实体, ${data['total_relations']} 关系<br>
        <a href="/visual" style="color:#7ee787">🕸️ 去知识图谱查看 →</a>
      `;
    } else {
      statusEl.className = 'error';
      statusEl.textContent = '❌ 入库失败: ' + (data.detail || JSON.stringify(data));
    }
  } catch(e) {
    statusEl.className = 'error';
    statusEl.textContent = '❌ 网络错误: ' + e.message;
  }
}
</script>
</body>
</html>
""")


# ── 可视化 ────────────────────────────

@app.get("/graph-data", tags=["可视化"], summary="获取完整图谱数据")
def 图谱数据():
    """返回所有实体和关系，供可视化前端使用"""
    store = GraphStore()
    nodes_raw = store.query(
        "MATCH (e:Entity) RETURN e.name, e.type, e.description, e.source"
    )
    links_raw = store.query(
        "MATCH (a:Entity)-[r:RELATES]->(b:Entity) "
        "RETURN a.name, r.relation, b.name, r.confidence"
    )
    store.close()

    nodes = []
    seen = set()
    for n in nodes_raw:
        name = str(n[0])
        if name not in seen:
            seen.add(name)
            nodes.append({
                "id": name,
                "name": name,
                "type": str(n[1]),
                "description": str(n[2])[:200] if n[2] else "",
                "source": str(n[3]) if len(n) > 3 and n[3] else ""
            })

    links = []
    for l in links_raw:
        links.append({
            "source": str(l[0]),
            "target": str(l[2]),
            "relation": str(l[1]),
            "confidence": float(l[3]) if l[3] else 1.0
        })

    return {"nodes": nodes, "links": links}


@app.get("/visual", tags=["可视化"], summary="知识图谱可视化", response_class=HTMLResponse)
def 可视化页面():
    """交互式知识图谱可视化 —— 力导向图"""
    return HTMLResponse(content="""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>🧠 类脑知识库 — 知识图谱</title>
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body { background: #0d1117; color: #c9d1d9; font-family: 'Segoe UI', system-ui, sans-serif; overflow: hidden; }
#header { position: absolute; top: 0; left: 0; right: 0; height: 50px; background: #161b22; border-bottom: 1px solid #30363d; display: flex; align-items: center; padding: 0 20px; z-index: 10; }
#header h1 { font-size: 18px; color: #58a6ff; }
#header .stats { margin-left: auto; font-size: 13px; color: #8b949e; }
#graph { width: 100vw; height: calc(100vh - 50px); margin-top: 50px; }
svg { width: 100%; height: 100%; }
.link { stroke: #30363d; stroke-opacity: 0.6; stroke-width: 1.5px; }
.link-label { fill: #8b949e; font-size: 10px; pointer-events: none; }
.node circle { stroke: #30363d; stroke-width: 2px; cursor: pointer; transition: stroke 0.2s; }
.node circle:hover { stroke: #58a6ff; stroke-width: 3px; }
.node text { fill: #c9d1d9; font-size: 11px; pointer-events: none; text-anchor: middle; }
.node .subtitle { fill: #8b949e; font-size: 9px; }
.tooltip { position: absolute; background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 14px 16px; max-width: 320px; pointer-events: none; opacity: 0; transition: opacity 0.2s; z-index: 100; font-size: 13px; line-height: 1.6; box-shadow: 0 8px 24px rgba(0,0,0,0.4); }
.tooltip.show { opacity: 1; }
.tooltip .name { color: #58a6ff; font-size: 15px; font-weight: 600; }
.tooltip .type { display: inline-block; background: #238636; color: #fff; padding: 1px 8px; border-radius: 10px; font-size: 11px; margin-left: 8px; }
.tooltip .desc { margin-top: 8px; color: #8b949e; }
.tooltip .rel-list { margin-top: 6px; }
.tooltip .rel-item { color: #7ee787; font-size: 12px; }
.legend { position: absolute; bottom: 20px; left: 20px; background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 12px 16px; z-index: 10; font-size: 12px; }
.legend-item { display: flex; align-items: center; margin: 4px 0; }
.legend-dot { width: 10px; height: 10px; border-radius: 50%; margin-right: 8px; }
.loading { position: absolute; top: 50%; left: 50%; transform: translate(-50%,-50%); color: #8b949e; font-size: 18px; z-index: 5; }
</style>
</head>
<body>
<div id="header">
  <h1>🧠 类脑知识库 — 知识图谱</h1>
  <div class="stats" id="stats">加载中...</div>
</div>
<div id="graph"><div class="loading">⏳ 加载知识图谱...</div></div>
<div class="tooltip" id="tooltip"></div>
<div class="legend" id="legend"></div>

<script src="https://d3js.org/d3.v7.min.js"></script>
<script>
const COLORS = {
  "概念": "#58a6ff", "人物": "#f78166", "方法": "#d2a8ff",
  "工具": "#7ee787", "术语": "#f0c040", "默认": "#8b949e"
};

fetch("/graph-data")
  .then(r => r.json())
  .then(data => {
    document.querySelector(".loading").remove();
    document.getElementById("stats").textContent =
      `📍 ${data.nodes.length} 个节点 · 🔗 ${data.links.length} 条关系`;

    const W = window.innerWidth, H = window.innerHeight - 50;
    const svg = d3.select("#graph").append("svg")
      .attr("viewBox", [0, 0, W, H]);

    const g = svg.append("g");

    // 缩放
    svg.call(d3.zoom().scaleExtent([0.2, 5]).on("zoom", e => {
      g.attr("transform", e.transform);
    }));

    // 力导向模拟
    const sim = d3.forceSimulation(data.nodes)
      .force("link", d3.forceLink(data.links).id(d => d.id).distance(120))
      .force("charge", d3.forceManyBody().strength(-300))
      .force("center", d3.forceCenter(W/2, H/2))
      .force("collide", d3.forceCollide(40));

    // 连线
    const link = g.append("g").selectAll("line")
      .data(data.links).join("line")
      .attr("class", "link");

    // 关系标签
    const linkLabel = g.append("g").selectAll("text")
      .data(data.links).join("text")
      .attr("class", "link-label")
      .text(d => d.relation);

    // 节点组
    const node = g.append("g").selectAll("g")
      .data(data.nodes).join("g")
      .attr("class", "node")
      .call(d3.drag()
        .on("start", (e, d) => { if (!e.active) sim.alphaTarget(0.3).restart(); d.fx = d.x; d.fy = d.y; })
        .on("drag", (e, d) => { d.fx = e.x; d.fy = e.y; })
        .on("end", (e, d) => { if (!e.active) sim.alphaTarget(0); d.fx = null; d.fy = null; })
      );

    // 节点圆
    const rScale = d3.scaleSqrt()
      .domain([0, d3.max(data.nodes, d => data.links.filter(l => l.source.id === d.id || l.target.id === d.id).length) || 1])
      .range([8, 22]);

    node.append("circle")
      .attr("r", d => rScale(data.links.filter(l =>
        (l.source.id || l.source) === d.id || (l.target.id || l.target) === d.id
      ).length))
      .attr("fill", d => COLORS[d.type] || COLORS["默认"]);

    // 节点名
    node.append("text")
      .attr("dy", d => -rScale(data.links.filter(l =>
        (l.source.id || l.source) === d.id || (l.target.id || l.target) === d.id
      ).length) - 5)
      .text(d => d.name.length > 12 ? d.name.slice(0,12)+"…" : d.name);

    // 节点类型
    node.append("text")
      .attr("class", "subtitle")
      .attr("dy", d => -rScale(data.links.filter(l =>
        (l.source.id || l.source) === d.id || (l.target.id || l.target) === d.id
      ).length) + 7)
      .text(d => d.type);

    // 悬停提示
    const tip = d3.select("#tooltip");
    node.on("mouseenter", (e, d) => {
      const rels = data.links.filter(l => l.source.id === d.id || l.target.id === d.id);
      let relHtml = rels.slice(0, 8).map(l =>
        `<div class="rel-item">${l.source.id||l.source} → ${l.relation} → ${l.target.id||l.target}</div>`
      ).join("");
      if (rels.length > 8) relHtml += `<div style="color:#8b949e">...还有 ${rels.length-8} 条</div>`;

      tip.html(`
        <div class="name">${d.name}</div><span class="type">${d.type}</span>
        <div class="desc">${d.description || "(暂无描述)"}</div>
        ${rels.length ? `<div class="rel-list"><strong>关联 (${rels.length})：</strong>${relHtml}</div>` : ""}
      `).classed("show", true);
    }).on("mousemove", e => {
      tip.style("left", (e.pageX+15)+"px").style("top", (e.pageY-10)+"px");
    }).on("mouseleave", () => tip.classed("show", false));

    // 模拟 tick
    sim.on("tick", () => {
      link.attr("x1", d => d.source.x).attr("y1", d => d.source.y)
          .attr("x2", d => d.target.x).attr("y2", d => d.target.y);
      linkLabel.attr("x", d => (d.source.x + d.target.x) / 2)
               .attr("y", d => (d.source.y + d.target.y) / 2);
      node.attr("transform", d => `translate(${d.x},${d.y})`);
    });

    // 图例
    const legend = d3.select("#legend");
    legend.html('<strong style="color:#8b949e">图例</strong>');
    Object.entries(COLORS).filter(([k]) => k !== "默认").forEach(([k,v]) => {
      legend.append("div").attr("class","legend-item")
        .html(`<span class="legend-dot" style="background:${v}"></span>${k}`);
    });
  });
</script>
</body>
</html>
""")


# ── 启动 ──────────────────────────────

if __name__ == "__main__":
    import uvicorn
    print(f"🧠 类脑知识库启动: http://{API_HOST}:{API_PORT}")
    print(f"   📖 API 文档: http://{API_HOST}:{API_PORT}/docs")
    uvicorn.run(app, host=API_HOST, port=API_PORT, log_level="info")
