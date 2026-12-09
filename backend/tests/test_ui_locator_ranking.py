from types import SimpleNamespace

from app.modules.automation.services.ui_locator_ranking import (
    normalize_locator_candidates,
    prefer_collector_elements,
    select_primary_locator,
)


def test_runtime_verified_collector_locator_always_ranks_first():
    collector = "page.getByRole('button', { name: '保存', exact: true })"
    ranked = normalize_locator_candidates(
        [
            {"strategy": "xpath", "value": "/html/body/div[2]/button[1]", "source": "imported", "score": 99},
            {"strategy": "playwright", "value": collector, "source": "local-picker-playwright", "score": 80},
            {"strategy": "css", "value": ".dialog .actions button:nth-of-type(2)", "source": "imported", "score": 90},
        ],
        source_kind="local_picker",
    )

    assert ranked[0]["source"] == "local_picker"
    assert ranked[0]["runtime_verified"] is True
    assert ranked[0]["value"] == collector
    assert select_primary_locator(ranked, source_kind="local_picker")["value"] == collector


def test_ranking_deduplicates_candidates_and_penalizes_fragile_locators():
    ranked = normalize_locator_candidates(
        [
            {"strategy": "css", "value": "[data-testid='save']", "source": "imported"},
            {"strategy": "css", "value": "[data-testid='save']", "source": "ai"},
            {"strategy": "xpath", "value": "/html/body/div[2]/div[4]/button[1]", "source": "imported"},
            {"strategy": "playwright", "value": "page.locator('div').nth(2).locator('button').nth(1)", "source": "imported"},
        ],
        source_kind="imported",
    )

    assert len([item for item in ranked if item["value"] == "[data-testid='save']"]) == 1
    assert ranked[0]["value"] == "[data-testid='save']"
    assert ranked[-1]["strategy"] in {"xpath", "playwright"}


def test_runtime_success_statistics_raise_proven_locator_rank():
    ranked = normalize_locator_candidates(
        [
            {"strategy": "css", "value": "#flaky", "source": "imported", "score": 90},
            {"strategy": "css", "value": "#stable", "source": "imported", "score": 10},
        ],
        source_kind="imported",
        runtime_stats={
            "locators": [
                {"strategy": "css", "value": "#stable", "attempts": 10, "passed": 10, "failed": 0, "success_rate": 100.0},
                {"strategy": "css", "value": "#flaky", "attempts": 5, "passed": 1, "failed": 4, "success_rate": 20.0},
            ],
        },
    )

    assert ranked[0]["value"] == "#stable"


def test_same_page_and_name_prefers_collector_element():
    imported = SimpleNamespace(id=1, page_name="登录页", page_url="https://example.test/login", name="登录按钮", source_kind="imported")
    collector = SimpleNamespace(id=2, page_name="登录页", page_url="https://example.test/login", name="登录按钮", source_kind="local_picker")
    unrelated = SimpleNamespace(id=3, page_name="登录页", page_url="https://example.test/login", name="账号输入框", source_kind="imported")

    preferred = prefer_collector_elements([imported, unrelated, collector])

    assert [item.id for item in preferred] == [2, 3]



def test_primary_candidate_merge_preserves_runtime_validation():
    value = "page.locator('div.menu-content').nth(2)"
    ranked = normalize_locator_candidates(
        [
            {
                "strategy": "playwright",
                "value": value,
                "source": "imported",
                "score": 94,
                "runtime": {
                    "checked": True,
                    "matchCount": 1,
                    "isUnique": True,
                    "isVisible": True,
                    "actionTrial": "passed",
                },
            }
        ],
        primary_value=value,
        primary_strategy="playwright",
        source_kind="imported",
    )

    selected = next(item for item in ranked if item["value"] == value)
    assert selected["runtime_verified"] is True
    assert selected["unique"] is True
    assert selected["visible"] is True


def test_non_unique_runtime_candidate_cannot_beat_unique_candidate():
    ranked = normalize_locator_candidates(
        [
            {
                "strategy": "css",
                "value": "div.menu-content",
                "source": "imported",
                "score": 99,
                "runtime": {"checked": True, "matchCount": 6, "isUnique": False, "isVisible": True},
            },
            {
                "strategy": "playwright",
                "value": "page.locator('div.menu-content').nth(2)",
                "source": "imported",
                "score": 94,
                "runtime": {"checked": True, "matchCount": 1, "isUnique": True, "isVisible": True, "actionTrial": "passed"},
            },
        ],
        source_kind="imported",
    )

    assert select_primary_locator(ranked, source_kind="imported")["value"] == "page.locator('div.menu-content').nth(2)"


def test_primary_locator_can_exclude_already_selected_values():
    ranked = normalize_locator_candidates(
        [
            {"strategy": "css", "value": "div.menu-content", "source": "imported", "score": 80, "runtime": {"checked": True, "matchCount": 1, "isUnique": True, "isVisible": True, "actionTrial": "passed"}},
            {"strategy": "playwright", "value": "page.getByText('????', { exact: true })", "source": "imported", "score": 70, "runtime": {"checked": True, "matchCount": 1, "isUnique": True, "isVisible": True, "actionTrial": "passed"}},
        ],
        source_kind="imported",
    )

    assert select_primary_locator(ranked, source_kind="imported", exclude_values={"div.menu-content"})["value"] == "page.getByText('????', { exact: true })"
