from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional


STRATEGY_ALIASES = {
    "css": "css",
    "css selector": "css",
    "selector": "css",
    "id": "id",
    "xpath": "xpath",
    "text": "text",
    "role": "role",
    "testid": "testid",
    "data-testid": "testid",
    "name": "name",
    "playwright": "playwright",
}


def normalize_strategy(strategy: str) -> str:
    return STRATEGY_ALIASES.get((strategy or "css").strip().lower(), "css")


def safe_identifier(value: str, fallback: str = "element") -> str:
    value = (value or "").strip()
    value = re.sub(r"\W+", "_", value, flags=re.UNICODE).strip("_").lower()
    if not value:
        value = fallback
    if value[0].isdigit():
        value = f"{fallback}_{value}"
    return value


@dataclass(frozen=True)
class ElementLocator:
    strategy: str
    value: str
    is_primary: bool = True

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any], is_primary: bool = False) -> "ElementLocator":
        return cls(
            strategy=normalize_strategy(str(data.get("strategy") or data.get("selector_type") or "css")),
            value=str(data.get("value") or data.get("selector_value") or ""),
            is_primary=bool(data.get("is_primary", is_primary)),
        )

    def to_playwright_expression(self) -> str:
        escaped = self.value.replace("\\", "\\\\").replace("'", "\\'")
        if self.strategy == "id":
            return f"page.locator('#{escaped}')"
        if self.strategy == "xpath":
            return f"page.locator('xpath={escaped}')"
        if self.strategy == "text":
            return f"page.get_by_text('{escaped}')"
        if self.strategy == "role":
            return f"page.get_by_role('{escaped}')"
        if self.strategy == "testid":
            return f"page.get_by_test_id('{escaped}')"
        if self.strategy == "name":
            return f"page.locator('[name=\"{escaped}\"]')"
        if self.strategy == "playwright":
            return self.value
        return f"page.locator('{escaped}')"


@dataclass
class UIElement:
    name: str
    description: str = ""
    page: str = ""
    element_type: str = "button"
    locators: List[ElementLocator] = field(default_factory=list)
    wait_timeout_ms: int = 5000
    force_action: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return safe_identifier(self.metadata.get("key") or self.name)

    @property
    def primary_locator(self) -> Optional[ElementLocator]:
        for locator in self.locators:
            if locator.is_primary:
                return locator
        return self.locators[0] if self.locators else None

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> "UIElement":
        raw_locators = data.get("locators")
        if raw_locators:
            locators = [ElementLocator.from_mapping(item, is_primary=index == 0) for index, item in enumerate(raw_locators)]
        else:
            primary = ElementLocator.from_mapping(data, is_primary=True)
            backup_locators = [
                ElementLocator.from_mapping(item)
                for item in (data.get("backup_locators") or data.get("backupLocators") or [])
                if item
            ]
            locators = [primary, *backup_locators] if primary.value else backup_locators
        return cls(
            name=str(data.get("name") or data.get("element_name") or data.get("key") or ""),
            description=str(data.get("description") or ""),
            page=str(data.get("page") or ""),
            element_type=str(data.get("element_type") or data.get("action_type") or "button"),
            locators=locators,
            wait_timeout_ms=int(data.get("wait_timeout_ms") or data.get("wait_timeout", 5) * 1000),
            force_action=bool(data.get("force_action", False)),
            metadata=dict(data.get("metadata") or {}),
        )

    @classmethod
    def from_django(cls, element: Any) -> "UIElement":
        locators = []
        if hasattr(element, "get_all_locators"):
            locators = [ElementLocator.from_mapping(item) for item in element.get_all_locators()]
        elif getattr(element, "locator_value", None):
            locators = [
                ElementLocator(
                    strategy=normalize_strategy(getattr(getattr(element, "locator_strategy", None), "name", "css")),
                    value=str(element.locator_value),
                    is_primary=True,
                )
            ]

        return cls(
            name=str(getattr(element, "name", "")),
            description=str(getattr(element, "description", "") or ""),
            page=str(getattr(element, "page", "") or ""),
            element_type=str(getattr(element, "element_type", "button") or "button").lower(),
            locators=locators,
            wait_timeout_ms=int(getattr(element, "wait_timeout", 5) or 5) * 1000,
            force_action=bool(getattr(element, "force_action", False)),
            metadata={"id": getattr(element, "id", None), "component_name": getattr(element, "component_name", "")},
        )

    def as_script_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "key": self.key,
            "description": self.description,
            "page": self.page,
            "type": self.element_type,
            "force_action": self.force_action,
            "wait_timeout_ms": self.wait_timeout_ms,
            "locators": [locator.__dict__ for locator in self.locators],
            "metadata": self.metadata,
        }


class ElementRepository:
    """Element source that can be backed by Django or plain dictionaries."""

    def __init__(self, elements: Iterable[UIElement]):
        self.elements = list(elements)
        self._by_key = {element.key: element for element in self.elements}
        self._by_name = {element.name: element for element in self.elements}

    @classmethod
    def from_mappings(cls, elements: Iterable[Mapping[str, Any]]) -> "ElementRepository":
        return cls(UIElement.from_mapping(item) for item in elements)

    @classmethod
    def from_django_project(cls, project: Any, page: Optional[str] = None) -> "ElementRepository":
        queryset = project.elements.all()
        if page:
            queryset = queryset.filter(page=page)
        return cls(UIElement.from_django(item) for item in queryset)

    @classmethod
    def from_django_queryset(cls, queryset: Any) -> "ElementRepository":
        return cls(UIElement.from_django(item) for item in queryset)

    def find(self, name_or_key: str) -> UIElement:
        if name_or_key in self._by_key:
            return self._by_key[name_or_key]
        if name_or_key in self._by_name:
            return self._by_name[name_or_key]
        normalized = safe_identifier(name_or_key)
        if normalized in self._by_key:
            return self._by_key[normalized]
        raise KeyError(f"Element not found: {name_or_key}")

    def by_page(self, page: str) -> List[UIElement]:
        return [element for element in self.elements if element.page == page]

    def page_names(self) -> List[str]:
        return sorted({element.page for element in self.elements if element.page})
