# UI 元素解析结果 - 工作台列表

- Skill: `web-page-extractor`
- 元素数量: 27

| 元素名称 | 页面 | 选择器类型 | 选择器值 | 描述 |
| --- | --- | --- | --- | --- |
| 工作台列表项 | 工作台列表 | playwright | `page.locator('div.cursor-pointer').nth(0)` | 可点击的工作台列表容器，用于触发进入对应工作台 |
| 创建智能体 | 工作台列表 | role | `page.getByRole('button', { name: '创建智能体', exact: true })` | 主操作按钮，用于新建智能体 |
| 探索广场 | 工作台列表 | playwright | `page.locator('div.menu-item').nth(0)` | 导航菜单项，跳转至探索广场页面 |
| 批量任务 | 工作台列表 | playwright | `page.locator('div.menu-item').nth(1)` | 导航菜单项，跳转至批量任务页面 |
| 工作台 | 工作台列表 | playwright | `page.locator('div.menu-content').nth(0)` | 当前激活的导航项，标识当前所在页面 |
| 资源库 | 工作台列表 | playwright | `page.locator('div.menu-content').nth(1)` | 导航菜单项，跳转至资源库页面 |
| 效果评测 | 工作台列表 | playwright | `page.locator('div.menu-content').nth(2)` | 导航菜单项，跳转至效果评测页面 |
| 发布管理 | 工作台列表 | playwright | `page.locator('div.menu-content').nth(3)` | 导航菜单项，跳转至发布管理页面 |
| 线上观测 | 工作台列表 | playwright | `page.locator('div.menu-content').nth(4)` | 导航菜单项，跳转至线上观测页面 |
| 自动优化 | 工作台列表 | playwright | `page.locator('div.menu-content').nth(5)` | 导航菜单项，跳转至自动优化页面 |
| 空间管理 | 工作台列表 | playwright | `page.locator('div.menu-item').nth(2)` | 导航菜单项，跳转至空间管理页面 |
| 文档中心 | 工作台列表 | playwright | `page.locator('div.menu-item').nth(3)` | 导航菜单项，跳转至文档中心页面 |
| div element | 工作台列表 | css | `div` | 点击元素 |
| div element | 工作台列表 | css | `div.cursor-pointer` | 点击元素 |
| bg.br | 工作台列表 | text | `page.getByText('bg.br', { exact: true })` | 点击元素 |
| 更多操作 | 工作台列表 | playwright | `page.locator('div.cursor-pointer').nth(3)` | 工作台列表项右侧的‘更多’操作按钮（如…） |
| 搜索智能体 | 工作台列表 | placeholder | `page.getByPlaceholder('搜索智能体', { exact: true })` | 输入框，用于按名称搜索工作台/智能体 |
| 状态筛选 | 工作台列表 | text | `page.getByText('全部', { exact: true }).nth(0)` | 下拉选择器，用于筛选工作台状态（如全部、运行中、已停止等） |
| 类型筛选 | 工作台列表 | text | `page.getByText('全部', { exact: true }).nth(1)` | 下拉选择器，用于筛选工作台类型（如全部、标准、实验等） |
| 可见性筛选 | 工作台列表 | text | `page.getByText('全部', { exact: true }).nth(2)` | 下拉选择器，用于筛选工作台可见范围（如全部、私有、共享等） |
| 排序方式 | 工作台列表 | playwright | `page.locator('div.uui-select').nth(3)` | 下拉选择器，用于按创建时间、更新时间等排序工作台列表 |
| 列表视图 | 工作台列表 | playwright | `page.locator('div.view-toggle-btn').nth(0)` | 视图切换按钮，切换为列表展示模式 |
| 宫格视图 | 工作台列表 | playwright | `page.locator('div.view-toggle-btn').nth(1)` | 视图切换按钮，当前激活，切换为网格展示模式 |
| 导入 | 工作台列表 | css | `div.import-button` | 操作按钮，用于导入已有智能体配置 |
| 创建 | 工作台列表 | role | `page.getByRole('button', { name: '创建', exact: true })` | 快捷创建按钮，用于快速新建工作台/智能体 |
| 关闭模态框 | 工作台列表 | playwright | `page.locator('button').nth(0)` | 模态框右上角关闭按钮（X） |
| 关闭模态框 | 工作台列表 | playwright | `page.locator('button').nth(1)` | 另一处模态框右上角关闭按钮（X），可能为嵌套或备用模态框 |

## 原始摘要

```json
{
  "elementCount": 27,
  "testableElementCount": 27,
  "actions": {
    "click": 22,
    "fill": 1,
    "selectOption": 4
  },
  "frameElementCount": 0,
  "duplicateNameCount": 6
}
```


## Extractor JSON

```json
{
  "schemaVersion": "1.1.0",
  "source": {
    "url": "https://www.cybotstar.cn/workspace",
    "title": "工作台列表",
    "htmlFile": "D:\\code\\python\\ai-test-hub\\backend\\app\\modules\\automation\\ui_automation\\page-sources\\project_18\\page\\import_4\\captured-page.html"
  },
  "pageInfo": {
    "pageType": "imported_page",
    "purpose": "工作台列表",
    "capabilities": [
      "click",
      "fill",
      "selectOption"
    ]
  },
  "analysis": {
    "url": "https://www.cybotstar.cn/workspace",
    "title": "工作台列表",
    "extractionMode": "playwright"
  },
  "elements": [
    {
      "index": 1,
      "name": "工作台列表项",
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
          "matchCount": 13,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 13,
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
      "description": "可点击的工作台列表容器，用于触发进入对应工作台",
      "section": "工作台列表区域",
      "visible": true,
      "visualConfidence": 0.9,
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
          "matchCount": 3,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 3,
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
      "description": "导航菜单项，跳转至探索广场页面",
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
      "description": "导航菜单项，跳转至批量任务页面",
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
      "className": "menu-content active-route",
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
          "value": "page.getByText('工作台', { exact: true })",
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
      "description": "当前激活的导航项，标识当前所在页面",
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
      "className": "menu-content",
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
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('资源库', { exact: true })",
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
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('资源库', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span class=\"menu-name\" data-v-5f6f4307=\"\">资源库</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-5f6f4307=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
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
      "description": "导航菜单项，跳转至资源库页面",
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
      "description": "导航菜单项，跳转至效果评测页面",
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
      "description": "导航菜单项，跳转至发布管理页面",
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
      "description": "导航菜单项，跳转至线上观测页面",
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
      "description": "导航菜单项，跳转至自动优化页面",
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
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('空间管理', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span data-v-02df9fc5=\"\" class=\"ml-[8px] user-select-none text-text-neutral route-name\">空间管理</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-02df9fc5=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n\u001b[2m  - element was detached from the DOM, retrying\u001b[22m\n\u001b[2m    - locator resolved to <span data-v-02df9fc5=\"\" class=\"ml-[8px] user-select-none text-text-neutral route-name\">空间管理</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-02df9fc5=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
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
      "description": "导航菜单项，跳转至空间管理页面",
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
      "description": "导航菜单项，跳转至文档中心页面",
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
          "matchCount": 840,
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
          "matchCount": 840,
          "reason": "CSS fallback",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 840,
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
        "matchCount": 840,
        "selectedScore": 15
      },
      "isUnique": false,
      "matchCount": 840,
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
          "matchCount": 13,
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
          "matchCount": 13,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 13,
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
        "matchCount": 13,
        "selectedScore": 39
      },
      "isUnique": false,
      "matchCount": 13,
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
          "matchCount": 13,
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
          "matchCount": 13,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 13,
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
        "matchCount": 13,
        "selectedScore": 39
      },
      "isUnique": false,
      "matchCount": 13,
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
      "name": "更多操作",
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
          "matchCount": 13,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 13,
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
      "description": "工作台列表项右侧的‘更多’操作按钮（如…）",
      "section": "工作台列表区域",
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
      "index": 17,
      "name": "搜索智能体",
      "tag": "input",
      "text": "",
      "type": "text",
      "role": "textbox",
      "id": "",
      "className": "uui-input",
      "placeholder": "搜索智能体",
      "action": "fill",
      "actionDescription": "输入文本",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.getByPlaceholder('搜索智能体', { exact: true })",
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
        "page.getByPlaceholder('搜索智能体', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.getByPlaceholder('搜索智能体', { exact: true })",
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
      "description": "输入框，用于按名称搜索工作台/智能体",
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
      "index": 18,
      "name": "状态筛选",
      "tag": "div",
      "text": "全部",
      "type": "",
      "role": "combobox",
      "id": "",
      "className": "uui-select uui-select-default uui-select-variant-surface uui-select-single uui-select-show-arrow",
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
        "page.getByRole('combobox', { name: '全部', exact: true }).nth(0)",
        "div.uui-select",
        "page.getByRole('combobox', { name: '全部', exact: true })",
        "page.getByText('全部', { exact: true }).nth(0)",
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
          "strategy": "playwright",
          "value": "page.getByText('全部', { exact: true }).nth(0)",
          "score": 64,
          "stability": 56,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text with nth() disambiguation",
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
          "matchCount": 9,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 9,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('全部', { exact: true })",
          "score": 9,
          "stability": 44,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "visible text",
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
          "value": "page.getByRole('combobox', { name: '全部', exact: true }).nth(0)",
          "score": 0,
          "stability": 78,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name with nth() disambiguation",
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
          "value": "page.getByRole('combobox', { name: '全部', exact: true })",
          "score": 0,
          "stability": 66,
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
      "description": "下拉选择器，用于筛选工作台状态（如全部、运行中、已停止等）",
      "section": "顶部筛选栏",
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
      "index": 19,
      "name": "类型筛选",
      "tag": "div",
      "text": "全部",
      "type": "",
      "role": "combobox",
      "id": "",
      "className": "uui-select uui-select-default uui-select-variant-surface uui-select-single uui-select-show-arrow",
      "placeholder": "",
      "action": "selectOption",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.uui-select').nth(1)",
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
        "page.locator('div.uui-select').nth(1)",
        "page.getByRole('combobox', { name: '全部', exact: true }).nth(1)",
        "div.uui-select",
        "page.getByRole('combobox', { name: '全部', exact: true })",
        "page.getByText('全部', { exact: true }).nth(1)",
        "page.getByText('全部', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.uui-select').nth(1)",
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
          "value": "page.getByText('全部', { exact: true }).nth(1)",
          "score": 64,
          "stability": 56,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text with nth() disambiguation",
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
          "matchCount": 9,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 9,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('全部', { exact: true })",
          "score": 9,
          "stability": 44,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "visible text",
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
          "value": "page.getByRole('combobox', { name: '全部', exact: true }).nth(1)",
          "score": 0,
          "stability": 78,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name with nth() disambiguation",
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
          "value": "page.getByRole('combobox', { name: '全部', exact: true })",
          "score": 0,
          "stability": 66,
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
      "description": "下拉选择器，用于筛选工作台类型（如全部、标准、实验等）",
      "section": "顶部筛选栏",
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
      "index": 20,
      "name": "可见性筛选",
      "tag": "div",
      "text": "全部",
      "type": "",
      "role": "combobox",
      "id": "",
      "className": "uui-select uui-select-default uui-select-variant-surface uui-select-single uui-select-show-arrow",
      "placeholder": "",
      "action": "selectOption",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.uui-select').nth(2)",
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
        "page.locator('div.uui-select').nth(2)",
        "page.getByRole('combobox', { name: '全部', exact: true }).nth(2)",
        "div.uui-select",
        "page.getByRole('combobox', { name: '全部', exact: true })",
        "page.getByText('全部', { exact: true }).nth(2)",
        "page.getByText('全部', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.uui-select').nth(2)",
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
          "value": "page.getByText('全部', { exact: true }).nth(2)",
          "score": 64,
          "stability": 56,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text with nth() disambiguation",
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
          "matchCount": 9,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 9,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('全部', { exact: true })",
          "score": 9,
          "stability": 44,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "visible text",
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
          "value": "page.getByRole('combobox', { name: '全部', exact: true }).nth(2)",
          "score": 0,
          "stability": 78,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name with nth() disambiguation",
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
          "value": "page.getByRole('combobox', { name: '全部', exact: true })",
          "score": 0,
          "stability": 66,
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
      "description": "下拉选择器，用于筛选工作台可见范围（如全部、私有、共享等）",
      "section": "顶部筛选栏",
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
      "index": 21,
      "name": "排序方式",
      "tag": "div",
      "text": "按创建时间排序",
      "type": "",
      "role": "combobox",
      "id": "",
      "className": "uui-select w-[180px] time-select uui-select-default uui-select-variant-surface uui-select-single uui-select-show-arrow w-[180px] time-select",
      "placeholder": "",
      "action": "selectOption",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.uui-select').nth(3)",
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
        "page.locator('div.uui-select').nth(3)",
        "page.getByRole('combobox', { name: '按创建时间排序', exact: true })",
        "div.uui-select",
        "page.getByText('按创建时间排序', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.uui-select').nth(3)",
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
          "matchCount": 9,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 9,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('按创建时间排序', { exact: true })",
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
          "value": "page.getByRole('combobox', { name: '按创建时间排序', exact: true })",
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
      "description": "下拉选择器，用于按创建时间、更新时间等排序工作台列表",
      "section": "顶部筛选栏",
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
      "index": 22,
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
      "description": "视图切换按钮，切换为列表展示模式",
      "section": "顶部视图控制栏",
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
      "index": 23,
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
      "description": "视图切换按钮，当前激活，切换为网格展示模式",
      "section": "顶部视图控制栏",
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
      "index": 24,
      "name": "导入",
      "tag": "div",
      "text": "导入",
      "type": "",
      "role": "button",
      "id": "",
      "className": "import-button",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "css",
        "value": "div.import-button",
        "score": 100,
        "reason": "framework interaction class",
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
        "div.import-button",
        "page.getByRole('button', { name: '导入', exact: true })",
        "page.getByText('导入', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "css",
          "value": "div.import-button",
          "score": 100,
          "stability": 92,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class",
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
          "value": "page.getByRole('button', { name: '导入', exact: true })",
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
          "value": "page.getByText('导入', { exact: true })",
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
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('导入', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span class=\"ml-[4px]\" data-v-7310cad1=\"\">导入</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div data-v-7310cad1=\"\" class=\"flex items-center gap-1 p-1 mr-2 shrink-0\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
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
        "selectedScore": 100
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "操作按钮，用于导入已有智能体配置",
      "section": "顶部操作栏",
      "visible": true,
      "visualConfidence": 1.0,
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
      "index": 25,
      "name": "创建",
      "tag": "button",
      "text": "创建",
      "type": "button",
      "role": "button",
      "id": "",
      "className": "uui-btn uui-btn-large-size uui-btn-default uui-btn-primary uui-btn-variant-surface w-[216px] h-[32px] w-auto px-4",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.getByRole('button', { name: '创建', exact: true })",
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
        "page.getByRole('button', { name: '创建', exact: true })",
        "page.getByText('创建', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '创建', exact: true })",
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
          "value": "page.getByText('创建', { exact: true })",
          "score": 27,
          "stability": 62,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 5,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 5,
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
      "description": "快捷创建按钮，用于快速新建工作台/智能体",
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
      "index": 26,
      "name": "关闭模态框",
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
          "matchCount": 53,
          "reason": "CSS fallback",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 53,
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
      "description": "模态框右上角关闭按钮（X）",
      "section": "模态框",
      "visible": true,
      "visualConfidence": 0.52,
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
      "index": 27,
      "name": "关闭模态框",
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
          "matchCount": 53,
          "reason": "CSS fallback",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 53,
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
      "description": "另一处模态框右上角关闭按钮（X），可能为嵌套或备用模态框",
      "section": "模态框",
      "visible": true,
      "visualConfidence": 0.52,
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
      "name": "工作台列表项",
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
          "matchCount": 13,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 13,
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
      "description": "可点击的工作台列表容器，用于触发进入对应工作台",
      "section": "工作台列表区域",
      "visible": true,
      "visualConfidence": 0.9,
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
          "matchCount": 3,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 3,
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
      "description": "导航菜单项，跳转至探索广场页面",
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
      "description": "导航菜单项，跳转至批量任务页面",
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
      "className": "menu-content active-route",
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
          "value": "page.getByText('工作台', { exact: true })",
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
      "description": "当前激活的导航项，标识当前所在页面",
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
      "className": "menu-content",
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
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('资源库', { exact: true })",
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
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('资源库', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span class=\"menu-name\" data-v-5f6f4307=\"\">资源库</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-5f6f4307=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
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
      "description": "导航菜单项，跳转至资源库页面",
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
      "description": "导航菜单项，跳转至效果评测页面",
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
      "description": "导航菜单项，跳转至发布管理页面",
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
      "description": "导航菜单项，跳转至线上观测页面",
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
      "description": "导航菜单项，跳转至自动优化页面",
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
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('空间管理', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span data-v-02df9fc5=\"\" class=\"ml-[8px] user-select-none text-text-neutral route-name\">空间管理</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-02df9fc5=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n\u001b[2m  - element was detached from the DOM, retrying\u001b[22m\n\u001b[2m    - locator resolved to <span data-v-02df9fc5=\"\" class=\"ml-[8px] user-select-none text-text-neutral route-name\">空间管理</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div class=\"\" data-v-aa40c182=\"\" data-v-02df9fc5=\"\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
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
      "description": "导航菜单项，跳转至空间管理页面",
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
      "description": "导航菜单项，跳转至文档中心页面",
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
          "matchCount": 840,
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
          "matchCount": 840,
          "reason": "CSS fallback",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 840,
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
        "matchCount": 840,
        "selectedScore": 15
      },
      "isUnique": false,
      "matchCount": 840,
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
          "matchCount": 13,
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
          "matchCount": 13,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 13,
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
        "matchCount": 13,
        "selectedScore": 39
      },
      "isUnique": false,
      "matchCount": 13,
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
          "matchCount": 13,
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
          "matchCount": 13,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 13,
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
        "matchCount": 13,
        "selectedScore": 39
      },
      "isUnique": false,
      "matchCount": 13,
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
      "name": "更多操作",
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
          "matchCount": 13,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 13,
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
      "description": "工作台列表项右侧的‘更多’操作按钮（如…）",
      "section": "工作台列表区域",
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
      "index": 17,
      "name": "搜索智能体",
      "tag": "input",
      "text": "",
      "type": "text",
      "role": "textbox",
      "id": "",
      "className": "uui-input",
      "placeholder": "搜索智能体",
      "action": "fill",
      "actionDescription": "输入文本",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.getByPlaceholder('搜索智能体', { exact: true })",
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
        "page.getByPlaceholder('搜索智能体', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.getByPlaceholder('搜索智能体', { exact: true })",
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
      "description": "输入框，用于按名称搜索工作台/智能体",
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
      "index": 18,
      "name": "状态筛选",
      "tag": "div",
      "text": "全部",
      "type": "",
      "role": "combobox",
      "id": "",
      "className": "uui-select uui-select-default uui-select-variant-surface uui-select-single uui-select-show-arrow",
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
        "page.getByRole('combobox', { name: '全部', exact: true }).nth(0)",
        "div.uui-select",
        "page.getByRole('combobox', { name: '全部', exact: true })",
        "page.getByText('全部', { exact: true }).nth(0)",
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
          "strategy": "playwright",
          "value": "page.getByText('全部', { exact: true }).nth(0)",
          "score": 64,
          "stability": 56,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text with nth() disambiguation",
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
          "matchCount": 9,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 9,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('全部', { exact: true })",
          "score": 9,
          "stability": 44,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "visible text",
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
          "value": "page.getByRole('combobox', { name: '全部', exact: true }).nth(0)",
          "score": 0,
          "stability": 78,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name with nth() disambiguation",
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
          "value": "page.getByRole('combobox', { name: '全部', exact: true })",
          "score": 0,
          "stability": 66,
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
      "description": "下拉选择器，用于筛选工作台状态（如全部、运行中、已停止等）",
      "section": "顶部筛选栏",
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
      "index": 19,
      "name": "类型筛选",
      "tag": "div",
      "text": "全部",
      "type": "",
      "role": "combobox",
      "id": "",
      "className": "uui-select uui-select-default uui-select-variant-surface uui-select-single uui-select-show-arrow",
      "placeholder": "",
      "action": "selectOption",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.uui-select').nth(1)",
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
        "page.locator('div.uui-select').nth(1)",
        "page.getByRole('combobox', { name: '全部', exact: true }).nth(1)",
        "div.uui-select",
        "page.getByRole('combobox', { name: '全部', exact: true })",
        "page.getByText('全部', { exact: true }).nth(1)",
        "page.getByText('全部', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.uui-select').nth(1)",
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
          "value": "page.getByText('全部', { exact: true }).nth(1)",
          "score": 64,
          "stability": 56,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text with nth() disambiguation",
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
          "matchCount": 9,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 9,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('全部', { exact: true })",
          "score": 9,
          "stability": 44,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "visible text",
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
          "value": "page.getByRole('combobox', { name: '全部', exact: true }).nth(1)",
          "score": 0,
          "stability": 78,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name with nth() disambiguation",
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
          "value": "page.getByRole('combobox', { name: '全部', exact: true })",
          "score": 0,
          "stability": 66,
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
      "description": "下拉选择器，用于筛选工作台类型（如全部、标准、实验等）",
      "section": "顶部筛选栏",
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
      "index": 20,
      "name": "可见性筛选",
      "tag": "div",
      "text": "全部",
      "type": "",
      "role": "combobox",
      "id": "",
      "className": "uui-select uui-select-default uui-select-variant-surface uui-select-single uui-select-show-arrow",
      "placeholder": "",
      "action": "selectOption",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.uui-select').nth(2)",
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
        "page.locator('div.uui-select').nth(2)",
        "page.getByRole('combobox', { name: '全部', exact: true }).nth(2)",
        "div.uui-select",
        "page.getByRole('combobox', { name: '全部', exact: true })",
        "page.getByText('全部', { exact: true }).nth(2)",
        "page.getByText('全部', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.uui-select').nth(2)",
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
          "value": "page.getByText('全部', { exact: true }).nth(2)",
          "score": 64,
          "stability": 56,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "visible text with nth() disambiguation",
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
          "matchCount": 9,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 9,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('全部', { exact: true })",
          "score": 9,
          "stability": 44,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 6,
          "reason": "visible text",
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
          "value": "page.getByRole('combobox', { name: '全部', exact: true }).nth(2)",
          "score": 0,
          "stability": 78,
          "isUnique": false,
          "isVisible": false,
          "isActionCompatible": false,
          "matchCount": 0,
          "reason": "role and accessible name with nth() disambiguation",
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
          "value": "page.getByRole('combobox', { name: '全部', exact: true })",
          "score": 0,
          "stability": 66,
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
      "description": "下拉选择器，用于筛选工作台可见范围（如全部、私有、共享等）",
      "section": "顶部筛选栏",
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
      "index": 21,
      "name": "排序方式",
      "tag": "div",
      "text": "按创建时间排序",
      "type": "",
      "role": "combobox",
      "id": "",
      "className": "uui-select w-[180px] time-select uui-select-default uui-select-variant-surface uui-select-single uui-select-show-arrow w-[180px] time-select",
      "placeholder": "",
      "action": "selectOption",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.locator('div.uui-select').nth(3)",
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
        "page.locator('div.uui-select').nth(3)",
        "page.getByRole('combobox', { name: '按创建时间排序', exact: true })",
        "div.uui-select",
        "page.getByText('按创建时间排序', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.locator('div.uui-select').nth(3)",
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
          "matchCount": 9,
          "reason": "framework interaction class",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 9,
            "isUnique": false,
            "isVisible": true,
            "isEnabled": true
          }
        },
        {
          "strategy": "playwright",
          "value": "page.getByText('按创建时间排序', { exact: true })",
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
          "value": "page.getByRole('combobox', { name: '按创建时间排序', exact: true })",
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
      "description": "下拉选择器，用于按创建时间、更新时间等排序工作台列表",
      "section": "顶部筛选栏",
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
      "index": 22,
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
      "description": "视图切换按钮，切换为列表展示模式",
      "section": "顶部视图控制栏",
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
      "index": 23,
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
      "description": "视图切换按钮，当前激活，切换为网格展示模式",
      "section": "顶部视图控制栏",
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
      "index": 24,
      "name": "导入",
      "tag": "div",
      "text": "导入",
      "type": "",
      "role": "button",
      "id": "",
      "className": "import-button",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "css",
        "value": "div.import-button",
        "score": 100,
        "reason": "framework interaction class",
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
        "div.import-button",
        "page.getByRole('button', { name: '导入', exact: true })",
        "page.getByText('导入', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "css",
          "value": "div.import-button",
          "score": 100,
          "stability": 92,
          "isUnique": true,
          "isVisible": true,
          "isActionCompatible": true,
          "matchCount": 1,
          "reason": "framework interaction class",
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
          "value": "page.getByRole('button', { name: '导入', exact: true })",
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
          "value": "page.getByText('导入', { exact: true })",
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
            "error": "locator.click: Timeout 1000ms exceeded.\nCall log:\n\u001b[2m  - waiting for getByText('导入', { exact: true })\u001b[22m\n\u001b[2m    - locator resolved to <span class=\"ml-[4px]\" data-v-7310cad1=\"\">导入</span>\u001b[22m\n\u001b[2m  - attempting click action (trial run)\u001b[22m\n\u001b[2m    2 × waiting for element to be visible, enabled and stable\u001b[22m\n\u001b[2m      - element is visible, enabled and stable\u001b[22m\n\u001b[2m      - scrolling into view if needed\u001b[22m\n\u001b[2m      - done scrolling\u001b[22m\n\u001b[2m      - <svg class=\"svg-icon\" data-v-aa40c182=\"\">…</svg> from <div data-v-7310cad1=\"\" class=\"flex items-center gap-1 p-1 mr-2 shrink-0\">…</div> subtree intercepts pointer events\u001b[22m\n\u001b[2m    - retrying click action (trial run)\u001b[22m\n\u001b[2m    - waiting 20ms\u001b[22m\n"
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
        "selectedScore": 100
      },
      "isUnique": true,
      "matchCount": 1,
      "framePath": [],
      "context": [],
      "description": "操作按钮，用于导入已有智能体配置",
      "section": "顶部操作栏",
      "visible": true,
      "visualConfidence": 1.0,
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
      "index": 25,
      "name": "创建",
      "tag": "button",
      "text": "创建",
      "type": "button",
      "role": "button",
      "id": "",
      "className": "uui-btn uui-btn-large-size uui-btn-default uui-btn-primary uui-btn-variant-surface w-[216px] h-[32px] w-auto px-4",
      "placeholder": "",
      "action": "click",
      "actionDescription": "点击元素",
      "recommendedLocator": {
        "strategy": "playwright",
        "value": "page.getByRole('button', { name: '创建', exact: true })",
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
        "page.getByRole('button', { name: '创建', exact: true })",
        "page.getByText('创建', { exact: true })"
      ],
      "locatorCandidates": [
        {
          "strategy": "playwright",
          "value": "page.getByRole('button', { name: '创建', exact: true })",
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
          "value": "page.getByText('创建', { exact: true })",
          "score": 27,
          "stability": 62,
          "isUnique": false,
          "isVisible": true,
          "isActionCompatible": false,
          "matchCount": 5,
          "reason": "visible text",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 5,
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
      "description": "快捷创建按钮，用于快速新建工作台/智能体",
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
      "index": 26,
      "name": "关闭模态框",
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
          "matchCount": 53,
          "reason": "CSS fallback",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 53,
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
      "description": "模态框右上角关闭按钮（X）",
      "section": "模态框",
      "visible": true,
      "visualConfidence": 0.52,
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
      "index": 27,
      "name": "关闭模态框",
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
          "matchCount": 53,
          "reason": "CSS fallback",
          "runtime": {
            "checked": true,
            "actionTrial": "skipped",
            "matchCount": 53,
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
      "description": "另一处模态框右上角关闭按钮（X），可能为嵌套或备用模态框",
      "section": "模态框",
      "visible": true,
      "visualConfidence": 0.52,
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
    "elementCount": 27,
    "testableElementCount": 27,
    "actions": {
      "click": 22,
      "fill": 1,
      "selectOption": 4
    },
    "frameElementCount": 0,
    "duplicateNameCount": 6
  },
  "artifacts": {
    "json": "D:\\code\\python\\ai-test-hub\\backend\\app\\modules\\automation\\ui_automation\\element-imports\\project_18\\4_page\\extracted-elements.json",
    "markdown": "D:\\code\\python\\ai-test-hub\\backend\\app\\modules\\automation\\ui_automation\\element-imports\\project_18\\4_page\\extracted-elements.md",
    "pageSourceSnapshot": "D:\\code\\python\\ai-test-hub\\backend\\app\\modules\\automation\\ui_automation\\element-imports\\project_18\\4_page\\page-source.html",
    "accessibilitySnapshot": "D:\\code\\python\\ai-test-hub\\backend\\app\\modules\\automation\\ui_automation\\element-imports\\project_18\\4_page\\accessibility-snapshot.json"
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
        "hiddenElementCount": 86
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
