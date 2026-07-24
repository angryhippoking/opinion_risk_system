"""
舆情分析 Agent — AnalyzerAgent
==============================

对清洗后的舆情文本进行全维度分析，返回结构化分析结果。

功能:
  - 情感分析（positive / negative / neutral）
  - 风险分级（high / medium / low）
  - 风险类型分类（political / labor / environmental / quality / other）
  - 实体提取（品牌 / 人物 / 地点 / 组织）
  - 中文摘要生成
  - 相似案例检索（RAG 知识库）

使用方式:
    from agent.analyzer import AnalyzerAgent

    agent = AnalyzerAgent()
    result = agent.analyze("产品存在严重质量问题，消费者投诉不断")
    print(result["sentiment_label"])   # "negative"
    print(result["risk_level"])        # "high"

    # 也支持直接传入 OpinionCleaned 对象
    from db.models import OpinionCleaned
    result = agent.analyze(opinion_obj)

    # 批量分析
    results = agent.analyze_batch(["文本1", "文本2", "文本3"])
"""

import json
import logging
from datetime import datetime
from typing import Optional, Union, Any

from .base import BaseAgent
from utils.logger import get_logger
from agent.prompts.analyzer_prompt import ANALYZER_SYSTEM_PROMPT


# ═══════════════════════════════════════════════════════════
# AnalyzerAgent
# ═══════════════════════════════════════════════════════════

class AnalyzerAgent(BaseAgent):
    """
    舆情分析 Agent — 对舆情文本进行全维度自动分析。

    继承 BaseAgent，通过 LLM（DeepSeek / OpenAI / Ollama）实现
    情感分析、风险分级、实体提取、摘要生成，并集成 RAG 知识库
    检索相似案例作为分析参考。
    """

    def __init__(
        self,
        use_knowledge_base: bool = True,
        knowledge_base_top_k: int = 3,
        llm=None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.1,
        name: str = "AnalyzerAgent",
        **kwargs,
    ):
        """
        参数:
            use_knowledge_base: 是否启用 RAG 知识库检索相似案例
            knowledge_base_top_k: 检索相似案例的条数
            llm: 直接传入 LLM 实例
            provider: LLM 提供商（deepseek / openai / ollama）
            model: 模型名称
            temperature: 温度参数（分析任务建议低温 0.1~0.3）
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
        self._system_prompt = ANALYZER_SYSTEM_PROMPT
        self._tools: list = []
        self.use_knowledge_base = use_knowledge_base
        self.kb_top_k = knowledge_base_top_k
        self._kb = None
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

    # ── 知识库管理 ──────────────────────────────────────────

    def _ensure_knowledge_base(self):
        """确保知识库已初始化"""
        if self._kb is not None:
            return self._kb
        if not self.use_knowledge_base:
            return None
        try:
            from model.knowledge_base import get_knowledge_base
            self._kb = get_knowledge_base()
            if self._kb.is_available:
                self.logger.info(f"知识库已就绪，案例数: {self._kb.case_count}")
            else:
                self.logger.warning("知识库不可用，跳过相似案例检索")
                self._kb = None
        except Exception as e:
            self.logger.warning(f"知识库初始化失败: {e}")
            self._kb = None
        return self._kb

    def set_knowledge_base(self, kb):
        """手动设置知识库实例"""
        self._kb = kb
        self.logger.info("知识库已手动设置")

    # ── 核心分析 ────────────────────────────────────────────

    def analyze(self, text: Union[str, Any], lang: str = "auto") -> dict:
        """
        分析单条舆情文本，返回结构化分析结果。

        参数:
            text: 舆情文本内容，支持两种传入方式：
                - str: 直接传入文本字符串
                - OpinionCleaned: 传入数据库模型对象（自动取 .text 属性）
            lang: 语种代码（自动检测则传 "auto"）

        返回:
            {
                "sentiment_label": "negative",
                "sentiment_score": 0.85,
                "risk_level": "high",
                "risk_type": "environmental",
                "entities": [{"name": "...", "type": "brand"}],
                "summary": "中文摘要",
                "similar_cases": [...]  # 当知识库启用时返回
            }
        """
        # 统一转为文本：支持 str / OpinionCleaned / 任意带 .text 的对象
        if not isinstance(text, str):
            if hasattr(text, "text"):
                text = text.text
            else:
                text = str(text)

        if not text or not text.strip():
            return {
                "sentiment_label": "neutral",
                "sentiment_score": 0.0,
                "risk_level": "low",
                "risk_type": "other",
                "entities": [],
                "summary": "空文本，无法分析",
                "error": "empty_text",
            }

        # 1. 检索相似案例（RAG）
        similar_cases = []
        kb = self._ensure_knowledge_base()
        if kb and kb.is_available:
            try:
                similar_cases = kb.search_similar(text, top_k=self.kb_top_k)
                if similar_cases:
                    self.logger.info(f"检索到 {len(similar_cases)} 个相似案例")
            except Exception as e:
                self.logger.warning(f"相似案例检索失败: {e}")

        # 2. 构建分析提示词
        prompt = self._build_analysis_prompt(text, lang, similar_cases)

        # 3. 调用 LLM 分析
        self.logger.debug(f"分析文本 (前100字): {text[:100]}...")
        raw_result = self.run(prompt)

        # 4. 解析 JSON
        result = self._parse_result(raw_result)

        # 5. 附加相似案例
        if similar_cases:
            result["similar_cases"] = similar_cases

        return result

    def analyze_batch(
        self,
        opinions: Union[list[str], list[Any]],
        batch_size: int = 10,
    ) -> list[dict]:
        """
        批量分析多条舆情。

        参数:
            opinions: 文本字符串列表，或 OpinionCleaned 对象列表
                      （传入对象时自动取其 .text 属性）
            batch_size: 每批条数

        返回:
            分析结果字典列表
        """
        # 统一转为文本列表
        texts = []
        for item in opinions:
            if isinstance(item, str):
                texts.append(item)
            elif hasattr(item, "text"):
                texts.append(item.text)
            else:
                texts.append(str(item))

        results = []
        total = len(texts)
        self.logger.info(f"批量分析开始: {total} 条")

        for i, text in enumerate(texts):
            try:
                result = self.analyze(text)
                result["_index"] = i
                results.append(result)
            except Exception as e:
                self.logger.error(f"第 {i} 条分析失败: {e}")
                results.append({
                    "sentiment_label": "neutral",
                    "sentiment_score": 0.0,
                    "risk_level": "low",
                    "risk_type": "other",
                    "entities": [],
                    "summary": "分析失败",
                    "error": str(e),
                    "_index": i,
                })

            if (i + 1) % batch_size == 0 or i == total - 1:
                self.logger.info(f"批量进度: {i + 1}/{total}")

        return results

    def analyze_and_save(
        self,
        text: Union[str, Any],
        db_opinion=None,
    ) -> dict:
        """
        分析舆情并将结果回填到数据库。

        参数:
            text: 舆情文本（支持 str / OpinionCleaned 对象 / 任意带 .text 的对象）
            db_opinion: OpinionCleaned 对象（含 id），用于回填
                        （不传时自动从 text 提取，如果 text 本身就是 OpinionCleaned 对象）

        返回:
            分析结果字典
        """
        # 保存原始引用（如果 text 本身就是 OpinionCleaned 对象）
        _input_obj = text if not isinstance(text, str) and hasattr(text, "id") else None
        db_opinion = db_opinion or _input_obj

        result = self.analyze(text)

        # 如果提供了数据库对象，回填分析结果
        if db_opinion is not None and hasattr(db_opinion, "id"):
            try:
                from db.crud import update_analysis
                entities_json = json.dumps(
                    result.get("entities", []),
                    ensure_ascii=False,
                )
                update_analysis(
                    cleaned_id=db_opinion.id,
                    sentiment_label=result.get("sentiment_label", "neutral"),
                    sentiment_score=result.get("sentiment_score", 0.0),
                    risk_level=result.get("risk_level", "low"),
                    risk_type=result.get("risk_type", "other"),
                    entities=entities_json,
                    summary=result.get("summary", ""),
                )
                self.logger.info(f"分析结果已回填至 opinions_cleaned id={db_opinion.id}")
            except Exception as e:
                self.logger.warning(f"回填数据库失败: {e}")

        return result

    # ── 内部方法 ────────────────────────────────────────────

    def _build_analysis_prompt(
        self,
        text: str,
        lang: str = "auto",
        similar_cases: Optional[list] = None,
    ) -> str:
        """构建分析提示词"""
        parts = [f"请分析以下舆情文本：\n\n{text}"]

        if lang and lang != "auto":
            parts.append(f"\n语种: {lang}")

        if similar_cases:
            parts.append("\n\n## 参考相似案例")
            for i, case in enumerate(similar_cases[:3], 1):
                parts.append(
                    f"\n案例 {i}: [{case.get('risk_level', '?')}] "
                    f"{case.get('title', '')} "
                    f"(相似度: {case.get('score', 0)})"
                )
                parts.append(f"  内容: {case.get('text', '')[:200]}")

        parts.append(
            "\n\n请严格按照系统提示中的 JSON 格式输出分析结果，"
            "不要包含 markdown 代码块标记，只输出纯 JSON。"
        )

        return "\n".join(parts)

    def _parse_result(self, raw: str) -> dict:
        """解析 LLM 返回的 JSON 结果"""
        # 尝试使用已有的 extract_json 工具（来自 utils.helpers）
        from utils.helpers import extract_json
        try:
            parsed = extract_json(raw)
            if parsed and isinstance(parsed, dict):
                return self._validate_result(parsed)
        except Exception:
            pass

        # 手动解析
        try:
            # 尝试直接 JSON 解析
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return self._validate_result(parsed)
        except json.JSONDecodeError:
            pass

        # 尝试提取 JSON 块
        import re
        json_match = re.search(r'```(?:json)?\s*(\{[\s\S]*?\})\s*```', raw)
        if json_match:
            try:
                parsed = json.loads(json_match.group(1))
                return self._validate_result(parsed)
            except json.JSONDecodeError:
                pass

        # 尝试提取最外层 {}
        brace_match = re.search(r'\{[\s\S]*\}', raw)
        if brace_match:
            try:
                parsed = json.loads(brace_match.group(0))
                if isinstance(parsed, dict):
                    return self._validate_result(parsed)
            except json.JSONDecodeError:
                pass

        # 解析失败，返回默认值
        self.logger.warning(f"JSON 解析失败，原始响应: {raw[:200]}...")
        return {
            "sentiment_label": "neutral",
            "sentiment_score": 0.0,
            "risk_level": "low",
            "risk_type": "other",
            "entities": [],
            "summary": "分析结果解析失败",
            "raw_response": raw[:500],
        }

    def _validate_result(self, result: dict) -> dict:
        """验证并标准化分析结果"""
        validated = {
            "sentiment_label": self._validate_enum(
                result.get("sentiment_label"),
                ["positive", "negative", "neutral"],
                "neutral",
            ),
            "sentiment_score": self._validate_float(
                result.get("sentiment_score"), 0.0, 1.0, 0.5,
            ),
            "risk_level": self._validate_enum(
                result.get("risk_level"),
                ["high", "medium", "low"],
                "low",
            ),
            "risk_type": self._validate_enum(
                result.get("risk_type"),
                ["political", "labor", "environmental", "quality", "other"],
                "other",
            ),
            "entities": self._validate_entities(result.get("entities", [])),
            "summary": str(result.get("summary", "") or ""),
        }
        return validated

    @staticmethod
    def _validate_enum(value, allowed: list, default: str) -> str:
        """验证枚举值"""
        if value in allowed:
            return value
        return default

    @staticmethod
    def _validate_float(value, min_v: float, max_v: float, default: float) -> float:
        """验证浮点数范围"""
        try:
            v = float(value)
            return max(min_v, min(max_v, v))
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _validate_entities(entities) -> list:
        """验证实体列表格式"""
        if not isinstance(entities, list):
            return []
        valid = []
        for ent in entities:
            if isinstance(ent, dict):
                name = ent.get("name", "")
                etype = ent.get("type", "")
                if name and etype:
                    valid.append({"name": str(name), "type": str(etype)})
        return valid


# ═══════════════════════════════════════════════════════════
# 快捷函数
# ═══════════════════════════════════════════════════════════

def analyze_text(text: str, **kwargs) -> dict:
    """
    快捷分析函数 — 一行代码分析单条文本。

    参数:
        text: 舆情文本
        **kwargs: 传递给 AnalyzerAgent 的参数

    返回:
        分析结果字典
    """
    agent = AnalyzerAgent(**kwargs)
    return agent.analyze(text)


def analyze_batch(texts: list[str], **kwargs) -> list[dict]:
    """
    快捷批量分析。

    参数:
        texts: 文本列表
        **kwargs: 传递给 AnalyzerAgent 的参数

    返回:
        分析结果字典列表
    """
    agent = AnalyzerAgent(**kwargs)
    return agent.analyze_batch(texts)
