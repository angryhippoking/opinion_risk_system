import { useEffect, useState } from 'react'
import { useOpinionStore } from '../store'
import type { Opinion, OpinionDetail, RiskLevel } from '../types'
import { formatDate } from '../utils/date'

const RISK_LABELS: Record<string, string> = { high: '高', medium: '中', low: '低' }
const SENTIMENT_LABELS: Record<string, string> = { positive: '正面', negative: '负面', neutral: '中性' }
const SENTIMENT_EMOJI: Record<string, string> = { positive: '😊', negative: '😟', neutral: '😐' }

export default function OpinionMonitor() {
  const { opinions, detail, filters, loading, error, setFilters, fetchOpinions, fetchDetail } =
    useOpinionStore()
  const [expandedId, setExpandedId] = useState<number | null>(null)

  useEffect(() => {
    fetchOpinions()
  }, [fetchOpinions])

  const handleExpand = (id: number) => {
    if (expandedId === id) {
      setExpandedId(null)
      return
    }
    setExpandedId(id)
    fetchDetail(id)
  }

  const displayTitle = (item: Opinion) => {
    return item.summary || item.text?.slice(0, 100) || '(无标题)'
  }

  return (
    <div className="opinion-monitor">
      <h2 className="page-title">舆情监测</h2>

      <div className="filter-bar">
        <select
          value={filters.risk_level || ''}
          onChange={(e) => setFilters({ ...filters, risk_level: (e.target.value || undefined) as RiskLevel | undefined })}
        >
          <option value="">全部风险等级</option>
          <option value="high">高风险</option>
          <option value="medium">中风险</option>
          <option value="low">低风险</option>
        </select>

        <select
          value={filters.lang || ''}
          onChange={(e) => setFilters({ ...filters, lang: e.target.value || undefined })}
        >
          <option value="">全部语种</option>
          <option value="zh">中文</option>
          <option value="en">English</option>
          <option value="es">Español</option>
          <option value="fr">Français</option>
          <option value="ja">日本語</option>
          <option value="ko">한국어</option>
          <option value="de">Deutsch</option>
        </select>

        <input
          type="text"
          placeholder="搜索关键词..."
          value={filters.keyword || ''}
          onChange={(e) => setFilters({ ...filters, keyword: e.target.value || undefined })}
        />

        <button className="btn btn-primary" onClick={fetchOpinions}>
          查询
        </button>
      </div>

      {error && <div className="page-error">加载失败: {error}</div>}

      {loading ? (
        <div className="page-loading">加载中...</div>
      ) : (
        <>
          <div className="opinion-list">
            {opinions?.items.map((item: Opinion) => (
              <div key={item.id} className="opinion-card">
                <div className="opinion-card__header" onClick={() => handleExpand(item.id)}>
                  <div className="opinion-card__title">{displayTitle(item)}</div>
                  <div className="opinion-card__tags">
                    <span className={`tag tag--risk tag--${item.risk_level || 'low'}`}>
                      {RISK_LABELS[item.risk_level || 'low'] || '未知'}风险
                    </span>
                    <span className={`tag tag--sentiment tag--${item.sentiment_label || 'neutral'}`}>
                      {SENTIMENT_EMOJI[item.sentiment_label || 'neutral']} {SENTIMENT_LABELS[item.sentiment_label || 'neutral']}
                      {item.sentiment_score != null ? ` (${(item.sentiment_score * 100).toFixed(0)}%)` : ''}
                    </span>
                    <span className="tag tag--lang">{item.lang}</span>
                    <span className="tag tag--time">
                      {formatDate(item.cleaned_at)}
                    </span>
                  </div>
                </div>

                {expandedId === item.id && detail && detail.id === item.id && (
                  <div className="opinion-card__detail">
                    {(detail as OpinionDetail).source && (
                      <div className="detail-section">
                        <div className="detail-section__label">来源</div>
                        <p>
                          {(detail as OpinionDetail).source!.name} ·{' '}
                          <a href={(detail as OpinionDetail).source!.url} target="_blank" rel="noopener noreferrer">原文链接</a>
                          {(detail as OpinionDetail).source!.published_at && ` · 发布时间: ${formatDate((detail as OpinionDetail).source!.published_at!)}`}
                        </p>
                      </div>
                    )}

                    <div className="detail-section">
                      <div className="detail-section__label">摘要</div>
                      <p>{item.summary || '暂无摘要'}</p>
                    </div>

                    <div className="detail-section">
                      <div className="detail-section__label">正文</div>
                      <p className="opinion-full-text">{(detail as OpinionDetail).full_text || item.text}</p>
                    </div>

                    <div className="detail-section">
                      <div className="detail-section__label">风险类型</div>
                      <p>{item.risk_type || '未分类'}</p>
                    </div>

                    <div className="detail-section">
                      <div className="detail-section__label">
                        情感分析
                        <span className={`sentiment-badge sentiment-badge--${item.sentiment_label || 'neutral'}`}>
                          {SENTIMENT_LABELS[item.sentiment_label || 'neutral']}
                        </span>
                      </div>
                      {item.sentiment_score != null && (
                        <>
                          <div className="sentiment-bar">
                            <div
                              className={`sentiment-bar__fill sentiment-bar__fill--${item.sentiment_label || 'neutral'}`}
                              style={{ width: `${item.sentiment_score * 100}%` }}
                            />
                          </div>
                          <span className="sentiment-score">置信度: {(item.sentiment_score * 100).toFixed(1)}%</span>
                        </>
                      )}
                    </div>

                    {item.entities && item.entities.length > 0 && (
                      <div className="detail-section">
                        <div className="detail-section__label">实体</div>
                        <div className="entity-list">
                          {item.entities.map((entity, i) => (
                            <span key={i} className="entity-tag">
                              <span className="entity-tag__name">{entity.name}</span>
                              <span className="entity-tag__type">{entity.type}</span>
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                    <div className="detail-section">
                      <div className="detail-section__label">时间信息</div>
                      <p>清洗时间: {formatDate(item.cleaned_at)}</p>
                      <p>分析时间: {formatDate(item.analyzed_at)}</p>
                    </div>
                  </div>
                )}

                <div className="opinion-card__expand-hint">
                  {expandedId === item.id ? '点击收起 ▲' : '点击展开详情 ▼'}
                </div>
              </div>
            ))}
          </div>

          {opinions && (
            <div className="pagination">
              <button
                className="btn"
                disabled={opinions.page <= 1}
                onClick={() => setFilters({ ...filters, page: opinions.page - 1 })}
              >
                上一页
              </button>
              <span className="pagination__info">
                第 {opinions.page} / {Math.ceil(opinions.total / opinions.page_size)} 页（共{' '}
                {opinions.total} 条）
              </span>
              <button
                className="btn"
                disabled={opinions.page >= Math.ceil(opinions.total / opinions.page_size)}
                onClick={() => setFilters({ ...filters, page: opinions.page + 1 })}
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
