/**
 * 安全地将后端日期字符串转为可显示的本地时间。
 * 后端可能返回:
 *   - ISO 格式: "2026-07-19T16:47:36.845530"
 *   - 空格分隔: "2026-07-19 16:47:36.845530"
 *   - 纯日期:   "2026-07-19"
 *   - null / undefined
 */
export function formatDate(value: string | null | undefined, fallback = '—'): string {
  if (!value) return fallback
  try {
    // 空格分隔 → 替换为 T（Safari 不支持空格格式）
    const iso = value.includes('T') ? value : value.replace(' ', 'T')
    const d = new Date(iso)
    if (isNaN(d.getTime())) return fallback
    return d.toLocaleString('zh-CN')
  } catch {
    return fallback
  }
}

/** 仅返回日期部分 (YYYY-MM-DD) */
export function formatDateOnly(value: string | null | undefined, fallback = '—'): string {
  if (!value) return fallback
  try {
    const iso = value.includes('T') ? value : value.replace(' ', 'T')
    const d = new Date(iso)
    if (isNaN(d.getTime())) return fallback
    return d.toLocaleDateString('zh-CN')
  } catch {
    return fallback
  }
}
