import { useEffect } from 'react'
import { useAlertStore } from '../store'
import type { AlertLevel, AlertStatus, Alert } from '../types'
import { formatDate } from '../utils/date'

const LEVEL_LABELS: Record<string, string> = {
  red: '红色预警',
  orange: '橙色预警',
  yellow: '黄色关注',
  none: '无预警',
}

const LEVEL_ICONS: Record<string, string> = {
  red: '🔴',
  orange: '🟠',
  yellow: '🟡',
  none: '⚪',
}

const STATUS_LABELS: Record<string, string> = {
  active: '待处置',
  resolved: '已处置',
  skipped: '已跳过',
}

export default function AlertCenter() {
  const { alerts, filters, loading, resolvingId, error, setFilters, fetchAlerts, resolveAlert } =
    useAlertStore()

  useEffect(() => {
    fetchAlerts()
    const timer = setInterval(fetchAlerts, 15000)
    return () => clearInterval(timer)
  }, [fetchAlerts])

  return (
    <div className="alert-center">
      <h2 className="page-title">预警中心</h2>

      <div className="filter-bar">
        <select
          value={filters.level || ''}
          onChange={(e) =>
            setFilters({ ...filters, level: (e.target.value || undefined) as AlertLevel | undefined })
          }
        >
          <option value="">全部级别</option>
          <option value="red">红色预警</option>
          <option value="orange">橙色预警</option>
          <option value="yellow">黄色关注</option>
          <option value="none">无预警</option>
        </select>

        <select
          value={filters.status || ''}
          onChange={(e) =>
            setFilters({ ...filters, status: (e.target.value || undefined) as AlertStatus | undefined })
          }
        >
          <option value="">全部状态</option>
          <option value="active">待处置</option>
          <option value="resolved">已处置</option>
          <option value="skipped">已跳过</option>
        </select>

        <button className="btn btn-primary" onClick={fetchAlerts}>
          查询
        </button>
      </div>

      {error && <div className="page-error">操作失败: {error}</div>}

      {loading ? (
        <div className="page-loading">加载中...</div>
      ) : (
        <>
          <div className="alert-list">
            {alerts?.items.map((alert: Alert) => (
              <div
                key={alert.id}
                className={`alert-card alert-card--${alert.level} ${alert.status === 'resolved' ? 'alert-card--resolved' : ''}`}
              >
                <div className="alert-card__header">
                  <span className="alert-card__icon">{LEVEL_ICONS[alert.level]}</span>
                  <span className={`alert-card__level alert-card__level--${alert.level}`}>
                    {LEVEL_LABELS[alert.level]}
                  </span>
                  <span className={`alert-card__status alert-card__status--${alert.status}`}>
                    {STATUS_LABELS[alert.status] || alert.status}
                  </span>
                </div>

                <h3 className="alert-card__title">{alert.title}</h3>
                <p className="alert-card__message">{alert.message}</p>

                <div className="alert-card__footer">
                  <span className="alert-card__rule">触发规则: {alert.rule}</span>
                  <span className="alert-card__time">{formatDate(alert.created_at)}</span>
                  {alert.status === 'active' && (
                    <button
                      className="btn btn-danger"
                      disabled={resolvingId === alert.id}
                      onClick={() => resolveAlert(alert.id)}
                    >
                      {resolvingId === alert.id ? '处置中...' : '标记已处置'}
                    </button>
                  )}
                </div>
              </div>
            ))}

            {alerts?.items.length === 0 && (
              <div className="empty-state">暂无预警信息</div>
            )}
          </div>

          {alerts && alerts.total > 0 && (
            <div className="pagination">
              <button
                className="btn"
                disabled={alerts.page <= 1}
                onClick={() => setFilters({ ...filters, page: alerts.page - 1 })}
              >
                上一页
              </button>
              <span className="pagination__info">
                第 {alerts.page} / {Math.ceil(alerts.total / alerts.page_size)} 页（共{' '}
                {alerts.total} 条）
              </span>
              <button
                className="btn"
                disabled={alerts.page >= Math.ceil(alerts.total / alerts.page_size)}
                onClick={() => setFilters({ ...filters, page: alerts.page + 1 })}
              >
                下一页
              </button>
            </div>
          )}
        </>
      )}
    </div>
  )
}
