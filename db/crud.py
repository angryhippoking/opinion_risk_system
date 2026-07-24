"""
CRUD 操作封装 — 5 张表的基础增删改查
==============================

使用方式:
    from db.crud import insert_raw, get_opinions, get_active_alerts, ...
"""

from datetime import datetime
from typing import Optional
from sqlalchemy import desc

from db.database import SessionLocal
from db.models import OpinionRaw, OpinionCleaned, Alert, Report, SourceStatus


# ═══════════════════════════════ opinios_raw ═══════════════════════════════

def insert_raw(source_name, source_category, url, title, content, lang, raw_html=None,
              collected_at: datetime = None, published_at: datetime = None) -> OpinionRaw:
    """插入一条原始舆情，返回记录对象。

    参数:
        collected_at: 系统采集时间，为 None 则使用当前时间
        published_at: 文章发布时间（从页面提取），可为 None
    """
    db = SessionLocal()
    try:
        record = OpinionRaw(
            source_name=source_name, source_category=source_category,
            url=url, title=title, content=content, lang=lang,
            raw_html=raw_html, collected_at=collected_at or datetime.now(),
            published_at=published_at,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record
    finally:
        db.close()


def get_uncleaned_raws(limit=100) -> list[OpinionRaw]:
    """获取未清洗的原始记录"""
    db = SessionLocal()
    try:
        return db.query(OpinionRaw).filter(OpinionRaw.cleaned == False) \
                 .order_by(OpinionRaw.id).limit(limit).all()
    finally:
        db.close()


def mark_cleaned(raw_id: int):
    """标记原始记录为已清洗"""
    db = SessionLocal()
    try:
        db.query(OpinionRaw).filter(OpinionRaw.id == raw_id) \
            .update({"cleaned": True})
        db.commit()
    finally:
        db.close()


# ═══════════════════════════════ opinions_cleaned ═══════════════════════════════

def insert_cleaned(raw_id, text, lang, word_count) -> OpinionCleaned:
    """插入一条清洗后记录"""
    db = SessionLocal()
    try:
        record = OpinionCleaned(
            raw_id=raw_id, text=text, lang=lang,
            word_count=word_count, cleaned_at=datetime.now(),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record
    finally:
        db.close()


def update_analysis(cleaned_id, sentiment_label, sentiment_score,
                    risk_level, risk_type, entities, summary):
    """回填分析结果（C 调用）"""
    db = SessionLocal()
    try:
        db.query(OpinionCleaned).filter(OpinionCleaned.id == cleaned_id).update({
            "sentiment_label": sentiment_label,
            "sentiment_score": sentiment_score,
            "risk_level": risk_level,
            "risk_type": risk_type,
            "entities": entities,
            "summary": summary,
            "analyzed_at": datetime.now(),
        })
        db.commit()
    finally:
        db.close()


def get_opinions(page=1, page_size=20, risk_level=None, lang=None,
                 source_name=None, keyword=None) -> tuple[list[OpinionCleaned], int]:
    """分页查询舆情（B 调用），返回 (列表, 总数)"""
    db = SessionLocal()
    try:
        q = db.query(OpinionCleaned)
        if risk_level:
            q = q.filter(OpinionCleaned.risk_level == risk_level)
        if lang:
            q = q.filter(OpinionCleaned.lang == lang)
        if source_name:
            q = q.join(OpinionRaw).filter(OpinionRaw.source_name == source_name)
        if keyword:
            q = q.filter(OpinionCleaned.text.contains(keyword))
        total = q.count()
        items = q.order_by(desc(OpinionCleaned.id)).offset((page - 1) * page_size).limit(page_size).all()
        return items, total
    finally:
        db.close()


def get_unanalyzed(limit=100) -> list[OpinionCleaned]:
    """获取未分析的记录（C 轮询用）"""
    db = SessionLocal()
    try:
        return db.query(OpinionCleaned).filter(OpinionCleaned.sentiment_label == None) \
                 .order_by(OpinionCleaned.id).limit(limit).all()
    finally:
        db.close()


# ═══════════════════════════════ alerts ═══════════════════════════════

def insert_alert(opinion_id, level, rule, title, message) -> Alert:
    """插入预警（C 调用）"""
    db = SessionLocal()
    try:
        record = Alert(
            opinion_id=opinion_id, level=level, rule=rule,
            title=title, message=message, created_at=datetime.now(),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record
    finally:
        db.close()


def get_active_alerts(level=None, limit=50) -> list[Alert]:
    """获取活跃预警（B 调用）"""
    db = SessionLocal()
    try:
        q = db.query(Alert).filter(Alert.status == "active")
        if level:
            q = q.filter(Alert.level == level)
        return q.order_by(desc(Alert.created_at)).limit(limit).all()
    finally:
        db.close()


def resolve_alert(alert_id: int):
    """标记预警为已处置"""
    db = SessionLocal()
    try:
        db.query(Alert).filter(Alert.id == alert_id).update({
            "status": "resolved", "resolved_at": datetime.now(),
        })
        db.commit()
    finally:
        db.close()


def mark_alert_skipped(opinion_id: int):
    """标记某条舆情已评估但无需预警，插入一条 skip 记录防止重复轮询"""
    db = SessionLocal()
    try:
        # 检查是否已有 skip 记录，避免重复插入
        existing = db.query(Alert).filter(
            Alert.opinion_id == opinion_id,
            Alert.level == "none",
        ).first()
        if existing:
            return
        record = Alert(
            opinion_id=opinion_id,
            level="none",
            rule="no_alert",
            title="无需预警",
            message="风险评估后判定无需预警",
            status="skipped",
            created_at=datetime.now(),
        )
        db.add(record)
        db.commit()
    finally:
        db.close()


# ═══════════════════════════════ reports ═══════════════════════════════

def insert_report(title, type_, time_start, time_end, content) -> Report:
    """写入报告（去重：同类型+同标题已存在则返回已有记录，不重复插入）"""
    db = SessionLocal()
    try:
        existing = db.query(Report).filter(
            Report.type == type_, Report.title == title
        ).first()
        if existing:
            return existing
        record = Report(
            title=title, type=type_, time_start=time_start,
            time_end=time_end, content=content, generated_at=datetime.now(),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record
    finally:
        db.close()


def get_reports(type_=None, limit=20) -> list[Report]:
    """获取报告列表（B 调用）"""
    db = SessionLocal()
    try:
        q = db.query(Report)
        if type_:
            q = q.filter(Report.type == type_)
        return q.order_by(desc(Report.generated_at)).limit(limit).all()
    finally:
        db.close()


# ═══════════════════════════════ sources_status ═══════════════════════════════

def update_source_status(name, category, status, articles_collected=0,
                         error_log=None, success=False):
    """更新信息源采集状态（D 调用）"""
    db = SessionLocal()
    try:
        row = db.query(SourceStatus).filter(SourceStatus.name == name).first()
        now = datetime.now()
        if row:
            row.last_crawl_at = now
            row.status = status
            if success:
                row.last_success_at = now
                row.articles_collected += articles_collected
            if error_log:
                row.error_log = error_log
        else:
            row = SourceStatus(
                name=name, category=category, status=status,
                last_crawl_at=now, articles_collected=articles_collected,
                error_log=error_log,
            )
            if success:
                row.last_success_at = now
            db.add(row)
        db.commit()
    finally:
        db.close()


def get_sources_status() -> list[SourceStatus]:
    """获取所有信息源状态"""
    db = SessionLocal()
    try:
        return db.query(SourceStatus).order_by(SourceStatus.name).all()
    finally:
        db.close()
