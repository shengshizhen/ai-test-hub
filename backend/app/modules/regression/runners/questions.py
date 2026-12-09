"""Question 列表工具。"""


def normalize_questions(raw) -> list[str]:
    if not isinstance(raw, list):
        return []
    return [str(item).strip() for item in raw if str(item).strip()]


def get_effective_questions(data_row) -> list[str]:
    return normalize_questions(getattr(data_row, 'questions', None))
