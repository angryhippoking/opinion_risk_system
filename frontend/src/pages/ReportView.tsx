import { useEffect, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { useReportStore } from '../store'
import type { Report, ReportType } from '../types'
import { formatDate } from '../utils/date'

const TYPE_LABELS: Record<string, string> = {
  daily: '日报',
  weekly: '周报',
  adhoc: '专项报告',
}

const TYPE_OPTIONS: { value: ReportType; label: string }[] = [
  { value: 'daily', label: '日报' },
  { value: 'weekly', label: '周报' },
  { value: 'adhoc', label: '专项报告' },
]

function downloadReport(report: Report) {
  const content = report.content || ''
  const blob = new Blob([content], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${report.title.replace(/[/\\:*?"<>|]/g, '_')}.md`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}

export default function ReportView() {
  const { reports, detail, loading, detailLoading, generating, error, fetchReports, fetchDetail, generateReport } =
    useReportStore()
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [reportType, setReportType] = useState<ReportType>('daily')

  useEffect(() => {
    fetchReports()
  }, [fetchReports])

  const handleSelect = (id: number) => {
    setSelectedId(id)
    fetchDetail(id)
  }

  const handleGenerate = () => {
    const now = new Date()
    const weekAgo = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000)
    const t1 = now.toISOString().slice(0, 10)
    const t0 = weekAgo.toISOString().slice(0, 10)
    generateReport(reportType, t0, t1)
  }

  return (
    <div className="report-view">
      <div className="report-view__header">
        <h2 className="page-title">报告查看</h2>
        <div className="report-view__actions">
          <select
            className="btn"
            value={reportType}
            onChange={(e) => setReportType(e.target.value as ReportType)}
            disabled={generating}
          >
            {TYPE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>{opt.label}</option>
            ))}
          </select>
          <button
            className="btn btn-primary"
            disabled={generating}
            onClick={handleGenerate}
          >
            {generating ? '生成中...' : '生成新报告'}
          </button>
        </div>
      </div>

      {error && <div className="page-error">操作失败: {error}</div>}

      <div className="report-view__layout">
        <div className="report-list-panel">
          <h3 className="panel-title">报告列表</h3>
          {loading ? (
            <div className="page-loading">加载中...</div>
          ) : (
            <div className="report-list">
              {reports?.items.map((report: Report) => (
                <div
                  key={report.id}
                  className={`report-item ${selectedId === report.id ? 'report-item--active' : ''}`}
                  onClick={() => handleSelect(report.id)}
                >
                  <div className="report-item__title">{report.title}</div>
                  <div className="report-item__meta">
                    <span className="tag tag--report-type">{TYPE_LABELS[report.type] || report.type}</span>
                    <span className="report-item__date">{formatDate(report.generated_at)}</span>
                    <span
                      className="report-item__download"
                      onClick={(e) => {
                        e.stopPropagation()
                        if (report.content) {
                          downloadReport(report)
                        } else {
                          fetchDetail(report.id)
                          setTimeout(() => {
                            const s = useReportStore.getState()
                            if (s.detail && s.detail.id === report.id) {
                              downloadReport(s.detail)
                            }
                          }, 500)
                        }
                      }}
                      title="下载 Markdown 文件"
                    >
                      📥
                    </span>
                  </div>
                </div>
              ))}
              {reports?.items.length === 0 && (
                <div className="empty-state">暂无报告</div>
              )}
            </div>
          )}
        </div>

        <div className="report-content-panel">
          <h3 className="panel-title">报告正文</h3>
          {detailLoading ? (
            <div className="page-loading">加载中...</div>
          ) : detail ? (
            <div className="markdown-body">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{detail.content || ''}</ReactMarkdown>
            </div>
          ) : (
            <div className="empty-state">请选择左侧报告查看正文</div>
          )}
        </div>
      </div>
    </div>
  )
}
