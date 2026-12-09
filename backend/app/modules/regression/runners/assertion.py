"""回归测试内容断言引擎：文本相似度 + AI 语义判定。

使用方式：
  1. 结构验证通过后，若有 expected_answer，调用 assert_answer()
  2. assert_answer 先做整体文本相似度（TF-IDF + 余弦）
  3. 相似度 >= 阈值（默认 0.5）→ 通过
  4. 相似度 < 阈值 → 降级到 AI 整体语义判定
  5. AI 判定失败或调用异常 → 不通过（fail closed）
"""
from __future__ import annotations

import logging
from typing import Any

from ..domain import RegressionAssertionResult
from .constants import ASSERTION_AI_MAX_TOKENS, ASSERTION_SIMILARITY_THRESHOLD

logger = logging.getLogger(__name__)


def text_similarity(actual: str, expected: str) -> float:
    """TF-IDF 字符级 n-gram + 余弦相似度。

    推荐使用 sklearn；若不可用退化为 difflib 编辑距离比。
    """
    if not actual or not expected:
        return 0.0
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity

        vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(2, 4))
        vecs = vectorizer.fit_transform([actual, expected])
        return float(cosine_similarity(vecs[0:1], vecs[1:2])[0][0])
    except ImportError:
        from difflib import SequenceMatcher

        return SequenceMatcher(None, actual, expected).ratio()


async def _ai_judge(
    question: str,
    expected_answer: str,
    actual_answer: str,
    llm_client: Any,
) -> tuple[bool, str]:
    """调用 LLM 判定实际回答是否在语义上等价于期望回答。

    返回 (passed, reason)。
    AI 调用失败也视为不通过（fail closed）。
    """
    try:
        result = await llm_client.complete(
            messages=[
                {
                    "role": "user",
                    "content": (
                        f"判断「实际回答」在语义上是否等价于「期望回答」。\n\n"
                        f"问题：{question}\n"
                        f"期望回答：{expected_answer}\n"
                        f"实际回答：{actual_answer}\n\n"
                        f"请输出 JSON（只输出 JSON，不要其他内容）：\n"
                        f'{{"passed": true/false, "reason": "一句话说明原因"}}\n\n'
                        f"注意：语义等价即可，允许措辞不同、顺序不同、详略不同。"
                    ),
                }
            ],
            max_tokens=ASSERTION_AI_MAX_TOKENS,
        )
        import json

        parsed = json.loads(result)
        passed = bool(parsed.get("passed", False))
        reason = str(parsed.get("reason", ""))
        return passed, reason
    except Exception as exc:
        logger.warning("AI 判定调用失败: %s", exc)
        return False, f"AI 判定调用异常: {exc}"


async def assert_answer(
    question: str,
    expected_answer: str,
    actual_answer: str,
    *,
    llm_client: Any = None,
) -> RegressionAssertionResult:
    """两级断言流水线入口。

    Tier 1: 整体文本相似度（TF-IDF + 余弦）
    Tier 2: AI 整体语义判定（LLM）

    返回 RegressionAssertionResult：
      path="answer.content"
      operator: "similarity" | "ai_judge"
      expected: 期望答案
      actual: 实际答案
      passed: 是否通过
    """
    # Tier 1: 整体文本相似度
    score = text_similarity(actual_answer, expected_answer)
    if score >= ASSERTION_SIMILARITY_THRESHOLD:
        return RegressionAssertionResult(
            path="answer.content",
            operator="similarity",
            expected=expected_answer,
            actual=actual_answer,
            passed=True,
        )

    # Tier 2: AI 整体语义判定
    if llm_client is not None:
        ai_passed, ai_reason = await _ai_judge(
            question, expected_answer, actual_answer, llm_client
        )
        return RegressionAssertionResult(
            path="answer.content",
            operator="ai_judge",
            expected=expected_answer,
            actual=actual_answer,
            passed=ai_passed,
        )

    # 无 LLM 时，相似度不通过 = 不通过
    return RegressionAssertionResult(
        path="answer.content",
        operator="similarity",
        expected=expected_answer,
        actual=actual_answer,
        passed=False,
    )