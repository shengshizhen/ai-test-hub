from __future__ import annotations

import re
import uuid
from typing import Any, Dict, Mapping, Optional

try:
    from faker import Faker
except ModuleNotFoundError:  # pragma: no cover - depends on optional runtime package
    Faker = None


TOKEN_RE = re.compile(r"\$\{([^}]+)\}")


class MockDataProvider:
    """Resolves ${var} and ${faker.method} tokens in steps and assertions."""

    def __init__(self, variables: Optional[Mapping[str, Any]] = None, locale: str = "zh_CN"):
        self.variables: Dict[str, Any] = dict(variables or {})
        self.faker = Faker(locale) if Faker else None

    def resolve(self, value: Any) -> Any:
        if not isinstance(value, str):
            return value

        def replace(match: re.Match[str]) -> str:
            token = match.group(1).strip()
            if token in self.variables:
                return str(self.variables[token])
            if token == "run.unique":
                generated = uuid.uuid4().hex[:8]
                self.variables[token] = generated
                return generated
            if token.startswith("faker."):
                method_name = token.split(".", 1)[1]
                faker_method = getattr(self.faker, method_name, None) if self.faker else None
                if callable(faker_method):
                    generated = faker_method()
                    self.variables[token] = generated
                    return str(generated)
            return match.group(0)

        return TOKEN_RE.sub(replace, value)

    def update(self, values: Mapping[str, Any]) -> None:
        self.variables.update(dict(values))
