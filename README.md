# 🧠 Knowledge Brain — 带"睡眠演化"的 AI 记忆引擎

> *让 AI 的知识像人脑一样在夜间自我整理、关联、进化、理解、更新认知。*

[![Profile](https://img.shields.io/badge/配置-lite%20%7C%20full-blue)](#-双配置)
[![Python](https://img.shields.io/badge/Python-3.10+-green)]()
[![License](https://img.shields.io/badge/License-MIT-yellow)]()

---

## 🎯 三大核心

| | 能力 | 一句话 |
|--|------|--------|
| ⚡ | **快速分解知识投喂** | PDF 丢进去 → 自动拆解 → 知识点自我规划 |
| 🌙 | **Hermes 记忆扩容** | 记忆入图谱 → 夜间演化 → 第二天更聪明 |
| 🔒 | **本地专业知识库** | 全在本地跑，数据不出门，隐私绝对安全 |

---

## 💡 一句话

Kuzu 图数据库 + ChromaDB 向量 + DeepSeek 推理 = 会自己长大的本地知识图谱。

---

## 🎯 双配置

| | 🪶 Lite（4GB WSL） | 🚀 Full（GPU 服务器） |
|--|:--:|:--:|
| 演化频率 | 每天凌晨 1 次 | 每 5 分钟增量 |
| 向量搜索 | 关键词匹配 | 语义 embedding |
| 推理深度 | 单跳 | 多跳推理链 |
| 节点上限 | 10,000 | 100,000+ |
| 硬件需求 | 4GB RAM | 8GB+ GPU VRAM |
| 启动方式 | `KB_PROFILE=lite` | `KB_PROFILE=full` |

---

## 🏗 架构

```
         ┌──────────────────────────────────┐
         │        FastAPI :8700              │
         │   /query  /ingest  /visual        │
         └──────────┬───────────────────────┘
                    │
     ┌──────────────┼──────────────┐
     ▼              ▼              ▼
┌─────────┐  ┌──────────┐  ┌──────────┐
│  Kuzu   │  │ ChromaDB │  │ DeepSeek │
│ 图数据库 │  │ 向量存储  │  │ LLM 推理 │
│ 关系/结构│  │ 语义/相似 │  │ 演化/审核 │
└────┬────┘  └────┬─────┘  └────┬─────┘
     │            │             │
     └────────────┼─────────────┘
                  ▼
          ┌──────────────┐
          │  夜间演化引擎  │  ← "睡眠"
          │ 矛盾检测      │
          │ 新关联推理    │
          │ 记忆自我更新  │
          └──────────────┘
```

---

## ⚡ 快速开始

```bash
# 1. 克隆
git clone https://github.com/Fairy-848/knowledge-brain
cd knowledge-brain

# 2. 配置
cp .env.example .env
# 编辑 .env → 填入 DEEPSEEK_API_KEY

# 3. 安装
pip install -r requirements.txt

# 4. 启动
KB_PROFILE=lite python server.py
# → http://localhost:8700/docs

# 5. 入库
python pipeline.py --file your_document.pdf
```

---

## 🌙 "睡眠演化" — 核心特性

```
Hermes 死记忆(2200字)
       │
       ▼  夜间推理进化
Kuzu 图谱关联
       │
       ▼  提取新认知
Hermes 更新记忆
       │
       └──→ 闭环：更聪明的第二天
```

**真实演化示例：**
```
昨夜记忆演化:
  8节点 13边
    → DeepSeek 推理
      → 3条新关联 + 2条洞察 + 3条记忆更新
        → 8节点 16边（更紧密的知识网络）
```

---

## 📂 项目结构

```
knowledge-brain/
├── server.py          # FastAPI 服务 + D3.js 可视化
├── pipeline.py        # 一键入库流程
├── graph_store.py     # Kuzu 图数据库封装
├── vector_store.py    # ChromaDB 向量存储
├── ingest.py          # 文档解析 + 知识提取
├── multimodal.py      # 多模态摄入（图片/视频）⭐
├── audit.py           # 矛盾检测 + 推理引擎
├── nightly.py         # 夜间整理（全库）
├── memory_sync.py     # Hermes 记忆 → 图谱同步
├── memory_evolve.py   # 记忆演化引擎 ⭐
├── memory_load.py     # 晨读：演化后记忆摘要
├── config.py          # 双配置中心 + 多模态配置
├── docs/              # 文档存放
├── data/              # 数据库（本地，不提交）
├── .env.example       # 环境变量模板
├── requirements.txt   # 依赖清单
├── LICENSE            # MIT
└── README.md
```

---

## 🔌 API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/ingest` | 文本/PDF 入库 |
| GET | `/query?q=关键词` | 知识搜索 |
| GET | `/graph/{entity}` | 实体邻居查询 |
| GET | `/visual` | D3.js 力导向图 |
| GET | `/stats` | 知识库统计 |
| POST | `/evolve` | 手动触发演化 |

---

## 🛠 技术栈

| 层 | Lite（默认） | Full 可选 |
|------|------|------|
| 图数据库 | [Kuzu](https://kuzudb.com) 嵌入式 | Neo4j 5+ (全文索引) |
| 向量搜索 | [ChromaDB](https://trychroma.com) 关键词 | LEANN GPU 加速 |
| Embedding | 无 (关键词匹配) | sentence-transformers |
| LLM 推理 | DeepSeek v4-flash | DeepSeek v4-pro |
| API | FastAPI + Swagger | 同左 |
| 可视化 | D3.js 力导向图 | 同左 |

---

## 🗺 路线图

| 状态 | 功能 | 说明 |
|:--:|------|------|
| ✅ | PDF 知识分解投喂 | pymupdf + DeepSeek |
| ✅ | 记忆夜间演化闭环 | Kuzu + DeepSeek |
| ✅ | API 服务 + 可视化 | FastAPI + D3.js |
| 🚧 | **多模态知识摄入** | 图片/视频/图表 → 抽象接口，多后端支持 |
| 🚧 | 本地模型支持 | Ollama 集成（LLaVA 视觉 / Whisper 音频） |
| 📋 | 实时流式演化 | Full 配置下的持续推理 |

> 多模态后端：GLM-4V / Ollama LLaVA / OpenAI GPT-4V / DeepSeek-v4-pro — 改一行配置切换

---

## 📄 License

MIT — 随便用，署名即可。

---

## 🙏 致谢

在有限的硬件条件下构思和开发。资源的约束反而催生了"睡眠演化"这个核心设计——让机器像人一样，白天学习、晚上整理。
