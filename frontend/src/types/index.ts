// ============================================================
// API 统一响应格式
// ============================================================
export interface ApiResponse<T> {
  code: number
  message: string
  data: T
}

export interface PaginatedData<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

// ============================================================
// 舆情相关类型
// ============================================================
export type SentimentLabel = 'positive' | 'negative' | 'neutral'
export type RiskLevel = 'high' | 'medium' | 'low'
export type RiskType = 'political' | 'labor' | 'environmental' | 'quality' | 'other'

export interface Entity {
  name: string
  type: string
}

/** 舆情列表项 */
export interface Opinion {
  id: number
  raw_id: number
  text: string
  full_text?: string
  lang: string
  word_count: number
  summary: string | null
  sentiment_label: SentimentLabel | null
  sentiment_score: number | null
  risk_level: RiskLevel | null
  risk_type: RiskType | null
  entities: Entity[] | null
  cleaned_at: string | null
  analyzed_at: string | null
}

/** 舆情详情（含原始来源 + 分析时间） */
export interface OpinionDetail extends Opinion {
  source: {
    name: string
    category: string
    url: string
    title: string | null
    published_at: string | null
  } | null
  alerts: Alert[]
}

// ============================================================
// 预警相关类型
// ============================================================
export type AlertLevel = 'red' | 'orange' | 'yellow' | 'none'
export type AlertStatus = 'active' | 'resolved' | 'skipped'

export interface Alert {
  id: number
  opinion_id: number
  level: AlertLevel
  rule: string
  title: string
  message: string
  status: AlertStatus
  created_at: string
  resolved_at: string | null
}

// ============================================================
// 报告相关类型
// ============================================================
export type ReportType = 'daily' | 'weekly' | 'adhoc'

export interface Report {
  id: number
  title: string
  type: ReportType
  time_start: string
  time_end: string
  content_preview?: string
  content_length?: number
  generated_at: string
  content?: string
}

// ============================================================
// 信息源相关类型
// ============================================================
export type SourceStatus = 'pending' | 'running' | 'success' | 'error'

export interface DataSource {
  id: number
  name: string
  category: string
  last_crawl_at: string | null
  last_success_at: string | null
  articles_collected: number
  status: SourceStatus
  error_log: string | null
}

// ============================================================
// 仪表盘统计
// ============================================================
export interface RiskDistribution {
  high: number
  medium: number
  low: number
}

export interface SentimentDistribution {
  positive: number
  negative: number
  neutral: number
}

export interface SentimentTrendItem {
  date: string
  positive: number
  negative: number
  neutral: number
}

export interface SourcesStatusSummary {
  total: number
  running: number
  success: number
  error: number
  pending: number
}

export interface DashboardStats {
  total_opinions: number
  today_new: number
  unanalyzed: number
  risk_distribution: RiskDistribution
  sentiment_distribution: SentimentDistribution
  active_alerts: number
  red_alerts: number
  sentiment_trend: SentimentTrendItem[]
  sources_status: SourcesStatusSummary
}

// ============================================================
// WebSocket 推送类型
// ============================================================
export type WsMessageType = 'alert' | 'opinion_update' | 'source_status'

export interface WsAlertData {
  id: number
  level: string
  title: string
  message: string
  created_at: string
}

export interface WsOpinionUpdateData {
  new_count: number
  latest_risk: string
}

export interface WsSourceStatusData {
  name: string
  status: string
  message: string
}

export interface WsMessage {
  type: WsMessageType
  data: WsAlertData | WsOpinionUpdateData | WsSourceStatusData
}

// ============================================================
// 筛选参数
// ============================================================
export interface OpinionFilters {
  page?: number
  page_size?: number
  risk_level?: RiskLevel
  sentiment_label?: SentimentLabel
  lang?: string
  source_name?: string
  keyword?: string
}

export interface AlertFilters {
  page?: number
  page_size?: number
  level?: AlertLevel
  status?: AlertStatus
}
