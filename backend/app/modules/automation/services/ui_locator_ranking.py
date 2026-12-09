"""Normalize and rank Smart UI locator candidates."""

from __future__ import annotations

import re
from typing import Any, Iterable, TypeVar


ElementT = TypeVar("ElementT")

_SOURCE_BONUS = {
    "local_picker": 1000,
    "runtime": 900,
    "imported": 0,
    "manual": 0,
    "ai": -100,
}

_STRATEGY_SCORE = {
    "role": 100,
    "label": 96,
    "placeholder": 94,
    "testid": 92,
    "name": 84,
    "text": 80,
    "css": 60,
    "playwright": 58,
    "xpath": 30,
}


def _normalized_source(value: Any, source_kind: str) -> str:
    if source_kind == "local_picker":
        return "local_picker"
    source = str(value or source_kind or "imported").strip().lower().replace("-", "_")
    if source.startswith("local_picker") or source in {"role", "label", "placeholder", "aria_label", "testid", "name", "text", "css_path"}:
        return "local_picker" if source_kind == "local_picker" else source
    return source or "imported"


def _normalized_strategy(strategy: Any, value: str, source: str) -> str:
    raw = str(strategy or "").strip().lower().replace("-", "_")
    lowered = value.lower()
    if "getbyrole(" in lowered or source == "role":
        return "role"
    if "getbylabel(" in lowered or source in {"label", "aria_label"}:
        return "label"
    if "getbyplaceholder(" in lowered or source == "placeholder":
        return "placeholder"
    if "getbytestid(" in lowered or any(token in lowered for token in ("data-testid", "data-test=", "data-cy=")):
        return "testid"
    if "getbytext(" in lowered or raw == "text" or source == "text":
        return "text"
    if "[name=" in lowered or source == "name":
        return "name"
    if raw == "xpath" or lowered.startswith("xpath=") or lowered.startswith("/html") or lowered.startswith("//"):
        return "xpath"
    if raw in _STRATEGY_SCORE:
        return raw
    if value.startswith("page.") or value.startswith("frameLocator("):
        return "playwright"
    return "css"


def _candidate_score(candidate: dict[str, Any]) -> int:
    value = candidate["value"]
    lowered = value.lower()
    score = _SOURCE_BONUS.get(candidate["source"], 0) + _STRATEGY_SCORE.get(candidate["strategy"], 40)
    try:
        score += max(-50, min(100, int(candidate.get("input_score") or 0)))
    except (TypeError, ValueError):
        pass
    if candidate["runtime_verified"]:
        score += 200
    if candidate["unique"] is True:
        score += 40
    elif candidate["unique"] is False:
        score -= 200
    if candidate["visible"] is True:
        score += 20
    elif candidate["visible"] is False:
        score -= 80
    if len(value) > 120:
        score -= 40
    if lowered.startswith("/html") or lowered.startswith("xpath=/html"):
        score -= 100
    if re.search(r"(?:id|data-[^=]+)=?[\"']?[a-z_-]*\d{3,}[\"']?", value, re.I):
        score -= 80
    nth_count = len(re.findall(r"nth-child|:nth-of-type|\.nth\(", lowered))
    if nth_count:
        score -= 35 * nth_count
    runtime_stats = candidate.get("runtime_stats") if isinstance(candidate.get("runtime_stats"), dict) else {}
    if runtime_stats:
        runtime_key = _locator_signature(candidate["strategy"], value)
        runtime_locators = runtime_stats.get("locators") or {}
        if isinstance(runtime_locators, list):
            runtime_locators = {
                _locator_signature(item.get("strategy"), item.get("value")): item
                for item in runtime_locators
                if isinstance(item, dict)
            }
        runtime_entry = runtime_locators.get(runtime_key) if isinstance(runtime_locators, dict) else None
        if isinstance(runtime_entry, dict):
            try:
                success_rate = float(runtime_entry.get("success_rate") or 0)
            except (TypeError, ValueError):
                success_rate = 0.0
            score += int(success_rate * 2)
            score += min(int(runtime_entry.get("passed") or 0) * 4, 40)
            score -= min(int(runtime_entry.get("failed") or 0) * 6, 60)
    return score


def _locator_signature(strategy: str, value: str) -> str:
    return f"{str(strategy or '').strip().lower()}::{str(value or '').strip()}"


def _merge_locator_candidate(target: dict[str, Any], source: dict[str, Any]) -> dict[str, Any]:
    merged = dict(target)
    target_runtime = target.get("runtime") if isinstance(target.get("runtime"), dict) else {}
    source_runtime = source.get("runtime") if isinstance(source.get("runtime"), dict) else {}
    if target_runtime or source_runtime:
        merged["runtime"] = {**target_runtime, **source_runtime}
    for key, value in source.items():
        if key == "runtime":
            continue
        if key not in merged or merged[key] in (None, "", False) or value is True:
            merged[key] = value
        elif key == "score":
            try:
                merged[key] = max(int(merged[key] or 0), int(value or 0))
            except (TypeError, ValueError):
                pass
    return merged


def normalize_locator_candidates(
    candidates: list[dict[str, Any]] | None,
    *,
    primary_value: str = "",
    primary_strategy: str = "",
    source_kind: str = "imported",
    runtime_stats: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Return deduplicated candidates ordered by runtime stability."""
    raw_candidates: list[dict[str, Any]] = []
    if primary_value:
        raw_candidates.append(
            {
                "strategy": primary_strategy,
                "value": primary_value,
                "source": source_kind,
                "runtime_verified": source_kind == "local_picker",
            }
        )
    raw_candidates.extend(candidates or [])

    merged_candidates: dict[tuple[str, str], dict[str, Any]] = {}
    for raw in raw_candidates:
        if not isinstance(raw, dict):
            continue
        value = str(raw.get("value") or raw.get("selector") or "").strip()
        if not value:
            continue
        source = _normalized_source(raw.get("source"), source_kind)
        strategy = _normalized_strategy(raw.get("strategy"), value, source)
        key = (strategy, value)
        merged_candidates[key] = _merge_locator_candidate(merged_candidates[key], raw) if key in merged_candidates else dict(raw)

    normalized: list[dict[str, Any]] = []
    for raw in merged_candidates.values():
        value = str(raw.get("value") or raw.get("selector") or "").strip()
        source = _normalized_source(raw.get("source"), source_kind)
        runtime_data = raw.get("runtime") if isinstance(raw.get("runtime"), dict) else {}
        runtime_verified = bool(
            raw.get("runtime_verified")
            or raw.get("runtimeVerified")
            or runtime_data.get("checked")
            or runtime_data.get("realTimeChecked")
            or source == "local_picker"
        )
        match_count = raw.get("match_count", raw.get("matchCount", runtime_data.get("matchCount")))
        unique = raw.get("unique", raw.get("isUnique"))
        if unique is None and match_count is not None:
            try:
                unique = int(match_count) == 1
            except (TypeError, ValueError):
                unique = None
        visible = raw.get("visible", raw.get("isVisible", runtime_data.get("isVisible")))
        action_compatible = raw.get("action_compatible", raw.get("isActionCompatible"))
        if action_compatible is None and runtime_data.get("actionTrial"):
            action_compatible = runtime_data.get("actionTrial") == "passed"
        candidate = {
            "strategy": _normalized_strategy(raw.get("strategy"), value, source),
            "value": value,
            "source": source,
            "input_score": raw.get("score", 0),
            "runtime_verified": runtime_verified,
            "match_count": int(match_count) if match_count is not None else None,
            "unique": unique if isinstance(unique, bool) else None,
            "visible": visible if isinstance(visible, bool) else None,
            "action_compatible": action_compatible if isinstance(action_compatible, bool) else None,
        }
        if runtime_stats:
            candidate["runtime_stats"] = runtime_stats
        candidate["score"] = _candidate_score(candidate)
        candidate.pop("input_score", None)
        candidate.pop("runtime_stats", None)
        normalized.append(candidate)

    normalized.sort(key=lambda item: (item["score"], item["runtime_verified"]), reverse=True)
    return normalized


def _is_verified_unique(candidate: dict[str, Any]) -> bool:
    return (
        candidate.get("runtime_verified") is True
        and candidate.get("unique") is True
        and candidate.get("visible") is not False
        and candidate.get("action_compatible") is not False
    )


def select_primary_locator(
    candidates: list[dict[str, Any]],
    *,
    source_kind: str,
    runtime_stats: dict[str, Any] | None = None,
    exclude_values: set[str] | None = None,
) -> dict[str, Any]:
    ranked = normalize_locator_candidates(candidates, source_kind=source_kind, runtime_stats=runtime_stats)
    if not ranked:
        return {}
    excluded = {str(value).strip() for value in (exclude_values or set()) if str(value).strip()}
    runtime_candidates = [item for item in ranked if item.get("runtime_verified") and item.get("unique") is not None]
    if runtime_candidates:
        eligible = [item for item in runtime_candidates if _is_verified_unique(item) and item["value"] not in excluded]
        if eligible:
            return eligible[0]
        non_excluded = [item for item in runtime_candidates if item["value"] not in excluded]
        if non_excluded:
            return non_excluded[0]
    non_excluded = [item for item in ranked if item["value"] not in excluded]
    return non_excluded[0] if non_excluded else ranked[0]


def prefer_collector_elements(elements: Iterable[ElementT]) -> list[ElementT]:
    """Deduplicate same-page elements and retain local-picker records first."""
    ordered = sorted(
        list(elements),
        key=lambda element: (
            0 if str(getattr(element, "source_kind", "") or "") == "local_picker" else 1,
            int(getattr(element, "id", 0) or 0),
        ),
    )
    preferred: list[ElementT] = []
    seen: set[tuple[str, str, tuple[str, ...]]] = set()
    for element in ordered:
        page_identity = str(getattr(element, "page_url", "") or getattr(element, "page_name", "") or "").strip().lower()
        element_name = re.sub(r"\s+", "", str(getattr(element, "name", "") or "")).lower()
        details = getattr(element, "confidence_details", {}) or {}
        candidate_values = [str(getattr(element, "selector", "") or "").strip()]
        candidate_values.extend(
            str(candidate.get("value") or "").strip()
            for candidate in details.get("locator_candidates") or []
            if isinstance(candidate, dict)
        )
        locator_signature = tuple(sorted({value for value in candidate_values if value}))
        key = (page_identity, element_name, locator_signature)
        if element_name and key in seen:
            continue
        if element_name:
            seen.add(key)
        preferred.append(element)
    return preferred
