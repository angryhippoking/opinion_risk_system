import { useEffect } from 'react'
import {
  PieChart, Pie, Cell, Tooltip, ResponsiveContainer,
  LineChart, Line, XAxis, YAxis, CartesianGrid, Legend,
} from 'recharts'
import { useDashboardStore } from '../store'

const RISK_COLORS: Record<string, string> = {
  high: '#ef4444',
  medium: '#f59e0b',
  low: '#22c55e',
}

const SENTIMENT_COLORS: Record<string, string> = {
  positive: '#22c55e',
  negative: '#ef4444',
  neutral: '#6b7280',
}

export default function Dashboard() {
  const { stats, loading, error, fetchStats } = useDashboardStore()

  useEffect(() => {
    fetchStats()
    const timer = setInterval(fetchStats, 30000) // 30s 自动刷新
    return () => clearInterval(timer)
  }, [fetchStats])

  if (loading && !stats) {
    return <div className="page-loading">加载中...</div>
  }

  if (error && !stats) {
    return <div className="page-error">加载失败: {error}</div>
  }

  if (!stats) return null

  const riskData = [
    { name: '高风险', value: stats.risk_distribution.high },
    { name: '中风险', value: stats.risk_distribution.medium },
    { name: '低风险', value: stats.risk_distribution.low },
  ]

  return (
    <div className="dashboard">
      <h2 className="page-title">仪表盘</h2>

      {/* 统计卡片 */}
      <div className="stat-cards">
        <div className="stat-card">
          <div className="stat-card__label">舆情总数</div>
          <div className="stat-card__value">{stats.total_opinions.toLocaleString()}</div>
        </div>
        <div className="stat-card stat-card--accent">
          <div className="stat-card__label">今日新增</div>
          <div className="stat-card__value">+{stats.today_new}</div>
        </div>
        <div className="stat-card stat-card--warning">
          <div className="stat-card__label">活跃预警</div>
          <div className="stat-card__value">{stats.active_alerts}</div>
        </div>
        <div className="stat-card">
          <div className="stat-card__label">信息源</div>
          <div className="stat-card__value">
            {stats.sources_status.running}/{stats.sources_status.total}
            {stats.sources_status.error > 0 && (
              <span className="stat-card__error"> ({stats.sources_status.error}异常)</span>
            )}
          </div>
        </div>
      </div>

      {/* 图表区域 */}
      <div className="charts-grid">
        {/* 风险分布饼图 */}
        <div className="chart-card">
          <h3 className="chart-card__title">风险分布</h3>
          {riskData.every(d => d.value === 0) ? (
            <div className="chart-empty">暂无风险数据</div>
          ) : (
            <ResponsiveContainer width="100%" height={300}>
              <PieChart>
                <Pie
                  data={riskData}
                  cx="50%"
                  cy="50%"
                  innerRadius={60}
                  outerRadius={100}
                  paddingAngle={3}
                  dataKey="value"
                  label={({ name, value }) => `${name} ${value}`}
                >
                  {riskData.map((entry) => (
                    <Cell key={entry.name} fill={RISK_COLORS[entry.name === '高风险' ? 'high' : entry.name === '中风险' ? 'medium' : 'low']} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* 情感趋势折线图 */}
        <div className="chart-card">
          <h3 className="chart-card__title">情感趋势</h3>
          {!stats.sentiment_trend || stats.sentiment_trend.length === 0 ? (
            <div className="chart-empty">暂无趋势数据</div>
          ) : (
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={stats.sentiment_trend}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" fontSize={12} />
                <YAxis fontSize={12} allowDecimals={false} />
                <Tooltip />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="positive"
                  stroke={SENTIMENT_COLORS.positive}
                  name="正面"
                  strokeWidth={2}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="negative"
                  stroke={SENTIMENT_COLORS.negative}
                  name="负面"
                  strokeWidth={2}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="neutral"
                  stroke={SENTIMENT_COLORS.neutral}
                  name="中性"
                  strokeWidth={2}
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* 信息源采集状态概览 */}
      <div className="chart-card" style={{ marginTop: 20 }}>
        <h3 className="chart-card__title">信息源采集状态</h3>
        <div className="source-status-bar">
          <div className="source-status-bar__item source-status-bar__item--running">
            运行中: {stats.sources_status.running}
          </div>
          <div className="source-status-bar__item source-status-bar__item--success">
            正常: {stats.sources_status.total - stats.sources_status.running - stats.sources_status.error}
          </div>
          <div className="source-status-bar__item source-status-bar__item--error">
            异常: {stats.sources_status.error}
          </div>
        </div>
      </div>
    </div>
  )
}
