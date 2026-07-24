import { create } from 'zustand'
import type {
  DashboardStats,
  Opinion,
  Alert,
  Report,
  DataSource,
  PaginatedData,
  OpinionFilters,
  AlertFilters,
  WsMessage,
} from '../types'
import * as api from '../api'

// ============================================================
// 仪表盘 Store
// ============================================================
interface DashboardState {
  stats: DashboardStats | null
  loading: boolean
  error: string | null
  fetchStats: () => Promise<void>
  applyWsUpdate: (msg: WsMessage) => void
}

export const useDashboardStore = create<DashboardState>((set, get) => ({
  stats: null,
  loading: false,
  error: null,

  fetchStats: async () => {
    set({ loading: true, error: null })
    try {
      const stats = await api.fetchDashboardStats()
      set({ stats, loading: false })
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : '获取仪表盘数据失败'
      set({ error: msg, loading: false })
    }
  },

  applyWsUpdate: (msg: WsMessage) => {
    const stats = get().stats
    if (!stats) return
    if (msg.type === 'opinion_update') {
      set({
        stats: {
          ...stats,
          today_new: stats.today_new + (msg.data as { new_count: number }).new_count,
          total_opinions: stats.total_opinions + (msg.data as { new_count: number }).new_count,
        },
      })
    }
    if (msg.type === 'source_status') {
      const d = msg.data as { name: string; status: string }
      set({
        stats: {
          ...stats,
          sources_status: {
            ...stats.sources_status,
            error:
              d.status === 'error'
                ? stats.sources_status.error + 1
                : stats.sources_status.error,
          },
        },
      })
    }
  },
}))

// ============================================================
// 舆情 Store
// ============================================================
interface OpinionState {
  opinions: PaginatedData<Opinion> | null
  detail: Opinion | null
  filters: OpinionFilters
  loading: boolean
  detailLoading: boolean
  error: string | null
  setFilters: (filters: OpinionFilters) => void
  fetchOpinions: () => Promise<void>
  fetchDetail: (id: number) => Promise<void>
}

export const useOpinionStore = create<OpinionState>((set) => ({
  opinions: null,
  detail: null,
  filters: { page: 1, page_size: 20 },
  loading: false,
  detailLoading: false,
  error: null,

  setFilters: (filters) => {
    set({ filters: { ...filters, page: 1 } })
  },

  fetchOpinions: async () => {
    set({ loading: true, error: null })
    try {
      const opinions = await api.fetchOpinions(useOpinionStore.getState().filters)
      set({ opinions, loading: false })
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : '获取舆情列表失败'
      set({ error: msg, loading: false })
    }
  },

  fetchDetail: async (id: number) => {
    set({ detailLoading: true })
    try {
      const detail = await api.fetchOpinionDetail(id)
      set({ detail, detailLoading: false })
    } catch (err: unknown) {
      set({ detailLoading: false })
    }
  },
}))

// ============================================================
// 预警 Store
// ============================================================
interface AlertState {
  alerts: PaginatedData<Alert> | null
  filters: AlertFilters
  loading: boolean
  resolvingId: number | null
  error: string | null
  setFilters: (filters: AlertFilters) => void
  fetchAlerts: () => Promise<void>
  resolveAlert: (id: number) => Promise<void>
  prependAlert: (alert: Alert) => void
}

export const useAlertStore = create<AlertState>((set) => ({
  alerts: null,
  filters: { page: 1, page_size: 20 },
  loading: false,
  resolvingId: null,
  error: null,

  setFilters: (filters) => {
    set({ filters: { ...filters, page: 1 } })
  },

  fetchAlerts: async () => {
    set({ loading: true, error: null })
    try {
      const alerts = await api.fetchAlerts(useAlertStore.getState().filters)
      set({ alerts, loading: false })
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : '获取预警列表失败'
      set({ error: msg, loading: false })
    }
  },

  resolveAlert: async (id: number) => {
    set({ resolvingId: id })
    try {
      await api.resolveAlert(id)
      const alerts = get().alerts
      if (alerts) {
        set({
          alerts: {
            ...alerts,
            items: alerts.items.map((a) =>
              a.id === id ? { ...a, status: 'resolved' as const } : a
            ),
          },
        })
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : '处置预警失败'
      set({ error: msg })
    } finally {
      set({ resolvingId: null })
    }
  },

  prependAlert: (alert: Alert) => {
    const alerts = get().alerts
    if (alerts) {
      set({
        alerts: { ...alerts, items: [alert, ...alerts.items], total: alerts.total + 1 },
      })
    }
  },
}))

function get() {
  return useAlertStore.getState()
}

// ============================================================
// 报告 Store
// ============================================================
interface ReportState {
  reports: PaginatedData<Report> | null
  detail: Report | null
  loading: boolean
  detailLoading: boolean
  generating: boolean
  error: string | null
  fetchReports: () => Promise<void>
  fetchDetail: (id: number) => Promise<void>
  generateReport: (type?: string, timeStart?: string, timeEnd?: string) => Promise<void>
}

export const useReportStore = create<ReportState>((set) => ({
  reports: null,
  detail: null,
  loading: false,
  detailLoading: false,
  generating: false,
  error: null,

  fetchReports: async () => {
    set({ loading: true, error: null })
    try {
      const reports = await api.fetchReports()
      set({ reports, loading: false })
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : '获取报告列表失败'
      set({ error: msg, loading: false })
    }
  },

  fetchDetail: async (id: number) => {
    set({ detailLoading: true })
    try {
      const detail = await api.fetchReportDetail(id)
      set({ detail, detailLoading: false })
    } catch (err: unknown) {
      set({ detailLoading: false })
    }
  },

  generateReport: async (type = 'daily', timeStart?, timeEnd?) => {
    set({ generating: true, error: null })
    try {
      await api.generateReport(type, timeStart, timeEnd)
      // 生成后刷新列表
      const reports = await api.fetchReports()
      set({ reports, generating: false })
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : '生成报告失败'
      set({ error: msg, generating: false })
    }
  },
}))

// ============================================================
// 信息源 Store
// ============================================================
interface SourceState {
  sources: PaginatedData<DataSource> | null
  loading: boolean
  error: string | null
  fetchSources: () => Promise<void>
  updateSourceStatus: (name: string, status: string) => void
}

export const useSourceStore = create<SourceState>((set, getState) => ({
  sources: null,
  loading: false,
  error: null,

  fetchSources: async () => {
    set({ loading: true, error: null })
    try {
      const sources = await api.fetchSources()
      set({ sources, loading: false })
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : '获取信息源状态失败'
      set({ error: msg, loading: false })
    }
  },

  updateSourceStatus: (name: string, status: string) => {
    const sources = getState().sources
    if (sources) {
      set({
        sources: {
          ...sources,
          items: sources.items.map((s) =>
            s.name === name ? { ...s, status: status as DataSource['status'] } : s
          ),
        },
      })
    }
  },
}))
