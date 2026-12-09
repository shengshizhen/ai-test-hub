# Page Object Builder Output Schema

## manifest.json

```json
{
  "schemaVersion": "1.0.0",
  "source": {"url": "", "title": ""},
  "pages": [
    {
      "page_key": "login",
      "page_name": "登录页",
      "class_name": "LoginPage",
      "url_pattern": "/login",
      "element_count": 4,
      "method_count": 2,
      "files": {
        "page_object": "backend/app/modules/automation/ui_automation/page_objects/login/login_page.py",
        "elements": "backend/app/modules/automation/ui_automation/page_objects/login/elements.json",
        "db_payload": "backend/app/modules/automation/ui_automation/page_objects/login/db_payload.json"
      }
    }
  ]
}
```

## db_payload.json

```json
{
  "page_object": {
    "name": "登录页",
    "class_name": "LoginPage",
    "url_pattern": "/login",
    "description": "用户登录页面",
    "template_code": "..."
  },
  "elements": [
    {
      "name": "username_input",
      "display_name": "账号输入框",
      "description": "账号输入框",
      "element_type": "INPUT",
      "page": "login",
      "component_name": "login_form",
      "locator_strategy": "css",
      "locator_value": "[placeholder=\"请输入邮箱/手机号\"]",
      "backup_locators": [],
      "action_type": "fill",
      "is_unique": true
    }
  ],
  "page_object_elements": [
    {
      "element_name": "username_input",
      "method_name": "username_input",
      "is_property": true,
      "order": 1
    }
  ],
  "public_methods": [
    {
      "name": "login",
      "parameters": ["username", "password", "captcha"],
      "steps": []
    }
  ]
}
```
