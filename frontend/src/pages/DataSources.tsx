import { useEffect } from 'react'
import { useSourceStore } from '../store'
import type { DataSource } from '../types'
import { formatDate } from '../utils/date'

const STATUS_LABELS: Record<string, string> = {
  running: '运行中',
  success: '正常',
  error: '异常',
}

const STATUS_ICONS: Record<string, string> = {
  running: '🔄',
  success: '✅',
  error: '❌',
}

export default function DataSources() {
  const { sources, loading, error, fetchSources } = useSourceStore()

  useEffect(() => {
    fetchSources()
    const timer = setInterval(fetchSources, 30000) // 30s 刷新
    return () => clearInterval(timer)
  }, [fetchSources])

  return (
    <div className="data-sources">
      <h2 className="page-title">信息源管理</h2>

      {error && <div className="page-error">加载失败: {error}</div>}

      {loading && !sources ? (
        <div className="page-loading">加载中...</div>
      ) : (
        <div className="sources-table-wrap">
          <table className="sources-table">
            <thead>
              <tr>
                <th>信息源名称</th>
                <th>类别</th>
                <th>采集状态</th>
                <th>上次采集时间</th>
                <th>采集数量</th>
              </tr>
            </thead>
            <tbody>
              {sources?.items.map((source: DataSource) => (
                <tr key={source.name}>
                  <td className="sources-table__name">{source.name}</td>
                  <td>
                    <span className="tag tag--category">{source.category}</span>
                  </td>
                  <td>
                    <span className={`source-status source-status--${source.status}`}>
                      <span className="source-status__icon">
                        {STATUS_ICONS[source.status]}
                      </span>
                      {STATUS_LABELS[source.status] || source.status}
                    </span>
                  </td>
                  <td>
                    {formatDate(source.last_crawl_at)}
                  </td>
                  <td className="sources-table__count">
                    {source.articles_collected.toLocaleString()}
                  </td>
                </tr>
              ))}
              {sources?.items.length === 0 && (
                <tr>
                  <td colSpan={5} className="empty-state">暂无信息源数据</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
