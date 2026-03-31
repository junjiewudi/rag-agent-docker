# day2_rag_agent

这是基于你发来的 RAG 代码整理出的一个**可运行最小集合**：

- 保留你的核心流程：PDF -> 切块 -> Embedding -> Chroma -> 检索 -> 问答
- 增加一个非常简单的 Agent 接口（`/ask`）
- 提供 Docker / docker-compose，方便直接跑起来
- 默认附带你压缩包里的 `资本论.pdf`

## 目录结构

```bash
day2_rag_agent/
├── app/
│   ├── main.py
│   └── requirements.txt
├── data/
│   └── 资本论.pdf
├── chroma_db/
├── .env.example
├── Dockerfile
├── docker-compose.yml
└── README.md
```

## 1. 配置环境变量

先复制 `.env.example`：

```bash
cp .env.example .env
```

然后填写：

```env
OPENAI_API_KEY=你的key
OPENAI_BASE_URL=https://api.zhizengzeng.com/v1
```

## 2. 启动

```bash
docker compose up --build
```

启动后访问：

- 健康检查: `http://localhost:8000/health`
- 首页: `http://localhost:8000/`

## 3. 构建索引

如果你想重新根据 PDF 建索引：

```bash
curl -X POST http://localhost:8000/build \
  -H "Content-Type: application/json" \
  -d '{
    "pdf_path": "/app/data/资本论.pdf",
    "start_page": 30,
    "end_page": 80,
    "chunk_size": 800,
    "chunk_overlap": 100
  }'
```

> 你的原代码只取了第 30 到 80 页，所以这里默认建议也这么用。

## 4. 只检索

```bash
curl -X POST http://localhost:8000/retrieve \
  -H "Content-Type: application/json" \
  -d '{"question":"《资本论》中商品是什么？","k":3}'
```

## 5. Agent 问答

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"《资本论》中商品是什么？","k":3}'
```

## 6. 这个 Agent 是什么

这里的“简单 agent”本质上是：

1. 先去 Chroma 召回相关片段
2. 再把片段塞进 prompt
3. 最后让大模型严格基于上下文作答

也就是一个很轻量的 **RAG Agent / QA Agent**。

## 7. 如果你想继续升级

你下一步可以继续加：

- 多轮对话记忆
- 工具调用（比如联网搜索）
- 支持上传任意 PDF
- 改成真正的 LangGraph Agent
- 前端页面（Streamlit / Vue / React）

## 8. 注意

- 不要把真实 API Key 写死在代码里
- 你原始压缩包里带了明文 key，建议立刻更换
- `chroma_db/` 已挂载为 volume，容器重启后索引不会丢
