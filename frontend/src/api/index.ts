import type {
  ApiResponse,
  PaginatedData,
  DashboardStats,
  Opinion,
  Alert,
  Report,
  DataSource,
  OpinionFilters,
  AlertFilters,
} from '../types'
import {
  mockDashboardStats,
  mockOpinions,
  mockAlerts,
  mockReports,
  mockReportContent,
  mockSources,
} from '../mock/data'

// ============================================================
// Mock 开关 —— 后端就绪后改为 false
// ============================================================
const USE_MOCK = false

// ============================================================
// API 基础配置
// ============================================================
const BASE_URL = '/api/v1'

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${url}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}: ${res.statusText}`)
  }
  const json: ApiResponse<T> = await res.json()
  if (json.code !== 0) {
    throw new Error(json.message || 'API Error')
  }
  return json.data
}

// 模拟网络延迟
function delay(ms = 300): Promise<void> {
  return new Promise((r) => setTimeout(r, ms + Math.random() * 200))
}

// ============================================================
// 仪表盘
// ============================================================
export async function fetchDashboardStats(): Promise<DashboardStats> {
  if (USE_MOCK) {
    await delay()
    return { ...mockDashboardStats }
  }
  return request<DashboardStats>('/dashboard/stats')
}

// ============================================================
// 舆情
// ============================================================
export async function fetchOpinions(
  filters: OpinionFilters = {}
): Promise<PaginatedData<Opinion>> {
  if (USE_MOCK) {
    await delay(400)
    let items = [...mockOpinions.items]

    if (filters.risk_level) {
      items = items.filter((o) => o.risk_level === filters.risk_level)
    }
    if (filters.lang) {
      items = items.filter((o) => o.lang === filters.lang)
    }
    if (filters.keyword) {
      const kw = filters.keyword.toLowerCase()
      items = items.filter(
        (o) =>
          (o.summary || '').toLowerCase().includes(kw) ||
          o.text.toLowerCase().includes(kw)
      )
    }

    const page = filters.page || 1
    const pageSize = filters.page_size || 20
    const total = items.length
    const start = (page - 1) * pageSize
    const paged = items.slice(start, start + pageSize)

    return { items: paged, total, page, page_size: pageSize }
  }

  const params = new URLSearchParams()
  if (filters.page) params.set('page', String(filters.page))
  if (filters.page_size) params.set('page_size', String(filters.page_size))
  if (filters.risk_level) params.set('risk_level', filters.risk_level)
  if (filters.lang) params.set('lang', filters.lang)
  if (filters.source_name) params.set('source_name', filters.source_name)
  if (filters.keyword) params.set('keyword', filters.keyword)
  const qs = params.toString()
  return request<PaginatedData<Opinion>>(`/opinions${qs ? `?${qs}` : ''}`)
}

export async function fetchOpinionDetail(id: number): Promise<Opinion> {
  if (USE_MOCK) {
    await delay(200)
    const found = mockOpinions.items.find((o) => o.id === id)
    if (!found) throw new Error('舆情不存在')
    return { ...found }
  }
  return request<Opinion>(`/opinions/${id}`)
}

// ============================================================
// 预警
// ============================================================
export async function fetchAlerts(
  filters: AlertFilters = {}
): Promise<PaginatedData<Alert>> {
  if (USE_MOCK) {
    await delay(350)
    let items = [...mockAlerts.items]

    if (filters.level) {
      items = items.filter((a) => a.level === filters.level)
    }
    if (filters.status) {
      items = items.filter((a) => a.status === filters.status)
    }

    const page = filters.page || 1
    const pageSize = filters.page_size || 20
    const total = items.length
    const start = (page - 1) * pageSize
    const paged = items.slice(start, start + pageSize)

    return { items: paged, total, page, page_size: pageSize }
  }

  const params = new URLSearchParams()
  if (filters.page) params.set('page', String(filters.page))
  if (filters.page_size) params.set('page_size', String(filters.page_size))
  if (filters.level) params.set('level', filters.level)
  if (filters.status) params.set('status', filters.status)
  const qs = params.toString()
  return request<PaginatedData<Alert>>(`/alerts${qs ? `?${qs}` : ''}`)
}

export async function resolveAlert(id: number): Promise<void> {
  if (USE_MOCK) {
    await delay(200)
    return
  }
  return request<void>(`/alerts/${id}/resolve`, { method: 'POST' })
}

// ============================================================
// 报告
// ============================================================
export async function fetchReports(): Promise<PaginatedData<Report>> {
  if (USE_MOCK) {
    await delay(300)
    return { ...mockReports, items: [...mockReports.items] }
  }
  return request<PaginatedData<Report>>('/reports')
}

export async function fetchReportDetail(id: number): Promise<Report> {
  if (USE_MOCK) {
    await delay(250)
    const found = mockReports.items.find((r) => r.id === id)
    if (!found) throw new Error('报告不存在')
    return { ...found, content: mockReportContent[id] || '*暂无正文*' }
  }
  return request<Report>(`/reports/${id}`)
}

export async function generateReport(
  type: string = 'daily',
  timeStart?: string,
  timeEnd?: string
): Promise<Report> {
  if (USE_MOCK) {
    await delay(1200)
    const newReport: Report = {
      id: Date.now(),
      title: `舆情${type === 'daily' ? '日报' : type === 'weekly' ? '周报' : '专项报告'} — ${new Date().toLocaleDateString('zh-CN')}`,
      type: type as Report['type'],
      time_start: (timeStart || new Date().toISOString().slice(0, 10)) + 'T00:00:00',
      time_end: (timeEnd || new Date().toISOString().slice(0, 10)) + 'T23:59:59',
      generated_at: new Date().toISOString(),
      content: '# 报告生成中…\n\n请稍后刷新查看完整内容。',
    }
    return newReport
  }

  const now = new Date()
  const today = now.toISOString().slice(0, 10)
  const body = {
    type,
    time_start: timeStart || today,
    time_end: timeEnd || today,
  }

  return request<Report>('/reports/generate', {
    method: 'POST',
    body: JSON.stringify(body),
  })
}

// ============================================================
// 信息源
// ============================================================
export async function fetchSources(): Promise<PaginatedData<DataSource>> {
  if (USE_MOCK) {
    await delay(300)

    // 模拟状态随机变化
    const items = mockSources.items.map((s) => ({
      ...s,
      status: s.status === 'running'
        ? (Math.random() > 0.3 ? 'running' : 'success')
        : s.status,
    })) as DataSource[]

    return { ...mockSources, items }
  }
  return request<PaginatedData<DataSource>>('/sources')
}
