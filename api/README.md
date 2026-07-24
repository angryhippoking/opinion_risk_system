# API — 后端服务

FastAPI 服务 + WebSocket 实时推送，为前端提供 REST API。

---

## 文件结构

```
api/
├── __init__.py
├── app.py               # FastAPI 应用工厂 + CORS + 生命周期
├── deps.py              # 依赖注入（get_db）
├── websocket.py         # WebSocket 连接管理 + 广播
└── v1/
    ├── __init__.py
    ├── router.py         # 路由汇总
    ├── dashboard.py      # GET  /dashboard/stats
    ├── opinions.py       # GET  /opinions, GET /opinions/{id}
    ├── alerts.py         # GET  /alerts, POST /alerts/{id}/resolve
    ├── reports.py        # GET  /reports, POST /reports/generate, GET /reports/{id}
    └── sources.py        # GET  /sources

agent/
└── reporter.py           # ReporterAgent（报告生成）
```

---

## 启动

```bash
# 开发模式
uvicorn api.app:app --host 0.0.0.0 --port 8000 --reload

# 或通过 main.py
python main.py
```

访问 `http://localhost:8000/docs` 查看 Swagger 文档。

---

## API 路由表

| 路由 | 方法 | 说明 |
|------|------|------|
| `/api/v1/dashboard/stats` | GET | 仪表盘统计 |
| `/api/v1/opinions` | GET | 舆情列表（分页+筛选） |
| `/api/v1/opinions/{id}` | GET | 舆情详情 |
| `/api/v1/alerts` | GET | 预警列表 |
| `/api/v1/alerts/{id}/resolve` | POST | 处置预警 |
| `/api/v1/reports` | GET | 报告列表 |
| `/api/v1/reports/generate` | POST | 触发生成报告 |
| `/api/v1/reports/{id}` | GET | 报告详情（含 Markdown 正文） |
| `/api/v1/sources` | GET | 信息源状态 |
| `/ws` | WS | 实时推送 |

---

## 统一响应格式

```json
{ "code": 0, "message": "ok", "data": { ... } }
```

分页响应：

```json
{
  "code": 0, "message": "ok",
  "data": { "items": [...], "total": 150, "page": 1, "page_size": 20 }
}
```

---

## WebSocket 推送

连接地址：`ws://localhost:8000/ws`

三种推送类型：

```json
// 新预警 (C → B → A)
{"type": "alert", "data": {"id": 42, "level": "red", "title": "...", "message": "...", "created_at": "..."}}

// 舆情更新 (D → B → A)
{"type": "opinion_update", "data": {"new_count": 15, "latest_risk": "high"}}

// 采集状态变更 (D → B → A)
{"type": "source_status", "data": {"name": "Reuters", "status": "error", "message": "timeout"}}
```

---

## 各接口详情

### GET /api/v1/dashboard/stats

```json
{
  "total_opinions": 28456,
  "today_new": 137,
  "risk_distribution": {"high": 128, "medium": 896, "low": 27432},
  "sentiment_trend": [{"date": "07-10", "positive": 245, "negative": 32, "neutral": 89}],
  "active_alerts": 23,
  "sources_status": {"total": 38, "running": 5, "error": 2}
}
```

### GET /api/v1/opinions

查询参数（全部可选）：`page`, `page_size`, `risk_level`, `lang`, `source_name`, `keyword`

```json
{
  "items": [{
    "id": 1001, "title": "...", "summary": "...", "source_name": "Reuters",
    "lang": "en", "sentiment_label": "negative", "sentiment_score": 0.82,
    "risk_level": "high", "risk_type": "labor",
    "entities": [{"name": "某科技集团", "type": "ORG"}],
    "published_at": "2026-07-16T08:32:00Z"
  }],
  "total": 48, "page": 1, "page_size": 20
}
```

### GET /api/v1/alerts

查询参数：`page`, `page_size`, `level` (red/orange/yellow), `status` (active/resolved)

### POST /api/v1/alerts/{id}/resolve

无请求体，成功后 `status` 变为 `resolved`。

### GET/POST /api/v1/reports

报告类型：`daily`（日报）/ `weekly`（周报）/ `monthly`（月报）/ `adhoc`（专项）。
`content` 为 Markdown 正文，前端用 react-markdown 渲染。

### GET /api/v1/sources

```json
{
  "items": [{
    "name": "Reuters", "category": "通讯社",
    "last_crawl_at": "2026-07-16T08:30:00Z",
    "articles_collected": 2340, "status": "success"
  }],
  "total": 38
}
```
