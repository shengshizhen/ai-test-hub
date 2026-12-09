from app.modules.automation.services.ui_element_semantics import normalize_element_semantics


def test_password_input_dom_semantics_override_ai_button_type():
    result = normalize_element_semantics(
        {
            "tag": "input",
            "type": "password",
            "element_type": "BUTTON",
            "action": "click",
            "placeholder": "请输入密码",
        }
    )

    assert result["element_type"] == "INPUT"
    assert result["action_type"] == "fill"
    assert "element_type:BUTTON->INPUT" in result["semantic_conflicts"]
    assert "action_type:click->fill" in result["semantic_conflicts"]


def test_checkbox_is_not_collapsed_into_generic_input():
    result = normalize_element_semantics(
        {"tag": "input", "type": "checkbox", "role": "checkbox", "action": "click"}
    )

    assert result["element_type"] == "CHECKBOX"
    assert result["action_type"] == "check"


def test_captcha_image_and_input_are_distinct_semantics():
    image = normalize_element_semantics({"tag": "img", "name": "图形验证码图片"})
    field = normalize_element_semantics({"tag": "input", "placeholder": "请输入验证码"})

    assert (image["element_type"], image["action_type"]) == ("IMAGE", "screenshot")
    assert (field["element_type"], field["action_type"]) == ("INPUT", "fill")


def test_dom_button_keeps_click_semantics():
    result = normalize_element_semantics({"tag": "button", "role": "button", "action": "click"})

    assert result["element_type"] == "BUTTON"
    assert result["action_type"] == "click"
    assert result["semantic_conflicts"] == []