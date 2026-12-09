from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, List

from .elements import UIElement, safe_identifier


@dataclass
class PageDefinition:
    name: str
    class_name: str
    url_pattern: str = ""
    description: str = ""
    elements: List[UIElement] = field(default_factory=list)

    @classmethod
    def from_django(cls, page_object: Any) -> "PageDefinition":
        elements = []
        for item in page_object.page_object_elements.select_related("element").all():
            elements.append(UIElement.from_django(item.element))
        return cls(
            name=page_object.name,
            class_name=page_object.class_name,
            url_pattern=page_object.url_pattern,
            description=page_object.description,
            elements=elements,
        )

    @classmethod
    def from_elements(cls, page_name: str, elements: Iterable[UIElement]) -> "PageDefinition":
        class_name = "".join(part.capitalize() for part in safe_identifier(page_name, "page").split("_")) + "Page"
        return cls(name=page_name, class_name=class_name, elements=list(elements))


class PageObjectGenerator:
    """Generates Python page object classes consumed by generated tests."""

    def render_python(self, page_definition: PageDefinition) -> str:
        element_lines = []
        method_lines = []
        for element in page_definition.elements:
            locator_payload = repr(element.as_script_dict())
            attr_name = element.key
            element_lines.append(f"        self.{attr_name} = UIElement.from_mapping({locator_payload})")
            method_lines.extend(
                [
                    f"    def {attr_name}_locator(self):",
                    f"        return self.runtime.locator_for(self.{attr_name})",
                    "",
                ]
            )

        body = "\n".join(element_lines) if element_lines else "        pass"
        methods = "\n".join(method_lines).rstrip()
        if methods:
            methods = "\n\n" + methods

        return f'''from app.modules.automation.framework import UIElement


class {page_definition.class_name}:
    """Page object for {page_definition.name}."""

    def __init__(self, runtime):
        self.runtime = runtime
{body}
{methods}
'''
