"""
舆情预警 Agent — AlertAgent
==============================

基于 AnalyzerAgent 的分析结果，通过规则引擎判定红/橙/黄三级预警，
生成预警消息并写入数据库 alerts 表。

功能:
  - 规则引擎: 风险等级×情感×风险类型 → 红/橙/黄/无预警
  - LLM 增强: 可选 LLM 生成详细预警消息和处置建议
  - 数据库持久化: 写入 alerts 表（status=active）
  - 批量处理: 批量分析结果 → 批量生成预警
  - 自动轮询: 从数据库取未分析舆情 → 分析 → 预警

使用方式:
    from agent.alerter import AlertAgent

    alerter = AlertAgent()
    alert = alerter.evaluate(analysis_result)
    # -> {"level": "red", "rule": "high_negative_risk", ...}

    # 自动流水线: 分析 + 预警
    alerter = AlertAgent(analyzer=AnalyzerAgent())
    alert = alerter.analyze_and_alert("产品出现严重质量问题...")
"""

import json
import logging
from datetime import datetime
from typing import Optional, Union, Any

from .base import BaseAgent
from utils.logger import get_logger
from agent.prompts.alerter_prompt import (
    ALERTER_SYSTEM_PROMPT,
    ALERT_LEVELS,
    RISK_TYPE_CN,
    SENTIMENT_CN,
    ALERT_RULES,
    NO_ALERT_CONDITIONS,
)


# ═══════════════════════════════════════════════════════════
# AlertAgent
# ═══════════════════════════════════════════════════════════

class AlertAgent(BaseAgent):
    """
    舆情预警 Agent — 基于分析结果判定预警等级并生成预警通知。

    核心流程:
        分析结果 → 规则引擎判定等级 → (可选 LLM 增强) → 写入数据库

    使用方式:
        # 方式 1: 传入已有分析结果
        alerter = AlertAgent()
        result = alerter.evaluate(analysis_dict)

        # 方式 2: 传入 AnalyzerAgent 自动流水线
        alerter = AlertAgent(analyzer=AnalyzerAgent())
        result = alerter.analyze_and_alert("舆情文本")

        # 方式 3: 批量处理
        results = alerter.evaluate_batch([analysis1, analysis2, ...])
    """

    def __init__(
        self,
        analyzer=None,
        use_llm_enhance: bool = True,
        llm=None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.1,
        auto_save: bool = True,
        name: str = "AlertAgent",
        **kwargs,
    ):
        """
        参数:
            analyzer: AnalyzerAgent 实例（启用 analyze_and_alert 自动流水线）
            use_llm_enhance: 是否使用 LLM 生成详细预警消息（否则用模板）
            llm: 直接传入 LLM 实例
            provider: LLM 提供商
            model: 模型名称
            temperature: 温度参数
            auto_save: 是否自动保存预警到数据库
            name: Agent 名称
        """
        super().__init__(
            llm=llm,
            provider=provider,
            model=model,
            temperature=temperature,
            name=name,
            **kwargs,
        )
        self._system_prompt = ALERTER_SYSTEM_PROMPT
        self._tools: list = []
        self._analyzer = analyzer
        self.use_llm_enhance = use_llm_enhance
        self.auto_save = auto_save
        self.logger = get_logger(self.name)

    @property
    def system_prompt(self) -> str:
        return self._system_prompt

    @system_prompt.setter
    def system_prompt(self, prompt: str):
        self._system_prompt = prompt
        self._built = False

    @property
    def tools(self) -> list:
        return self._tools

    @property
    def analyzer(self):
        return self._analyzer

    @analyzer.setter
    def analyzer(self, analyzer):
        self._analyzer = analyzer

    # ═══════════════════════════════════════════════════════════
    # 核心: 预警评估
    # ═══════════════════════════════════════════════════════════

    def evaluate(self, analysis: dict, opinion_id: Optional[int] = None) -> Optional[dict]:
        """
        对单条分析结果进行预警评估。

        参数:
            analysis: AnalyzerAgent 的分析结果字典
                {
                    "sentiment_label": "negative",
                    "sentiment_score": 0.85,
                    "risk_level": "high",
                    "risk_type": "environmental",
                    "entities": [...],
                    "summary": "...",
                }
            opinion_id: 关联的 opinions_cleaned 记录 ID（用于数据库回填）

        返回:
            {
                "level": "red",
                "rule": "high_negative_risk",
                "title": "...",
                "message": "...",
                "suggestion": "...",
                "alert_id": 1,          # 仅 auto_save=True 时有
                "opinion_id": 123,       # 传入时返回
            }
            或 None（无需预警）
        """
        if not analysis:
            return None

        # 1. 检查是否需要预警
        alert_level = self._determine_alert_level(analysis)
        if alert_level is None:
            self.logger.debug("无需预警")
            return None

        # 2. 获取命中规则
        rule = self._get_matched_rule(analysis)
        rule_name = rule["rule"] if rule else "unknown"

        # 3. 生成预警内容
        if self.use_llm_enhance and self._llm:
            enhanced = self._generate_llm_alert(analysis, alert_level, rule_name)
        else:
            enhanced = {}

        title = enhanced.get("title") or self._generate_title(analysis, alert_level)
        message = enhanced.get("message") or self._generate_message(analysis, alert_level, rule_name)
        suggestion = enhanced.get("suggestion", "")
        impact_scope = enhanced.get("impact_scope", "")

        # 4. 构建预警对象
        alert = {
            "level": alert_level,
            "rule": rule_name,
            "title": title,
            "message": message,
            "suggestion": suggestion,
            "impact_scope": impact_scope,
            "opinion_id": opinion_id,
            "sentiment_label": analysis.get("sentiment_label"),
            "sentiment_score": analysis.get("sentiment_score"),
            "risk_level": analysis.get("risk_level"),
            "risk_type": analysis.get("risk_type"),
            "summary": analysis.get("summary", ""),
            "entities": analysis.get("entities", []),
        }

        # 5. 保存到数据库
        if self.auto_save:
            alert_id = self._save_alert(alert)
            alert["alert_id"] = alert_id
            self.logger.info(
                f"[{ALERT_LEVELS[alert_level]['emoji']} {ALERT_LEVELS[alert_level]['label']}] "
                f"{title[:50]} (alert_id={alert_id})"
            )

        return alert

    def evaluate_batch(
        self,
        analyses: list[dict],
        opinion_ids: Optional[list[Optional[int]]] = None,
    ) -> list[Optional[dict]]:
        """
        批量评估多条分析结果。

        参数:
            analyses: 分析结果字典列表
            opinion_ids: 对应的 opinions_cleaned ID 列表（可选）

        返回:
            预警结果列表，无需预警的条目为 None
        """
        results = []
        total = len(analyses)
        self.logger.info(f"批量预警评估开始: {total} 条")

        for i, analysis in enumerate(analyses):
            try:
                oid = opinion_ids[i] if opinion_ids and i < len(opinion_ids) else None
                alert = self.evaluate(analysis, opinion_id=oid)
                results.append(alert)
            except Exception as e:
                self.logger.error(f"第 {i} 条预警评估失败: {e}")
                results.append(None)

        # 统计
        alert_count = sum(1 for r in results if r is not None)
        by_level = {}
        for r in results:
            if r:
                by_level[r["level"]] = by_level.get(r["level"], 0) + 1
        level_summary = ", ".join(
            f"{ALERT_LEVELS.get(lv, {}).get('emoji', '')} {lv}={cnt}"
            for lv, cnt in sorted(by_level.items())
        )
        self.logger.info(f"批量评估完成: {alert_count}/{total} 条触发预警 ({level_summary})")

        return results

    # ═══════════════════════════════════════════════════════════
    # 自动流水线: 分析 → 预警
    # ═══════════════════════════════════════════════════════════

    def analyze_and_alert(
        self,
        text: str,
        lang: str = "auto",
        opinion_id: Optional[int] = None,
    ) -> Optional[dict]:
        """
        一站式: 文本分析 → 预警评估 → 数据库持久化。

        参数:
            text: 舆情文本
            lang: 语种
            opinion_id: 关联的 opinions_cleaned ID

        返回:
            预警结果，或 None（无需预警/无分析器）
        """
        if not self._analyzer:
            self.logger.warning("未设置 AnalyzerAgent，无法进行自动分析")
            return None

        analysis = self._analyzer.analyze(text, lang=lang)
        return self.evaluate(analysis, opinion_id=opinion_id)

    def analyze_batch_and_alert(
        self,
        texts: list[str],
        langs: Optional[list[str]] = None,
        opinion_ids: Optional[list[Optional[int]]] = None,
    ) -> list[Optional[dict]]:
        """
        批量: 文本分析 → 预警评估。

        参数:
            texts: 文本列表
            langs: 语种列表（可选）
            opinion_ids: opinions_cleaned ID 列表（可选）

        返回:
            预警结果列表
        """
        if not self._analyzer:
            self.logger.warning("未设置 AnalyzerAgent，无法进行自动分析")
            return []

        analyses = []
        for i, text in enumerate(texts):
            lang = langs[i] if langs and i < len(langs) else "auto"
            try:
                analysis = self._analyzer.analyze(text, lang=lang)
                analyses.append(analysis)
            except Exception as e:
                self.logger.error(f"第 {i} 条分析失败: {e}")
                analyses.append(None)

        return self.evaluate_batch(analyses, opinion_ids=opinion_ids)

    # ═══════════════════════════════════════════════════════════
    # 数据库轮询: 取未分析数据 → 分析 → 预警
    # ═══════════════════════════════════════════════════════════

    def poll_and_alert(self, limit: int = 20) -> list[Optional[dict]]:
        """
        从数据库取未分析的舆情 → 分析 → 预警 → 回填。

        参数:
            limit: 一次最多处理的条数

        返回:
            预警结果列表
        """
        if not self._analyzer:
            self.logger.warning("未设置 AnalyzerAgent，无法进行自动分析")
            return []

        try:
            from db.crud import get_unanalyzed
            opinions = get_unanalyzed(limit=limit)
        except Exception as e:
            self.logger.error(f"读取数据库失败: {e}")
            return []

        if not opinions:
            self.logger.info("没有待分析的新舆情")
            return []

        self.logger.info(f"从数据库取到 {len(opinions)} 条待分析舆情")

        results = []
        for opinion in opinions:
            try:
                # 分析并回填数据库
                analysis = self._analyzer.analyze_and_save(opinion.text, db_opinion=opinion)
                # 预警评估
                alert = self.evaluate(analysis, opinion_id=opinion.id)
                results.append(alert)
            except Exception as e:
                self.logger.error(f"opinion_id={opinion.id} 处理失败: {e}")
                results.append(None)

        alert_count = sum(1 for r in results if r is not None)
        self.logger.info(f"轮询完成: 处理 {len(opinions)} 条，触发 {alert_count} 条预警")
        return results

    # ═══════════════════════════════════════════════════════════
    # 规则引擎
    # ═══════════════════════════════════════════════════════════

    def _determine_alert_level(self, analysis: dict) -> Optional[str]:
        """
        根据分析结果判定预警等级。

        返回:
            "red" / "orange" / "yellow" / None
        """
        # 先检查是否无需预警
        for no_alert_cond in NO_ALERT_CONDITIONS:
            if no_alert_cond(analysis):
                return None

        # 按优先级匹配规则（列表顺序 = 优先级）
        for rule in ALERT_RULES:
            try:
                if rule["condition"](analysis):
                    return rule["level"]
            except Exception:
                continue

        return None

    def _get_matched_rule(self, analysis: dict) -> Optional[dict]:
        """获取匹配的第一条规则"""
        for rule in ALERT_RULES:
            try:
                if rule["condition"](analysis):
                    return rule
            except Exception:
                continue
        return None

    # ═══════════════════════════════════════════════════════════
    # 消息生成
    # ═══════════════════════════════════════════════════════════

    def _generate_title(self, analysis: dict, level: str) -> str:
        """生成预警标题"""
        risk_type_cn = RISK_TYPE_CN.get(analysis.get("risk_type", "other"), "综合")
        summary = analysis.get("summary", "")
        short = summary[:40] if len(summary) > 40 else summary

        prefix = ALERT_LEVELS.get(level, {}).get("label", "预警")
        return f"[{prefix}] {risk_type_cn}风险 — {short}"

    def _generate_message(self, analysis: dict, level: str, rule: str) -> str:
        """生成预警详情消息（模板方法）"""
        sentiment = analysis.get("sentiment_label", "neutral")
        sentiment_cn = SENTIMENT_CN.get(sentiment, "未知")
        score = analysis.get("sentiment_score", 0.0)
        risk_level = analysis.get("risk_level", "low")
        risk_type_cn = RISK_TYPE_CN.get(analysis.get("risk_type", "other"), "综合")
        summary = analysis.get("summary", "")
        entities = analysis.get("entities", [])

        # 构建实体描述
        entity_desc = ""
        if entities:
            names = [e.get("name", "") for e in entities if e.get("name")]
            if names:
                entity_desc = f"涉及实体: {', '.join(names[:5])}"

        level_info = ALERT_LEVELS.get(level, {})

        msg_parts = [
            f"【{level_info.get('emoji', '')} {level_info.get('label', '预警')}】",
            f"",
            f"风险等级: {risk_level.upper()} | 情感倾向: {sentiment_cn}({score}) | 风险类型: {risk_type_cn}",
            f"触发规则: {rule}",
            f"",
            f"事件摘要: {summary}",
        ]
        if entity_desc:
            msg_parts.append(f"{entity_desc}")

        level_desc = level_info.get("description", "")
        if level_desc:
            msg_parts.append(f"")
            msg_parts.append(f"处置建议: {level_desc}")

        return "\n".join(msg_parts)

    def _generate_llm_alert(
        self,
        analysis: dict,
        level: str,
        rule: str,
    ) -> dict:
        """
        使用 LLM 生成增强的预警消息。
        返回 {"title": ..., "message": ..., "suggestion": ..., "impact_scope": ...}
        """
        try:
            # 构建 LLM 提示
            prompt = self._build_llm_prompt(analysis, level, rule)
            raw_result = self.run(prompt)

            # 解析 JSON
            from utils.helpers import extract_json
            parsed = extract_json(raw_result)
            if parsed and isinstance(parsed, dict):
                # 验证必填字段
                validated = {
                    "title": str(parsed.get("title", ""))[:100],
                    "message": str(parsed.get("message", ""))[:500],
                    "suggestion": str(parsed.get("suggestion", ""))[:200],
                    "impact_scope": str(parsed.get("impact_scope", ""))[:200],
                }
                if validated["title"] and validated["message"]:
                    return validated
                self.logger.warning("LLM 返回的预警内容不完整，使用模板")
            else:
                self.logger.warning("LLM 返回非 JSON，使用模板")
        except Exception as e:
            self.logger.warning(f"LLM 增强预警失败: {e}")

        return {}

    def _build_llm_prompt(self, analysis: dict, level: str, rule: str) -> str:
        """构建 LLM 预警生成提示词"""
        sentiment = analysis.get("sentiment_label", "neutral")
        score = analysis.get("sentiment_score", 0.0)
        risk_level = analysis.get("risk_level", "low")
        risk_type = analysis.get("risk_type", "other")
        risk_type_cn = RISK_TYPE_CN.get(risk_type, "综合")
        summary = analysis.get("summary", "")
        entities = analysis.get("entities", [])
        level_info = ALERT_LEVELS.get(level, {})

        parts = [
            f"请生成一条{level_info.get('label', '预警')}通知。",
            f"",
            f"## 舆情分析结果",
            f"情感倾向: {sentiment} (得分: {score})",
            f"风险等级: {risk_level}",
            f"风险类型: {risk_type_cn}",
            f"触发规则: {rule}",
            f"预警等级: {level} ({level_info.get('description', '')})",
            f"事件摘要: {summary}",
        ]

        if entities:
            parts.append(f"涉及实体: {json.dumps(entities, ensure_ascii=False)}")

        parts.append(
            f"\n请严格按照系统提示中的 JSON 格式输出，不要包含 markdown 代码块标记。"
        )

        return "\n".join(parts)

    # ═══════════════════════════════════════════════════════════
    # 数据库存储
    # ═══════════════════════════════════════════════════════════

    def _save_alert(self, alert: dict) -> Optional[int]:
        """
        将预警写入数据库 alerts 表。

        返回:
            alert_id 或 None（写入失败）
        """
        try:
            from db.crud import insert_alert

            record = insert_alert(
                opinion_id=alert.get("opinion_id") or 0,
                level=alert["level"],
                rule=alert["rule"],
                title=alert["title"],
                message=self._format_db_message(alert),
            )
            return record.id
        except Exception as e:
            self.logger.error(f"预警写入数据库失败: {e}")
            return None

    @staticmethod
    def _format_db_message(alert: dict) -> str:
        """格式化数据库存储的预警详情"""
        parts = [
            f"风险等级: {alert.get('risk_level', '?').upper()}",
            f"情感倾向: {alert.get('sentiment_label', '?')} ({alert.get('sentiment_score', 0)})",
            f"风险类型: {RISK_TYPE_CN.get(alert.get('risk_type', ''), alert.get('risk_type', '?'))}",
            f"触发规则: {alert['rule']}",
            f"事件摘要: {alert.get('summary', '')}",
            f"",
            f"预警消息: {alert.get('message', '')}",
        ]
        if alert.get("suggestion"):
            parts.append(f"处置建议: {alert['suggestion']}")
        if alert.get("impact_scope"):
            parts.append(f"影响范围: {alert['impact_scope']}")
        return "\n".join(parts)

    # ═══════════════════════════════════════════════════════════
    # 统计查询
    # ═══════════════════════════════════════════════════════════

    @staticmethod
    def get_stats() -> dict:
        """获取预警统计信息"""
        try:
            from sqlalchemy import func
            from db.database import SessionLocal
            from db.models import Alert

            db = SessionLocal()
            try:
                total = db.query(func.count(Alert.id)).scalar()
                active = db.query(func.count(Alert.id)).filter(Alert.status == "active").scalar()
                by_level = {}
                for level in ("red", "orange", "yellow"):
                    cnt = db.query(func.count(Alert.id)).filter(
                        Alert.level == level, Alert.status == "active"
                    ).scalar()
                    by_level[level] = cnt

                return {
                    "total": total or 0,
                    "active": active or 0,
                    "by_level": by_level,
                }
            finally:
                db.close()
        except Exception as e:
            return {"error": str(e)}

    # ═══════════════════════════════════════════════════════════
    # 预警查询与处置（README 约定接口）
    # ═══════════════════════════════════════════════════════════

    def get_active_alerts(
        self,
        level: Optional[str] = None,
        limit: int = 50,
    ) -> list:
        """
        获取活跃预警列表。

        参数:
            level: 筛选预警等级（"red" / "orange" / "yellow"，不传则返回全部）
            limit: 最大返回条数

        返回:
            Alert 模型对象列表，每对象含 id, level, rule, title, message,
            status, opinion_id, created_at 等属性

        使用方式:
            alerter = AlertAgent()
            red_alerts = alerter.get_active_alerts(level="red")
            all_alerts = alerter.get_active_alerts()
        """
        try:
            from db.crud import get_active_alerts as _get_active_alerts
            return _get_active_alerts(level=level, limit=limit)
        except Exception as e:
            self.logger.error(f"获取活跃预警失败: {e}")
            return []

    def resolve(self, alert_id: int, dismissed: bool = False) -> bool:
        """
        处置/关闭预警。

        参数:
            alert_id: 预警 ID
            dismissed: True=标记为忽略，False=标记为已处置(resolved)

        返回:
            是否操作成功

        使用方式:
            alerter = AlertAgent()
            alerter.resolve(alert_id=5)           # 标记为已处置
            alerter.resolve(alert_id=5, dismissed=True)  # 标记为忽略
        """
        try:
            if dismissed:
                from db.database import SessionLocal
                from db.models import Alert
                from datetime import datetime
                db = SessionLocal()
                try:
                    db.query(Alert).filter(Alert.id == alert_id).update({
                        "status": "dismissed",
                        "resolved_at": datetime.now(),
                    })
                    db.commit()
                    self.logger.info(f"预警 {alert_id} 已标记为忽略 (dismissed)")
                    return True
                finally:
                    db.close()
            else:
                from db.crud import resolve_alert
                resolve_alert(alert_id)
                self.logger.info(f"预警 {alert_id} 已处置 (resolved)")
                return True
        except Exception as e:
            self.logger.error(f"处置预警 {alert_id} 失败: {e}")
            return False

    def __repr__(self) -> str:
        has_analyzer = self._analyzer is not None
        return f"<{self.name} analyzer={has_analyzer} llm_enhance={self.use_llm_enhance}>"


# ═══════════════════════════════════════════════════════════
# 快捷函数
# ═══════════════════════════════════════════════════════════

def evaluate_alert(analysis: dict, **kwargs) -> Optional[dict]:
    """
    快捷评估函数 — 一行代码评估单条分析结果。

    参数:
        analysis: AnalyzerAgent 分析结果
        **kwargs: 传递给 AlertAgent 的参数

    返回:
        预警结果或 None
    """
    alerter = AlertAgent(**kwargs)
    return alerter.evaluate(analysis)


def analyze_and_alert(text: str, analyzer=None, **kwargs) -> Optional[dict]:
    """
    快捷分析预警函数 — 一行代码完成文本分析+预警。

    参数:
        text: 舆情文本
        analyzer: AnalyzerAgent 实例（未传则自动创建）
        **kwargs: 传递给 AlertAgent 的参数

    返回:
        预警结果或 None
    """
    if analyzer is None:
        from agent.analyzer import AnalyzerAgent
        analyzer = AnalyzerAgent()

    alerter = AlertAgent(analyzer=analyzer, **kwargs)
    return alerter.analyze_and_alert(text)
