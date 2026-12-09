# UI Test Case Planner Output Schema

## test_plan.json

```json
{
  "schemaVersion": "1.0.0",
  "source": {
    "skill": "ui-test-case-planner",
    "page_object_root": "backend/app/modules/automation/ui_automation/page_objects"
  },
  "compiler_target": "playwright_pytest_page_object",
  "engine": "playwright",
  "framework": "pytest",
  "case": {
    "case_name": "账号密码登录成功",
    "case_key": "login_success",
    "natural_language": "..."
  },
  "runtime": {
    "base_url": "{{base_url}}",
    "browser": "chromium",
    "headless": false,
    "video": true,
    "screenshots": true,
    "trace": true
  },
  "page_objects": [
    {
      "page_key": "login",
      "page_name": "登录页",
      "class_name": "LoginPage",
      "import_path": "app.modules.automation.ui_automation.page_objects.login.login_page",
      "file": "backend/app/modules/automation/ui_automation/page_objects/login/login_page.py"
    }
  ],
  "steps": [
    {
      "step": 1,
      "type": "runtime",
      "action": "navigate",
      "target": "https://www.cybotstar.cn/login"
    },
    {
      "step": 2,
      "type": "method",
      "page": "LoginPage",
      "method": "login",
      "params": {
        "username": "{{username}}",
        "password": "{{password}}",
        "captcha": "{{captcha}}"
      }
    }
  ],
  "variables": {
    "username": {
      "value": "bg.br@brgroup.com",
      "source": "natural_language",
      "sensitive": false
    },
    "password": {
      "value": "@Brgroup0",
      "source": "natural_language",
      "sensitive": true
    },
    "captcha": {
      "value": "{{captcha}}",
      "source": "runtime_ocr",
      "dynamic": true
    }
  },
  "post_assertion": {
    "enabled": false,
    "type": "ai_assertion",
    "assertion_description": "",
    "trigger": "after_playwright_execution"
  },
  "unresolved_requirements": [
    {
      "text": "勾选协议",
      "reason": "No matching PageObject method or checkbox element was found."
    }
  ]
}
```

## Compiler Notes

- `runtime` steps become calls on the Playwright runtime wrapper.
- `method` steps become `page_object.method(**params)` calls.
- `element` steps are fallback only and should be compiled through the existing runtime locator APIs.
- `post_assertion.enabled=true` means the backend should run AI assertion after Playwright execution finishes.
- `unresolved_requirements` should block automatic script generation unless the caller explicitly allows partial plans.
