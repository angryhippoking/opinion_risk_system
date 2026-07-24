"""SQLAlchemy 模型 — 5 张表"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Float, Boolean, DateTime, ForeignKey
from db.database import Base


class OpinionRaw(Base):
    __tablename__ = "opinions_raw"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_name = Column(String(200), nullable=False, comment="来源名称")
    source_category = Column(String(50), nullable=False, comment="来源类别")
    url = Column(String(2048), nullable=False, comment="原文URL")
    title = Column(String(1000), nullable=True, comment="标题")
    content = Column(Text, nullable=False, comment="正文（原始编码）")
    lang = Column(String(10), nullable=False, comment="语种代码")
    raw_html = Column(Text, nullable=True, comment="原始HTML")
    collected_at = Column(DateTime, nullable=False, default=datetime.now, comment="系统采集时间")
    published_at = Column(DateTime, nullable=True, comment="文章发布时间（从页面提取，可能为空）")
    cleaned = Column(Boolean, nullable=False, default=False, comment="是否已清洗")


class OpinionCleaned(Base):
    __tablename__ = "opinions_cleaned"

    id = Column(Integer, primary_key=True, autoincrement=True)
    raw_id = Column(Integer, ForeignKey("opinions_raw.id"), nullable=False, comment="关联原始记录")
    text = Column(Text, nullable=False, comment="清洗后纯文本（UTF-8）")
    lang = Column(String(10), nullable=False, comment="语种代码")
    word_count = Column(Integer, nullable=False, default=0, comment="词数")
    cleaned_at = Column(DateTime, nullable=False, default=datetime.now, comment="清洗时间")

    # C 回填
    sentiment_label = Column(String(10), nullable=True, comment="positive / negative / neutral")
    sentiment_score = Column(Float, nullable=True, comment="情感置信度 0.0~1.0")
    risk_level = Column(String(10), nullable=True, comment="high / medium / low")
    risk_type = Column(String(30), nullable=True, comment="political/labor/environmental/quality/other")
    entities = Column(Text, nullable=True, comment="JSON: [{'name':'xx','type':'brand'}]")
    summary = Column(Text, nullable=True, comment="一句话摘要（中文）")
    analyzed_at = Column(DateTime, nullable=True, comment="分析完成时间")


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    opinion_id = Column(Integer, ForeignKey("opinions_cleaned.id"), nullable=False, comment="关联分析记录")
    level = Column(String(10), nullable=False, comment="red / orange / yellow")
    rule = Column(String(100), nullable=False, comment="触发规则")
    title = Column(String(500), nullable=False, comment="预警标题")
    message = Column(Text, nullable=False, comment="预警详情")
    status = Column(String(20), nullable=False, default="active", comment="active / resolved / dismissed")
    created_at = Column(DateTime, nullable=False, default=datetime.now, comment="创建时间")
    resolved_at = Column(DateTime, nullable=True, comment="处置时间")


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(500), nullable=False, comment="报告标题")
    type = Column(String(20), nullable=False, comment="daily / weekly / adhoc")
    time_start = Column(DateTime, nullable=False, comment="覆盖时间起点")
    time_end = Column(DateTime, nullable=False, comment="覆盖时间终点")
    content = Column(Text, nullable=False, comment="报告正文（Markdown）")
    generated_at = Column(DateTime, nullable=False, default=datetime.now, comment="生成时间")


class SourceStatus(Base):
    __tablename__ = "sources_status"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False, unique=True, comment="来源名称")
    category = Column(String(50), nullable=False, comment="来源类别")
    last_crawl_at = Column(DateTime, nullable=True, comment="最近采集时间")
    last_success_at = Column(DateTime, nullable=True, comment="最近成功时间")
    articles_collected = Column(Integer, nullable=False, default=0, comment="累计采集数")
    status = Column(String(20), nullable=False, default="pending", comment="pending/running/success/error")
    error_log = Column(Text, nullable=True, comment="最近错误信息")
