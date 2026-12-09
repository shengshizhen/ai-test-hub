# UI 元素解析结果 - 知识库列表

- Skill: `web-page-extractor`
- 元素数量: 30

| 元素名称 | 页面 | 选择器类型 | 选择器值 | 描述 |
| --- | --- | --- | --- | --- |
| 知识库列表项 | 知识库列表 | playwright | `page.locator('div.cursor-pointer').nth(0)` | 可点击的知识库列表条目，用于进入具体知识库详情页 |
| 创建智能体 | 知识库列表 | role | `page.getByRole('button', { name: '创建智能体', exact: true })` | 主操作按钮，用于新建智能体 |
| 探索广场 | 知识库列表 | playwright | `page.locator('div.menu-item').nth(0)` | 左侧导航菜单项，跳转至探索广场页面 |
| 批量任务 | 知识库列表 | playwright | `page.locator('div.menu-item').nth(1)` | 左侧导航菜单项，跳转至批量任务页面 |
| 工作台 | 知识库列表 | playwright | `page.locator('div.menu-content').nth(0)` | 左侧导航菜单项，跳转至工作台页面 |
| 资源库 | 知识库列表 | playwright | `page.locator('div.menu-content').nth(1)` | 左侧导航菜单中当前高亮选中的项，表示当前所在页面为资源库 |
| 效果评测 | 知识库列表 | playwright | `page.locator('div.menu-content').nth(2)` | 左侧导航菜单项，跳转至效果评测页面 |
| 发布管理 | 知识库列表 | playwright | `page.locator('div.menu-content').nth(3)` | 左侧导航菜单项，跳转至发布管理页面 |
| 线上观测 | 知识库列表 | playwright | `page.locator('div.menu-content').nth(4)` | 左侧导航菜单项，跳转至线上观测页面 |
| 自动优化 | 知识库列表 | playwright | `page.locator('div.menu-content').nth(5)` | 左侧导航菜单项，跳转至自动优化页面 |
| 空间管理 | 知识库列表 | playwright | `page.locator('div.menu-item').nth(2)` | 左侧导航菜单项，跳转至空间管理页面 |
| 文档中心 | 知识库列表 | playwright | `page.locator('div.menu-item').nth(3)` | 左侧导航菜单项，跳转至文档中心页面 |
| div element | 知识库列表 | css | `div` | 点击元素 |
| div element | 知识库列表 | css | `div.cursor-pointer` | 点击元素 |
| bg.br | 知识库列表 | text | `page.getByText('bg.br', { exact: true })` | 点击元素 |
| 知识库列表项操作按钮 | 知识库列表 | playwright | `page.locator('div.cursor-pointer').nth(3)` | 知识库列表每行右侧的更多操作按钮（如编辑、删除等） |
| 知识库类型单选框（知识库） | 知识库列表 | name | `page.locator('input[name="uuiRadioGroup_1786185882308_0"]').nth(0)` | 知识库类型筛选单选按钮，标识‘知识库’类型 |
| uuiRadioGroup_1786185882308_0 | 知识库列表 | name | `input[name="uuiRadioGroup_1786185882308_0"]` | 点击元素 |
| 关键词搜索输入框 | 知识库列表 | placeholder | `page.getByPlaceholder('请输入关键词搜索', { exact: true })` | 用于按名称或描述搜索知识库的文本输入框 |
| 知识库标签 | 知识库列表 | text | `page.getByText('知识库', { exact: true })` | 顶部标签栏中高亮显示的‘知识库’分类标签，表示当前视图为知识库类型 |
| 数据库标签 | 知识库列表 | text | `page.getByText('数据库', { exact: true })` | 顶部标签栏中‘数据库’分类标签，可切换至数据库视图 |
| 插件库标签 | 知识库列表 | text | `page.getByText('插件库', { exact: true })` | 顶部标签栏中‘插件库’分类标签，可切换至插件库视图 |
| 声纹组标签 | 知识库列表 | text | `page.getByText('声纹组', { exact: true })` | 顶部标签栏中‘声纹组’分类标签，可切换至声纹组视图 |
| 卡片标签 | 知识库列表 | text | `page.getByText('卡片', { exact: true })` | 顶部标签栏中‘卡片’分类标签，可切换至卡片视图 |
| 全部筛选下拉框 | 知识库列表 | playwright | `page.locator('div.uui-select').nth(0)` | 资源状态筛选下拉框，默认显示‘全部’，支持筛选已发布/未发布等状态 |
| 添加资源 | 知识库列表 | role | `page.getByRole('button', { name: '添加资源', exact: true })` | 在知识库列表页添加新资源（如上传文件、导入等）的操作按钮 |
| 列表视图 | 知识库列表 | playwright | `page.locator('div.view-toggle-btn').nth(0)` | 视图切换按钮，当前未激活，点击可切换为列表展示模式 |
| 宫格视图 | 知识库列表 | playwright | `page.locator('div.view-toggle-btn').nth(1)` | 视图切换按钮，当前已激活，以宫格（网格）形式展示知识库资源 |
| button element | 知识库列表 | playwright | `page.locator('button').nth(0)` | 点击元素 |
| button element | 知识库列表 | playwright | `page.locator('button').nth(1)` | 点击元素 |

## 原始摘要

```json
{
  "elementCount": 30,
  "testableElementCount": 30,
  "actions": {
    "click": 26,
    "check": 2,
    "fill": 1,
    "selectOption": 1
  },
  "frameElementCount": 0,
  "duplicateNameCount": 5
}
```


## Extractor JSON

```json
{
  "schemaVersion": "1.1.0",
  "source": {
    "url": "https://www.cybotstar.cn/resource?space=space&tab=knowledge",
    "title": "知识库列表",
    "htmlFile": "D:\\code\\python\\ai-test-hub\\backend\\app\\modules\\automation\\ui_automation\\page-sources\\project_18\\page\\import_3\\captured-page.html"
  },
  "pageInfo": {
    "pageType": "imported_page",
    "purpose": "知识库列表",
    "capabilities": [
      "click",
      "check",
      "fill",
      "selectOption"
    ]
  },
  "analysis": {
    "url": "https://www.cybotstar.cn/resource?space=space&tab=knowledge",
    "title": "知识库列表",
    "extractionMode": "playwright"
  },
  "elements": [
    {
      "index": 1,
      "name": "知识库列表项",
      "tag": "div",
      "text": "",
      "type": "",
      "role": "button",
      "id": "",
      "className": "cursor-pointer h-[48px] mb-[8px] pt-[4px] pb-[8px] px-[2px]",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.cursor-pointer').nth(0)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.cursor-pointer').nth(0)",
        "div.cursor-pointer"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.cursor-pointer').nth(0)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 7,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 7,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "可点击的知识库列表条目，用于进入具体知识库详情页",
      "section": "知识库列表区域",
      "visible": true,
      "visualConfidence": 0.95,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 2,
      "name": "创建智能体",
      "tag": "button",
      "text": "创建智能体",
      "type": "button",
      "role": "button",
      "id": "",
      "className": "uui-btn uui-btn-large-size uui-btn-default uui-btn-primary uui-btn-variant-surface w-[216px]",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.getByRole('button', { name: '创建智能体', exact: true })",
        "score": 92,
        "reason": "role and accessible name",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.getByRole('button', { name: '创建智能体', exact: true })",
        "page.getByText('创建智能体', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '创建智能体', exact: true })",
          "score": 92,
          "stability": 84,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('创建智能体', { exact: true })",
          "score": 27,
          "stability": 62,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 2,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 2,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 92
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "主操作按钮，用于新建智能体",
      "section": "顶部操作栏",
      "visible": true,
      "visualConfidence": 0.92,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "button",
        "input_type": "button",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 3,
      "name": "探索广场",
      "tag": "div",
      "text": "探索广场",
      "type": "",
      "role": "button",
      "id": "",
      "className": "flex items-center pl-[16px] h-[32px] menu-item",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-item').nth(0)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-item').nth(0)",
        "page.getByRole('button', { name: '探索广场', exact: true })",
        "div.menu-item",
        "page.getByText('探索广场', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-item').nth(0)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-item",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 4,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 4,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '探索广场', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('探索广场', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('探索广场', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span data-v-02df9fc5=\"\" class=\"ml-[8px] user-select-none\">探索广场</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-02df9fc5=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至探索广场页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 4,
      "name": "批量任务",
      "tag": "div",
      "text": "批量任务",
      "type": "",
      "role": "button",
      "id": "",
      "className": "flex items-center pl-[16px] h-[32px] menu-item",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-item').nth(1)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-item').nth(1)",
        "page.getByRole('button', { name: '批量任务', exact: true })",
        "div.menu-item",
        "page.getByText('批量任务', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-item').nth(1)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-item",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 4,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 4,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '批量任务', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('批量任务', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('批量任务', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span data-v-02df9fc5=\"\" class=\"ml-[8px] user-select-none text-text-neutral route-name\">批量任务</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-02df9fc5=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至批量任务页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 5,
      "name": "工作台",
      "tag": "div",
      "text": "工作台",
      "type": "",
      "role": "button",
      "id": "",
      "className": "menu-content",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-content').nth(0)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-content').nth(0)",
        "page.getByRole('button', { name: '工作台', exact: true })",
        "div.menu-content",
        "page.getByText('工作台', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-content').nth(0)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-content",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 6,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '工作台', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('工作台', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('工作台', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span class=\"menu-name\" data-v-5f6f4307=\"\">工作台</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-5f6f4307=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至工作台页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 6,
      "name": "资源库",
      "tag": "div",
      "text": "资源库",
      "type": "",
      "role": "button",
      "id": "",
      "className": "menu-content active-route",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-content').nth(1)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-content').nth(1)",
        "page.getByRole('button', { name: '资源库', exact: true })",
        "div.menu-content",
        "page.getByText('资源库', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-content').nth(1)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-content",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 6,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('资源库', { exact: true })",
          "score": 27,
          "stability": 62,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 2,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 2,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '资源库', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单中当前高亮选中的项，表示当前所在页面为资源库",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 7,
      "name": "效果评测",
      "tag": "div",
      "text": "效果评测",
      "type": "",
      "role": "button",
      "id": "",
      "className": "menu-content",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-content').nth(2)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-content').nth(2)",
        "page.getByRole('button', { name: '效果评测', exact: true })",
        "div.menu-content",
        "page.getByText('效果评测', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-content').nth(2)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-content",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 6,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '效果评测', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('效果评测', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('效果评测', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span class=\"menu-name\" data-v-5f6f4307=\"\">效果评测</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-5f6f4307=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至效果评测页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 8,
      "name": "发布管理",
      "tag": "div",
      "text": "发布管理",
      "type": "",
      "role": "button",
      "id": "",
      "className": "menu-content",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-content').nth(3)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-content').nth(3)",
        "page.getByRole('button', { name: '发布管理', exact: true })",
        "div.menu-content",
        "page.getByText('发布管理', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-content').nth(3)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-content",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 6,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '发布管理', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('发布管理', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('发布管理', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span class=\"menu-name\" data-v-b6725bbc=\"\">发布管理</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-b6725bbc=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至发布管理页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 9,
      "name": "线上观测",
      "tag": "div",
      "text": "线上观测",
      "type": "",
      "role": "button",
      "id": "",
      "className": "menu-content",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-content').nth(4)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-content').nth(4)",
        "page.getByRole('button', { name: '线上观测', exact: true })",
        "div.menu-content",
        "page.getByText('线上观测', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-content').nth(4)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-content",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 6,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '线上观测', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('线上观测', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('线上观测', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span class=\"menu-name\" data-v-b6725bbc=\"\">线上观测</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-b6725bbc=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至线上观测页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 10,
      "name": "自动优化",
      "tag": "div",
      "text": "自动优化",
      "type": "",
      "role": "button",
      "id": "",
      "className": "menu-content",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-content').nth(5)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-content').nth(5)",
        "page.getByRole('button', { name: '自动优化', exact: true })",
        "div.menu-content",
        "page.getByText('自动优化', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-content').nth(5)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-content",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 6,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '自动优化', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('自动优化', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('自动优化', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span class=\"menu-name\" data-v-b6725bbc=\"\">自动优化</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-b6725bbc=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至自动优化页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 11,
      "name": "空间管理",
      "tag": "div",
      "text": "空间管理",
      "type": "",
      "role": "button",
      "id": "",
      "className": "flex items-center pl-[16px] h-[32px] menu-item rounded-[6px]",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-item').nth(2)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-item').nth(2)",
        "page.getByRole('button', { name: '空间管理', exact: true })",
        "div.menu-item",
        "page.getByText('空间管理', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-item').nth(2)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-item",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 4,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 4,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '空间管理', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('空间管理', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('空间管理', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span data-v-02df9fc5=\"\" class=\"ml-[8px] user-select-none text-text-neutral route-name\">空间管理</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-02df9fc5=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至空间管理页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 12,
      "name": "文档中心",
      "tag": "div",
      "text": "文档中心",
      "type": "",
      "role": "button",
      "id": "",
      "className": "flex items-center pl-[16px] h-[32px] menu-item rounded-[6px]",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-item').nth(3)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-item').nth(3)",
        "page.getByRole('button', { name: '文档中心', exact: true })",
        "div.menu-item",
        "page.getByText('文档中心', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-item').nth(3)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-item",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 4,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 4,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '文档中心', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('文档中心', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('文档中心', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span data-v-02df9fc5=\"\" class=\"ml-[8px] user-select-none text-text-neutral route-name\">文档中心</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-02df9fc5=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至文档中心页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 13,
      "name": "div element",
      "tag": "div",
      "text": "",
      "type": "",
      "role": "button",
      "id": "",
      "className": "more-btn fc",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "css",
        "value": "div",
        "score": 15,
        "reason": "CSS fallback",
        "runtime": {
          "checked": true,
          "actionTrial": "skipped",
          "matchCount": 643,
          "isUnique": false,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "div"
      ],
      "locatorCandidates": [
        {
          "strategy": "css",
          "value": "div",
          "score": 15,
          "stability": 50,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 643,
          "reason": "CSS fallback",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 643,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": false,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": false,
        "realTimeChecked": true,
        "actionTrial": "skipped",
        "matchCount": 643,
        "selectedScore": 15
      },
      "isUnique": false,
      "matchCount": 643,
      "framePath": [],
      "context": [],
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 14,
      "name": "div element",
      "tag": "div",
      "text": "",
      "type": "",
      "role": "button",
      "id": "",
      "className": "ml-[8px] w-[172px] cursor-pointer",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "css",
        "value": "div.cursor-pointer",
        "score": 39,
        "reason": "framework interaction class",
        "runtime": {
          "checked": true,
          "actionTrial": "skipped",
          "matchCount": 7,
          "isUnique": false,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.cursor-pointer').nth(1)",
        "div.cursor-pointer"
      ],
      "locatorCandidates": [
        {
          "strategy": "css",
          "value": "div.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 7,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 7,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.locator('div.cursor-pointer').nth(1)",
          "score": 0,
          "stability": 86,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for locator('div.cursor-pointer').nth(1)\u001b[22m\n\u001b[2m    - locator resolved to <div data-v-02df9fc5=\"\" class=\"ml-[8px] w-[172px] cursor-pointer\">…</div>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div data-v-02df9fc5=\"\" class=\"flex flex-col pr-[16px]\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": false,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": false,
        "realTimeChecked": true,
        "actionTrial": "skipped",
        "matchCount": 7,
        "selectedScore": 39
      },
      "isUnique": false,
      "matchCount": 7,
      "framePath": [],
      "context": [],
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 15,
      "name": "bg.br",
      "tag": "div",
      "text": "bg.br",
      "type": "",
      "role": "button",
      "id": "",
      "className": "font-semibold flex items-center cursor-pointer flex-1 w-0",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "css",
        "value": "div.cursor-pointer",
        "score": 39,
        "reason": "framework interaction class",
        "runtime": {
          "checked": true,
          "actionTrial": "skipped",
          "matchCount": 7,
          "isUnique": false,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.cursor-pointer').nth(2)",
        "page.getByRole('button', { name: 'bg.br', exact: true })",
        "div.cursor-pointer",
        "page.getByText('bg.br', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "css",
          "value": "div.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 7,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 7,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('bg.br', { exact: true })",
          "score": 27,
          "stability": 62,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 2,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 2,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.locator('div.cursor-pointer').nth(2)",
          "score": 0,
          "stability": 86,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for locator('div.cursor-pointer').nth(2)\u001b[22m\n\u001b[2m    - locator resolved to <div data-v-794b1258=\"\" class=\"font-semibold flex items-center cursor-pointer flex-1 w-0\">…</div>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div data-v-02df9fc5=\"\" class=\"flex flex-col pr-[16px]\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: 'bg.br', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": false,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": false,
        "realTimeChecked": true,
        "actionTrial": "skipped",
        "matchCount": 7,
        "selectedScore": 39
      },
      "isUnique": false,
      "matchCount": 7,
      "framePath": [],
      "context": [],
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 16,
      "name": "知识库列表项操作按钮",
      "tag": "div",
      "text": "",
      "type": "",
      "role": "button",
      "id": "",
      "className": "cursor-pointer mr-[4px]",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.cursor-pointer').nth(3)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.cursor-pointer').nth(3)",
        "div.cursor-pointer"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.cursor-pointer').nth(3)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 7,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 7,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "知识库列表每行右侧的更多操作按钮（如编辑、删除等）",
      "section": "知识库列表区域",
      "visible": true,
      "visualConfidence": 0.93,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 17,
      "name": "知识库类型单选框（知识库）",
      "tag": "input",
      "text": "",
      "type": "radio",
      "role": "radio",
      "id": "",
      "className": "uui-radio-input",
      "placeholder": "",
      "action": "check",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('input[name=\"uuiRadioGroup_1786185882308_0\"]').nth(0)",
        "score": 76,
        "reason": "name based CSS selector with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('input[name=\"uuiRadioGroup_1786185882308_0\"]').nth(0)",
        "input[name=\"uuiRadioGroup_1786185882308_0\"]"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('input[name=\"uuiRadioGroup_1786185882308_0\"]').nth(0)",
          "score": 76,
          "stability": 68,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "name based CSS selector with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "input[name=\"uuiRadioGroup_1786185882308_0\"]",
          "score": 21,
          "stability": 56,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 2,
          "reason": "name based CSS selector",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 2,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 76
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "知识库类型筛选单选按钮，标识‘知识库’类型",
      "section": "筛选区域",
      "visible": true,
      "visualConfidence": 0.76,
      "element_type": "RADIO",
      "action_type": "check",
      "semantic_evidence": {
        "tag": "input",
        "input_type": "radio",
        "role": "radio"
      },
      "semantic_conflicts": []
    },
    {
      "index": 18,
      "name": "uuiRadioGroup_1786185882308_0",
      "tag": "input",
      "text": "",
      "type": "radio",
      "role": "radio",
      "id": "",
      "className": "uui-radio-input",
      "placeholder": "",
      "action": "check",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "css",
        "value": "input[name=\"uuiRadioGroup_1786185882308_0\"]",
        "score": 21,
        "reason": "name based CSS selector",
        "runtime": {
          "checked": true,
          "actionTrial": "skipped",
          "matchCount": 2,
          "isUnique": false,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('input[name=\"uuiRadioGroup_1786185882308_0\"]').nth(1)",
        "input[name=\"uuiRadioGroup_1786185882308_0\"]"
      ],
      "locatorCandidates": [
        {
          "strategy": "css",
          "value": "input[name=\"uuiRadioGroup_1786185882308_0\"]",
          "score": 21,
          "stability": 56,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 2,
          "reason": "name based CSS selector",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 2,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.locator('input[name=\"uuiRadioGroup_1786185882308_0\"]').nth(1)",
          "score": 0,
          "stability": 68,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "name based CSS selector with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.check: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for locator('input[name=\"uuiRadioGroup_1786185882308_0\"]').nth(1)\u001b[22m\n\u001b[2m    - locator resolved to <input type=\"radio\" class=\"uui-radio-input\" name=\"uuiRadioGroup_1786185882308_0\"/>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <aside data-v-02df9fc5=\"\" class=\"uui-layout-sider uui-layout-sider-dark uui-layout-sider-left\">…</aside> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": false,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": false,
        "realTimeChecked": true,
        "actionTrial": "skipped",
        "matchCount": 2,
        "selectedScore": 21
      },
      "isUnique": false,
      "matchCount": 2,
      "framePath": [],
      "context": [],
      "element_type": "RADIO",
      "action_type": "check",
      "semantic_evidence": {
        "tag": "input",
        "input_type": "radio",
        "role": "radio"
      },
      "semantic_conflicts": []
    },
    {
      "index": 19,
      "name": "关键词搜索输入框",
      "tag": "input",
      "text": "",
      "type": "text",
      "role": "textbox",
      "id": "",
      "className": "uui-input",
      "placeholder": "请输入关键词搜索",
      "action": "fill",
      "actionDescription": "输入文本",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.getByPlaceholder('请输入关键词搜索', { exact: true })",
        "score": 94,
        "reason": "placeholder text",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.getByPlaceholder('请输入关键词搜索', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.getByPlaceholder('请输入关键词搜索', { exact: true })",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "placeholder text",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "用于按名称或描述搜索知识库的文本输入框",
      "section": "顶部搜索栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "INPUT",
      "action_type": "fill",
      "semantic_evidence": {
        "tag": "input",
        "input_type": "text",
        "role": "textbox"
      },
      "semantic_conflicts": []
    },
    {
      "index": 20,
      "name": "知识库标签",
      "tag": "span",
      "text": "知识库",
      "type": "",
      "role": "button",
      "id": "",
      "className": "item transition-all duration-200 cursor-pointer text-brand-primary font-bold active-item",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('span.cursor-pointer').nth(0)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('span.cursor-pointer').nth(0)",
        "page.getByRole('button', { name: '知识库', exact: true })",
        "span.cursor-pointer",
        "page.getByText('知识库', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('span.cursor-pointer').nth(0)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('知识库', { exact: true })",
          "score": 70,
          "stability": 62,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "span.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 5,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 5,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '知识库', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "顶部标签栏中高亮显示的‘知识库’分类标签，表示当前视图为知识库类型",
      "section": "顶部标签栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "span",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 21,
      "name": "数据库标签",
      "tag": "span",
      "text": "数据库",
      "type": "",
      "role": "button",
      "id": "",
      "className": "item transition-all duration-200 cursor-pointer",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('span.cursor-pointer').nth(1)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('span.cursor-pointer').nth(1)",
        "page.getByRole('button', { name: '数据库', exact: true })",
        "span.cursor-pointer",
        "page.getByText('数据库', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('span.cursor-pointer').nth(1)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('数据库', { exact: true })",
          "score": 70,
          "stability": 62,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "span.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 5,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 5,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '数据库', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "顶部标签栏中‘数据库’分类标签，可切换至数据库视图",
      "section": "顶部标签栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "span",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 22,
      "name": "插件库标签",
      "tag": "span",
      "text": "插件库",
      "type": "",
      "role": "button",
      "id": "",
      "className": "item transition-all duration-200 cursor-pointer",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('span.cursor-pointer').nth(2)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('span.cursor-pointer').nth(2)",
        "page.getByRole('button', { name: '插件库', exact: true })",
        "span.cursor-pointer",
        "page.getByText('插件库', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('span.cursor-pointer').nth(2)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('插件库', { exact: true })",
          "score": 70,
          "stability": 62,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "span.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 5,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 5,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '插件库', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "顶部标签栏中‘插件库’分类标签，可切换至插件库视图",
      "section": "顶部标签栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "span",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 23,
      "name": "声纹组标签",
      "tag": "span",
      "text": "声纹组",
      "type": "",
      "role": "button",
      "id": "",
      "className": "item transition-all duration-200 cursor-pointer",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('span.cursor-pointer').nth(3)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('span.cursor-pointer').nth(3)",
        "page.getByRole('button', { name: '声纹组', exact: true })",
        "span.cursor-pointer",
        "page.getByText('声纹组', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('span.cursor-pointer').nth(3)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('声纹组', { exact: true })",
          "score": 70,
          "stability": 62,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "span.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 5,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 5,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '声纹组', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "顶部标签栏中‘声纹组’分类标签，可切换至声纹组视图",
      "section": "顶部标签栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "span",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 24,
      "name": "卡片标签",
      "tag": "span",
      "text": "卡片",
      "type": "",
      "role": "button",
      "id": "",
      "className": "item transition-all duration-200 cursor-pointer",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('span.cursor-pointer').nth(4)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('span.cursor-pointer').nth(4)",
        "page.getByRole('button', { name: '卡片', exact: true })",
        "span.cursor-pointer",
        "page.getByText('卡片', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('span.cursor-pointer').nth(4)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('卡片', { exact: true })",
          "score": 70,
          "stability": 62,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "span.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 5,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 5,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '卡片', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "顶部标签栏中‘卡片’分类标签，可切换至卡片视图",
      "section": "顶部标签栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "span",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 25,
      "name": "全部筛选下拉框",
      "tag": "div",
      "text": "全部",
      "type": "",
      "role": "combobox",
      "id": "",
      "className": "uui-select batch-filter-select w-[132px] uui-select-default uui-select-variant-surface uui-select-single uui-select-show-arrow batch-filter-select w-[132px]",
      "placeholder": "",
      "action": "selectOption",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.uui-select').nth(0)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.uui-select').nth(0)",
        "page.getByRole('combobox', { name: '全部', exact: true })",
        "div.uui-select",
        "page.getByText('全部', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.uui-select').nth(0)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.uui-select",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 5,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 5,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('全部', { exact: true })",
          "score": 27,
          "stability": 62,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 2,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 2,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('combobox', { name: '全部', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "资源状态筛选下拉框，默认显示‘全部’，支持筛选已发布/未发布等状态",
      "section": "筛选区域",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "DROPDOWN",
      "action_type": "select",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "combobox"
      },
      "semantic_conflicts": [
        "action_type:selectoption->select"
      ]
    },
    {
      "index": 26,
      "name": "添加资源",
      "tag": "button",
      "text": "添加资源",
      "type": "button",
      "role": "button",
      "id": "",
      "className": "uui-btn uui-btn-small-size uui-btn-default uui-btn-primary uui-btn-variant-surface min-w-[110px] flex items-center justify-center !px-3",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.getByRole('button', { name: '添加资源', exact: true })",
        "score": 92,
        "reason": "role and accessible name",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.getByRole('button', { name: '添加资源', exact: true })",
        "page.getByText('添加资源', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '添加资源', exact: true })",
          "score": 92,
          "stability": 84,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('添加资源', { exact: true })",
          "score": 70,
          "stability": 62,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 92
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "在知识库列表页添加新资源（如上传文件、导入等）的操作按钮",
      "section": "顶部操作栏",
      "visible": true,
      "visualConfidence": 0.92,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "button",
        "input_type": "button",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 27,
      "name": "列表视图",
      "tag": "div",
      "text": "列表视图",
      "type": "",
      "role": "button",
      "id": "",
      "className": "view-toggle-btn",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.view-toggle-btn').nth(0)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.view-toggle-btn').nth(0)",
        "page.getByRole('button', { name: '列表视图', exact: true })",
        "div.view-toggle-btn",
        "page.getByText('列表视图', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.view-toggle-btn').nth(0)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.view-toggle-btn",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 2,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 2,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '列表视图', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('列表视图', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "视图切换按钮，当前未激活，点击可切换为列表展示模式",
      "section": "视图切换栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 28,
      "name": "宫格视图",
      "tag": "div",
      "text": "宫格视图",
      "type": "",
      "role": "button",
      "id": "",
      "className": "view-toggle-btn active",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.view-toggle-btn').nth(1)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.view-toggle-btn').nth(1)",
        "page.getByRole('button', { name: '宫格视图', exact: true })",
        "div.view-toggle-btn",
        "page.getByText('宫格视图', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.view-toggle-btn').nth(1)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.view-toggle-btn",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 2,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 2,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '宫格视图', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('宫格视图', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "视图切换按钮，当前已激活，以宫格（网格）形式展示知识库资源",
      "section": "视图切换栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 29,
      "name": "button element",
      "tag": "button",
      "text": "",
      "type": "",
      "role": "button",
      "id": "",
      "className": "uui-modal-close",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('button').nth(0)",
        "score": 52,
        "reason": "CSS fallback with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "button",
        "page.locator('button').nth(0)"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('button').nth(0)",
          "score": 52,
          "stability": 44,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "CSS fallback with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "button",
          "score": 15,
          "stability": 50,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 46,
          "reason": "CSS fallback",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 46,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 52
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "button",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 30,
      "name": "button element",
      "tag": "button",
      "text": "",
      "type": "",
      "role": "button",
      "id": "",
      "className": "uui-modal-close",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('button').nth(1)",
        "score": 52,
        "reason": "CSS fallback with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "button",
        "page.locator('button').nth(1)"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('button').nth(1)",
          "score": 52,
          "stability": 44,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "CSS fallback with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "button",
          "score": 15,
          "stability": 50,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 46,
          "reason": "CSS fallback",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 46,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 52
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "button",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    }
  ],
  "testableElements": [
    {
      "index": 1,
      "name": "知识库列表项",
      "tag": "div",
      "text": "",
      "type": "",
      "role": "button",
      "id": "",
      "className": "cursor-pointer h-[48px] mb-[8px] pt-[4px] pb-[8px] px-[2px]",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.cursor-pointer').nth(0)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.cursor-pointer').nth(0)",
        "div.cursor-pointer"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.cursor-pointer').nth(0)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 7,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 7,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "可点击的知识库列表条目，用于进入具体知识库详情页",
      "section": "知识库列表区域",
      "visible": true,
      "visualConfidence": 0.95,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 2,
      "name": "创建智能体",
      "tag": "button",
      "text": "创建智能体",
      "type": "button",
      "role": "button",
      "id": "",
      "className": "uui-btn uui-btn-large-size uui-btn-default uui-btn-primary uui-btn-variant-surface w-[216px]",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.getByRole('button', { name: '创建智能体', exact: true })",
        "score": 92,
        "reason": "role and accessible name",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.getByRole('button', { name: '创建智能体', exact: true })",
        "page.getByText('创建智能体', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '创建智能体', exact: true })",
          "score": 92,
          "stability": 84,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('创建智能体', { exact: true })",
          "score": 27,
          "stability": 62,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 2,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 2,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 92
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "主操作按钮，用于新建智能体",
      "section": "顶部操作栏",
      "visible": true,
      "visualConfidence": 0.92,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "button",
        "input_type": "button",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 3,
      "name": "探索广场",
      "tag": "div",
      "text": "探索广场",
      "type": "",
      "role": "button",
      "id": "",
      "className": "flex items-center pl-[16px] h-[32px] menu-item",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-item').nth(0)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-item').nth(0)",
        "page.getByRole('button', { name: '探索广场', exact: true })",
        "div.menu-item",
        "page.getByText('探索广场', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-item').nth(0)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-item",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 4,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 4,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '探索广场', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('探索广场', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('探索广场', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span data-v-02df9fc5=\"\" class=\"ml-[8px] user-select-none\">探索广场</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-02df9fc5=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至探索广场页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 4,
      "name": "批量任务",
      "tag": "div",
      "text": "批量任务",
      "type": "",
      "role": "button",
      "id": "",
      "className": "flex items-center pl-[16px] h-[32px] menu-item",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-item').nth(1)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-item').nth(1)",
        "page.getByRole('button', { name: '批量任务', exact: true })",
        "div.menu-item",
        "page.getByText('批量任务', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-item').nth(1)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-item",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 4,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 4,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '批量任务', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('批量任务', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('批量任务', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span data-v-02df9fc5=\"\" class=\"ml-[8px] user-select-none text-text-neutral route-name\">批量任务</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-02df9fc5=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至批量任务页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 5,
      "name": "工作台",
      "tag": "div",
      "text": "工作台",
      "type": "",
      "role": "button",
      "id": "",
      "className": "menu-content",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-content').nth(0)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-content').nth(0)",
        "page.getByRole('button', { name: '工作台', exact: true })",
        "div.menu-content",
        "page.getByText('工作台', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-content').nth(0)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-content",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 6,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '工作台', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('工作台', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('工作台', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span class=\"menu-name\" data-v-5f6f4307=\"\">工作台</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-5f6f4307=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至工作台页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 6,
      "name": "资源库",
      "tag": "div",
      "text": "资源库",
      "type": "",
      "role": "button",
      "id": "",
      "className": "menu-content active-route",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-content').nth(1)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-content').nth(1)",
        "page.getByRole('button', { name: '资源库', exact: true })",
        "div.menu-content",
        "page.getByText('资源库', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-content').nth(1)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-content",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 6,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('资源库', { exact: true })",
          "score": 27,
          "stability": 62,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 2,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 2,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '资源库', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单中当前高亮选中的项，表示当前所在页面为资源库",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 7,
      "name": "效果评测",
      "tag": "div",
      "text": "效果评测",
      "type": "",
      "role": "button",
      "id": "",
      "className": "menu-content",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-content').nth(2)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-content').nth(2)",
        "page.getByRole('button', { name: '效果评测', exact: true })",
        "div.menu-content",
        "page.getByText('效果评测', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-content').nth(2)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-content",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 6,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '效果评测', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('效果评测', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('效果评测', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span class=\"menu-name\" data-v-5f6f4307=\"\">效果评测</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-5f6f4307=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至效果评测页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 8,
      "name": "发布管理",
      "tag": "div",
      "text": "发布管理",
      "type": "",
      "role": "button",
      "id": "",
      "className": "menu-content",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-content').nth(3)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-content').nth(3)",
        "page.getByRole('button', { name: '发布管理', exact: true })",
        "div.menu-content",
        "page.getByText('发布管理', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-content').nth(3)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-content",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 6,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '发布管理', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('发布管理', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('发布管理', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span class=\"menu-name\" data-v-b6725bbc=\"\">发布管理</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-b6725bbc=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至发布管理页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 9,
      "name": "线上观测",
      "tag": "div",
      "text": "线上观测",
      "type": "",
      "role": "button",
      "id": "",
      "className": "menu-content",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-content').nth(4)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-content').nth(4)",
        "page.getByRole('button', { name: '线上观测', exact: true })",
        "div.menu-content",
        "page.getByText('线上观测', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-content').nth(4)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-content",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 6,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '线上观测', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('线上观测', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('线上观测', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span class=\"menu-name\" data-v-b6725bbc=\"\">线上观测</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-b6725bbc=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至线上观测页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 10,
      "name": "自动优化",
      "tag": "div",
      "text": "自动优化",
      "type": "",
      "role": "button",
      "id": "",
      "className": "menu-content",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-content').nth(5)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-content').nth(5)",
        "page.getByRole('button', { name: '自动优化', exact: true })",
        "div.menu-content",
        "page.getByText('自动优化', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-content').nth(5)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-content",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 6,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '自动优化', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('自动优化', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('自动优化', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span class=\"menu-name\" data-v-b6725bbc=\"\">自动优化</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-b6725bbc=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至自动优化页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 11,
      "name": "空间管理",
      "tag": "div",
      "text": "空间管理",
      "type": "",
      "role": "button",
      "id": "",
      "className": "flex items-center pl-[16px] h-[32px] menu-item rounded-[6px]",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-item').nth(2)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-item').nth(2)",
        "page.getByRole('button', { name: '空间管理', exact: true })",
        "div.menu-item",
        "page.getByText('空间管理', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-item').nth(2)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-item",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 4,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 4,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '空间管理', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('空间管理', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('空间管理', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span data-v-02df9fc5=\"\" class=\"ml-[8px] user-select-none text-text-neutral route-name\">空间管理</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-02df9fc5=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至空间管理页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 12,
      "name": "文档中心",
      "tag": "div",
      "text": "文档中心",
      "type": "",
      "role": "button",
      "id": "",
      "className": "flex items-center pl-[16px] h-[32px] menu-item rounded-[6px]",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.menu-item').nth(3)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.menu-item').nth(3)",
        "page.getByRole('button', { name: '文档中心', exact: true })",
        "div.menu-item",
        "page.getByText('文档中心', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.menu-item').nth(3)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.menu-item",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 4,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 4,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '文档中心', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('文档中心', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('文档中心', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span data-v-02df9fc5=\"\" class=\"ml-[8px] user-select-none text-text-neutral route-name\">文档中心</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-02df9fc5=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "左侧导航菜单项，跳转至文档中心页面",
      "section": "左侧导航栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 13,
      "name": "div element",
      "tag": "div",
      "text": "",
      "type": "",
      "role": "button",
      "id": "",
      "className": "more-btn fc",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "css",
        "value": "div",
        "score": 15,
        "reason": "CSS fallback",
        "runtime": {
          "checked": true,
          "actionTrial": "skipped",
          "matchCount": 643,
          "isUnique": false,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "div"
      ],
      "locatorCandidates": [
        {
          "strategy": "css",
          "value": "div",
          "score": 15,
          "stability": 50,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 643,
          "reason": "CSS fallback",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 643,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": false,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": false,
        "realTimeChecked": true,
        "actionTrial": "skipped",
        "matchCount": 643,
        "selectedScore": 15
      },
      "isUnique": false,
      "matchCount": 643,
      "framePath": [],
      "context": [],
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 14,
      "name": "div element",
      "tag": "div",
      "text": "",
      "type": "",
      "role": "button",
      "id": "",
      "className": "ml-[8px] w-[172px] cursor-pointer",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "css",
        "value": "div.cursor-pointer",
        "score": 39,
        "reason": "framework interaction class",
        "runtime": {
          "checked": true,
          "actionTrial": "skipped",
          "matchCount": 7,
          "isUnique": false,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.cursor-pointer').nth(1)",
        "div.cursor-pointer"
      ],
      "locatorCandidates": [
        {
          "strategy": "css",
          "value": "div.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 7,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 7,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.locator('div.cursor-pointer').nth(1)",
          "score": 0,
          "stability": 86,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for locator('div.cursor-pointer').nth(1)\u001b[22m\n\u001b[2m    - locator resolved to <div data-v-02df9fc5=\"\" class=\"ml-[8px] w-[172px] cursor-pointer\">…</div>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div data-v-02df9fc5=\"\" class=\"flex flex-col pr-[16px]\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": false,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": false,
        "realTimeChecked": true,
        "actionTrial": "skipped",
        "matchCount": 7,
        "selectedScore": 39
      },
      "isUnique": false,
      "matchCount": 7,
      "framePath": [],
      "context": [],
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 15,
      "name": "bg.br",
      "tag": "div",
      "text": "bg.br",
      "type": "",
      "role": "button",
      "id": "",
      "className": "font-semibold flex items-center cursor-pointer flex-1 w-0",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "css",
        "value": "div.cursor-pointer",
        "score": 39,
        "reason": "framework interaction class",
        "runtime": {
          "checked": true,
          "actionTrial": "skipped",
          "matchCount": 7,
          "isUnique": false,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.cursor-pointer').nth(2)",
        "page.getByRole('button', { name: 'bg.br', exact: true })",
        "div.cursor-pointer",
        "page.getByText('bg.br', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "css",
          "value": "div.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 7,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 7,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('bg.br', { exact: true })",
          "score": 27,
          "stability": 62,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 2,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 2,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.locator('div.cursor-pointer').nth(2)",
          "score": 0,
          "stability": 86,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for locator('div.cursor-pointer').nth(2)\u001b[22m\n\u001b[2m    - locator resolved to <div data-v-794b1258=\"\" class=\"font-semibold flex items-center cursor-pointer flex-1 w-0\">…</div>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div data-v-02df9fc5=\"\" class=\"flex flex-col pr-[16px]\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: 'bg.br', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": false,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": false,
        "realTimeChecked": true,
        "actionTrial": "skipped",
        "matchCount": 7,
        "selectedScore": 39
      },
      "isUnique": false,
      "matchCount": 7,
      "framePath": [],
      "context": [],
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 16,
      "name": "知识库列表项操作按钮",
      "tag": "div",
      "text": "",
      "type": "",
      "role": "button",
      "id": "",
      "className": "cursor-pointer mr-[4px]",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.cursor-pointer').nth(3)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.cursor-pointer').nth(3)",
        "div.cursor-pointer"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.cursor-pointer').nth(3)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 7,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 7,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "知识库列表每行右侧的更多操作按钮（如编辑、删除等）",
      "section": "知识库列表区域",
      "visible": true,
      "visualConfidence": 0.93,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 17,
      "name": "知识库类型单选框（知识库）",
      "tag": "input",
      "text": "",
      "type": "radio",
      "role": "radio",
      "id": "",
      "className": "uui-radio-input",
      "placeholder": "",
      "action": "check",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('input[name=\"uuiRadioGroup_1786185882308_0\"]').nth(0)",
        "score": 76,
        "reason": "name based CSS selector with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('input[name=\"uuiRadioGroup_1786185882308_0\"]').nth(0)",
        "input[name=\"uuiRadioGroup_1786185882308_0\"]"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('input[name=\"uuiRadioGroup_1786185882308_0\"]').nth(0)",
          "score": 76,
          "stability": 68,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "name based CSS selector with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "input[name=\"uuiRadioGroup_1786185882308_0\"]",
          "score": 21,
          "stability": 56,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 2,
          "reason": "name based CSS selector",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 2,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 76
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "知识库类型筛选单选按钮，标识‘知识库’类型",
      "section": "筛选区域",
      "visible": true,
      "visualConfidence": 0.76,
      "element_type": "RADIO",
      "action_type": "check",
      "semantic_evidence": {
        "tag": "input",
        "input_type": "radio",
        "role": "radio"
      },
      "semantic_conflicts": []
    },
    {
      "index": 18,
      "name": "uuiRadioGroup_1786185882308_0",
      "tag": "input",
      "text": "",
      "type": "radio",
      "role": "radio",
      "id": "",
      "className": "uui-radio-input",
      "placeholder": "",
      "action": "check",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "css",
        "value": "input[name=\"uuiRadioGroup_1786185882308_0\"]",
        "score": 21,
        "reason": "name based CSS selector",
        "runtime": {
          "checked": true,
          "actionTrial": "skipped",
          "matchCount": 2,
          "isUnique": false,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('input[name=\"uuiRadioGroup_1786185882308_0\"]').nth(1)",
        "input[name=\"uuiRadioGroup_1786185882308_0\"]"
      ],
      "locatorCandidates": [
        {
          "strategy": "css",
          "value": "input[name=\"uuiRadioGroup_1786185882308_0\"]",
          "score": 21,
          "stability": 56,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 2,
          "reason": "name based CSS selector",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 2,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.locator('input[name=\"uuiRadioGroup_1786185882308_0\"]').nth(1)",
          "score": 0,
          "stability": 68,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 1,
          "reason": "name based CSS selector with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "failed",
            "matchCount": 1,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false,
            "error": "locator.check: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for locator('input[name=\"uuiRadioGroup_1786185882308_0\"]').nth(1)\u001b[22m\n\u001b[2m    - locator resolved to <input type=\"radio\" class=\"uui-radio-input\" name=\"uuiRadioGroup_1786185882308_0\"/>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <aside data-v-02df9fc5=\"\" class=\"uui-layout-sider uui-layout-sider-dark uui-layout-sider-left\">…</aside> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
          }
        }
      ],
      "validation": {
        "isUnique": false,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": false,
        "realTimeChecked": true,
        "actionTrial": "skipped",
        "matchCount": 2,
        "selectedScore": 21
      },
      "isUnique": false,
      "matchCount": 2,
      "framePath": [],
      "context": [],
      "element_type": "RADIO",
      "action_type": "check",
      "semantic_evidence": {
        "tag": "input",
        "input_type": "radio",
        "role": "radio"
      },
      "semantic_conflicts": []
    },
    {
      "index": 19,
      "name": "关键词搜索输入框",
      "tag": "input",
      "text": "",
      "type": "text",
      "role": "textbox",
      "id": "",
      "className": "uui-input",
      "placeholder": "请输入关键词搜索",
      "action": "fill",
      "actionDescription": "输入文本",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.getByPlaceholder('请输入关键词搜索', { exact: true })",
        "score": 94,
        "reason": "placeholder text",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.getByPlaceholder('请输入关键词搜索', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.getByPlaceholder('请输入关键词搜索', { exact: true })",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "placeholder text",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "用于按名称或描述搜索知识库的文本输入框",
      "section": "顶部搜索栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "INPUT",
      "action_type": "fill",
      "semantic_evidence": {
        "tag": "input",
        "input_type": "text",
        "role": "textbox"
      },
      "semantic_conflicts": []
    },
    {
      "index": 20,
      "name": "知识库标签",
      "tag": "span",
      "text": "知识库",
      "type": "",
      "role": "button",
      "id": "",
      "className": "item transition-all duration-200 cursor-pointer text-brand-primary font-bold active-item",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('span.cursor-pointer').nth(0)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('span.cursor-pointer').nth(0)",
        "page.getByRole('button', { name: '知识库', exact: true })",
        "span.cursor-pointer",
        "page.getByText('知识库', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('span.cursor-pointer').nth(0)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('知识库', { exact: true })",
          "score": 70,
          "stability": 62,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "span.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 5,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 5,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '知识库', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "顶部标签栏中高亮显示的‘知识库’分类标签，表示当前视图为知识库类型",
      "section": "顶部标签栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "span",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 21,
      "name": "数据库标签",
      "tag": "span",
      "text": "数据库",
      "type": "",
      "role": "button",
      "id": "",
      "className": "item transition-all duration-200 cursor-pointer",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('span.cursor-pointer').nth(1)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('span.cursor-pointer').nth(1)",
        "page.getByRole('button', { name: '数据库', exact: true })",
        "span.cursor-pointer",
        "page.getByText('数据库', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('span.cursor-pointer').nth(1)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('数据库', { exact: true })",
          "score": 70,
          "stability": 62,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "span.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 5,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 5,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '数据库', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "顶部标签栏中‘数据库’分类标签，可切换至数据库视图",
      "section": "顶部标签栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "span",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 22,
      "name": "插件库标签",
      "tag": "span",
      "text": "插件库",
      "type": "",
      "role": "button",
      "id": "",
      "className": "item transition-all duration-200 cursor-pointer",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('span.cursor-pointer').nth(2)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('span.cursor-pointer').nth(2)",
        "page.getByRole('button', { name: '插件库', exact: true })",
        "span.cursor-pointer",
        "page.getByText('插件库', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('span.cursor-pointer').nth(2)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('插件库', { exact: true })",
          "score": 70,
          "stability": 62,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "span.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 5,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 5,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '插件库', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "顶部标签栏中‘插件库’分类标签，可切换至插件库视图",
      "section": "顶部标签栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "span",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 23,
      "name": "声纹组标签",
      "tag": "span",
      "text": "声纹组",
      "type": "",
      "role": "button",
      "id": "",
      "className": "item transition-all duration-200 cursor-pointer",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('span.cursor-pointer').nth(3)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('span.cursor-pointer').nth(3)",
        "page.getByRole('button', { name: '声纹组', exact: true })",
        "span.cursor-pointer",
        "page.getByText('声纹组', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('span.cursor-pointer').nth(3)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('声纹组', { exact: true })",
          "score": 70,
          "stability": 62,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "span.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 5,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 5,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '声纹组', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "顶部标签栏中‘声纹组’分类标签，可切换至声纹组视图",
      "section": "顶部标签栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "span",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 24,
      "name": "卡片标签",
      "tag": "span",
      "text": "卡片",
      "type": "",
      "role": "button",
      "id": "",
      "className": "item transition-all duration-200 cursor-pointer",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('span.cursor-pointer').nth(4)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('span.cursor-pointer').nth(4)",
        "page.getByRole('button', { name: '卡片', exact: true })",
        "span.cursor-pointer",
        "page.getByText('卡片', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('span.cursor-pointer').nth(4)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('卡片', { exact: true })",
          "score": 70,
          "stability": 62,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "span.cursor-pointer",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 5,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 5,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '卡片', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "顶部标签栏中‘卡片’分类标签，可切换至卡片视图",
      "section": "顶部标签栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "span",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 25,
      "name": "全部筛选下拉框",
      "tag": "div",
      "text": "全部",
      "type": "",
      "role": "combobox",
      "id": "",
      "className": "uui-select batch-filter-select w-[132px] uui-select-default uui-select-variant-surface uui-select-single uui-select-show-arrow batch-filter-select w-[132px]",
      "placeholder": "",
      "action": "selectOption",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.uui-select').nth(0)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.uui-select').nth(0)",
        "page.getByRole('combobox', { name: '全部', exact: true })",
        "div.uui-select",
        "page.getByText('全部', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.uui-select').nth(0)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.uui-select",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 5,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 5,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('全部', { exact: true })",
          "score": 27,
          "stability": 62,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 2,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 2,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('combobox', { name: '全部', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "资源状态筛选下拉框，默认显示‘全部’，支持筛选已发布/未发布等状态",
      "section": "筛选区域",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "DROPDOWN",
      "action_type": "select",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "combobox"
      },
      "semantic_conflicts": [
        "action_type:selectoption->select"
      ]
    },
    {
      "index": 26,
      "name": "添加资源",
      "tag": "button",
      "text": "添加资源",
      "type": "button",
      "role": "button",
      "id": "",
      "className": "uui-btn uui-btn-small-size uui-btn-default uui-btn-primary uui-btn-variant-surface min-w-[110px] flex items-center justify-center !px-3",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.getByRole('button', { name: '添加资源', exact: true })",
        "score": 92,
        "reason": "role and accessible name",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.getByRole('button', { name: '添加资源', exact: true })",
        "page.getByText('添加资源', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '添加资源', exact: true })",
          "score": 92,
          "stability": 84,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('添加资源', { exact: true })",
          "score": 70,
          "stability": 62,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 92
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "在知识库列表页添加新资源（如上传文件、导入等）的操作按钮",
      "section": "顶部操作栏",
      "visible": true,
      "visualConfidence": 0.92,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "button",
        "input_type": "button",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 27,
      "name": "列表视图",
      "tag": "div",
      "text": "列表视图",
      "type": "",
      "role": "button",
      "id": "",
      "className": "view-toggle-btn",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.view-toggle-btn').nth(0)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.view-toggle-btn').nth(0)",
        "page.getByRole('button', { name: '列表视图', exact: true })",
        "div.view-toggle-btn",
        "page.getByText('列表视图', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.view-toggle-btn').nth(0)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.view-toggle-btn",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 2,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 2,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '列表视图', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('列表视图', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "视图切换按钮，当前未激活，点击可切换为列表展示模式",
      "section": "视图切换栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 28,
      "name": "宫格视图",
      "tag": "div",
      "text": "宫格视图",
      "type": "",
      "role": "button",
      "id": "",
      "className": "view-toggle-btn active",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.view-toggle-btn').nth(1)",
        "score": 94,
        "reason": "framework interaction class with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "page.locator('div.view-toggle-btn').nth(1)",
        "page.getByRole('button', { name: '宫格视图', exact: true })",
        "div.view-toggle-btn",
        "page.getByText('宫格视图', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.view-toggle-btn').nth(1)",
          "score": 94,
          "stability": 86,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "div.view-toggle-btn",
          "score": 39,
          "stability": 74,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 2,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 2,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '宫格视图', exact: true })",
          "score": 0,
          "stability": 84,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('宫格视图', { exact: true })",
          "score": 0,
          "stability": 62,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 0,
            "isUnique": false,
            "isVisible": false,
            "isEnabled": false
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 94
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "视图切换按钮，当前已激活，以宫格（网格）形式展示知识库资源",
      "section": "视图切换栏",
      "visible": true,
      "visualConfidence": 0.94,
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "div",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 29,
      "name": "button element",
      "tag": "button",
      "text": "",
      "type": "",
      "role": "button",
      "id": "",
      "className": "uui-modal-close",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('button').nth(0)",
        "score": 52,
        "reason": "CSS fallback with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "button",
        "page.locator('button').nth(0)"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('button').nth(0)",
          "score": 52,
          "stability": 44,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "CSS fallback with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "button",
          "score": 15,
          "stability": 50,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 46,
          "reason": "CSS fallback",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 46,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 52
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "button",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    },
    {
      "index": 30,
      "name": "button element",
      "tag": "button",
      "text": "",
      "type": "",
      "role": "button",
      "id": "",
      "className": "uui-modal-close",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('button').nth(1)",
        "score": 52,
        "reason": "CSS fallback with nth() disambiguation",
        "runtime": {
          "checked": true,
          "actionTrial": "passed",
          "matchCount": 1,
          "isUnique": true,
          "isVisible": true,
          "isEnabled": true
        }
      },
      "allLocators": [
        "button",
        "page.locator('button').nth(1)"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('button').nth(1)",
          "score": 52,
          "stability": 44,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "CSS fallback with nth() disambiguation",
          "runtime": {
            "checked": true,
            "actionTrial": "passed",
            "matchCount": 1,
            "isUnique": true,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "css",
          "value": "button",
          "score": 15,
          "stability": 50,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 46,
          "reason": "CSS fallback",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 46,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        }
      ],
      "validation": {
        "isUnique": true,
        "isVisible": true,
        "isEnabled": true,
        "isActionCompatible": true,
        "realTimeChecked": true,
        "actionTrial": "passed",
        "matchCount": 1,
        "selectedScore": 52
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "element_type": "BUTTON",
      "action_type": "click",
      "semantic_evidence": {
        "tag": "button",
        "input_type": "",
        "role": "button"
      },
      "semantic_conflicts": []
    }
  ],
  "summary": {
    "elementCount": 30,
    "testableElementCount": 30,
    "actions": {
      "click": 26,
      "check": 2,
      "fill": 1,
      "selectOption": 1
    },
    "frameElementCount": 0,
    "duplicateNameCount": 5
  },
  "artifacts": {
    "json": "D:\\code\\python\\ai-test-hub\\backend\\app\\modules\\automation\\ui_automation\\element-imports\\project_18\\3_page\\extracted-elements.json",
    "markdown": "D:\\code\\python\\ai-test-hub\\backend\\app\\modules\\automation\\ui_automation\\element-imports\\project_18\\3_page\\extracted-elements.md",
    "pageSourceSnapshot": "D:\\code\\python\\ai-test-hub\\backend\\app\\modules\\automation\\ui_automation\\element-imports\\project_18\\3_page\\page-source.html",
    "accessibilitySnapshot": "D:\\code\\python\\ai-test-hub\\backend\\app\\modules\\automation\\ui_automation\\element-imports\\project_18\\3_page\\accessibility-snapshot.json"
  },
  "metadata": {
    "skill": "web-page-extractor",
    "extractor": "extract_page_cli",
    "locatorValidation": {
      "enabled": true,
      "mode": "playwright",
      "checks": [
        "uniqueness",
        "visibility",
        "enabled",
        "actionCompatibility",
        "actionTrial",
        "stabilityScore",
        "runtime"
      ],
      "runtime": {
        "enabled": true,
        "performed": true,
        "hiddenElementCount": 85
      }
    },
    "ai": {
      "used": true,
      "model": "qwen-plus",
      "vision_used": true,
      "screenshot_available": true,
      "fallback": "",
      "matched_count": 24,
      "visual_findings": []
    }
  },
  "visualFindings": []
}
```
