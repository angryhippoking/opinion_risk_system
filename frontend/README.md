# 舆情风险监测平台 — 前端

基于 React 18 + TypeScript + Vite 的 Web 前端。

---

## 快速开始

```bash
cd frontend
npm install        # 安装依赖
npm run dev        # 启动开发服务器 → http://localhost:3000
npm run build      # 生产构建 → dist/
npm run preview    # 预览生产构建
```

---

## 项目结构

```
frontend/
├── index.html                      # 入口 HTML
├── package.json                    # 依赖与脚本
├── tsconfig.json                   # TypeScript 配置
├── vite.config.ts                  # Vite 配置（含 API 代理 + WebSocket 代理）
└── src/
    ├── main.tsx                    # React 入口
    ├── App.tsx                     # 路由 + WebSocket 全局消息分发
    ├── index.css                   # 全局样式
    ├── types/index.ts              # TypeScript 类型定义
    ├── api/index.ts                # API 调用封装（含 Mock 开关）
    ├── mock/data.ts                # Mock 数据（独立开发用）
    ├── hooks/useWebSocket.ts       # WebSocket Hook（断线自动重连）
    ├── store/index.ts              # Zustand 状态管理
    ├── components/Layout.tsx       # 侧边栏布局 + 导航
    └── pages/
        ├── Dashboard.tsx           # 仪表盘
        ├── OpinionMonitor.tsx      # 舆情监测
        ├── AlertCenter.tsx         # 预警中心
        ├── ReportView.tsx          # 报告查看
        └── DataSources.tsx         # 信息源管理
```

---

## Mock 与联调切换

修改 `src/api/index.ts`：

```ts
const USE_MOCK = true   // Mock 模式：独立运行，使用假数据
const USE_MOCK = false  // 联调模式：请求 http://localhost:8000
```

Vite 已配置代理：`/api` → `http://localhost:8000`，`/ws` → `ws://localhost:8000`。

---

## 页面路由

| 路径 | 页面 | 说明 |
|------|------|------|
| `/` | Dashboard | 统计卡片 + 风险饼图 + 情感折线图 + 信息源概览 |
| `/opinions` | OpinionMonitor | 舆情列表（分页/筛选） + 点击展开详情 |
| `/alerts` | AlertCenter | 预警列表 + 按级别筛选 + 处置按钮 |
| `/reports` | ReportView | 左侧报告列表 + 右侧 Markdown 正文 |
| `/sources` | DataSources | 信息源采集状态表格 |

---

## 技术栈

| 类别 | 选型 |
|------|------|
| 框架 | React 18 |
| 语言 | TypeScript |
| 构建 | Vite 5 |
| 图表 | Recharts 2 |
| 状态管理 | Zustand 4 |
| 路由 | React Router 6 |
| Markdown | react-markdown 9 |
| 实时通信 | 原生 WebSocket（5s 断线重连） |

---

## WebSocket 推送

| type | 触发时机 | 前端行为 |
|------|---------|---------|
| `alert` | 新预警产生 | 插入列表顶部 |
| `opinion_update` | 新舆情入库 | 刷新仪表盘计数 |
| `source_status` | 采集状态变更 | 更新信息源状态 |

---

## 自动刷新

| 页面 | 间隔 | 说明 |
|------|------|------|
| Dashboard | 30s | 统计数据 |
| AlertCenter | 15s | 预警列表 |
| DataSources | 30s | 采集状态 |
| OpinionMonitor | 手动 | 筛选/翻页触发 |
| ReportView | 手动 | 点击生成后刷新 |
