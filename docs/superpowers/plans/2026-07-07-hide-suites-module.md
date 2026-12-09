# 闅愯棌娴嬭瘯濂椾欢妯″潡 鈥?瀹炴柦璁″垝

> **For agentic workers:** 鏈彉鏇存瀬灏忥紝鐩存帴鍦ㄤ富浼氳瘽鎵ц鍗冲彲銆?
**Goal:** 灏嗗墠绔?娴嬭瘯濂椾欢"妯″潡浠庝晶杈规爮鍜岃矾鐢变腑娉ㄩ噴鎺夛紝淇濈暀浠ｇ爜渚夸簬鍚庣画鎭㈠

**Architecture:** 绾墠绔鍥惧眰鍙樻洿锛屽彧淇敼 Sidebar.jsx 鐨?NAV_GROUPS 閰嶇疆鍜?App.jsx 鐨勮矾鐢卞０鏄?
**Tech Stack:** React.js (JSX)

---

### Task 1: 娉ㄩ噴 Sidebar.jsx 瀵艰埅椤?
**Files:**
- Modify: `frontend/src/components/Sidebar.jsx:59`

- [x] **Step 1: 娉ㄩ噴娴嬭瘯濂椾欢瀵艰埅椤?*

鍦?`NAV_GROUPS` 鐨?绯荤粺璁剧疆"鍒嗙粍涓紝灏?suites 鏉＄洰娉ㄩ噴鎺夛細

```js
// 淇敼鍓嶏細
// { key: "suites", label: "娴嬭瘯濂椾欢", to: "/suites", needsProject: true },
```

- [x] **Step 2: 纭淇敼姝ｇ‘**

```bash
grep -n "suites" frontend/src/components/Sidebar.jsx
```

Expected: 璇ヨ宸茶娉ㄩ噴锛堜互 `//` 寮€澶达級

- [x] **Step 3: 鎻愪氦**

```bash
git add frontend/src/components/Sidebar.jsx
git commit -m "chore: hide test suites nav item in sidebar

Comment out the suites entry in NAV_GROUPS to hide it from the
sidebar navigation. Code is preserved for future restoration.

Change: hide-suites-module
Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 2: 娉ㄩ噴 App.jsx 璺敱

**Files:**
- Modify: `frontend/src/App.jsx` (瀵煎叆 + 璺敱涓ゅ)

- [x] **Step 1: 娉ㄩ噴 SuitesPage 瀵煎叆鍜岃矾鐢?*

```js
// 娉ㄩ噴瀵煎叆锛堢害绗?8 琛岋級锛?// import SuitesPage from "./pages/SuitesPage.jsx";

// 娉ㄩ噴璺敱锛堢害绗?52 琛岋級锛?// <Route path="/suites" element={<ProtectedRoute><RequireProject><SuitesPage /></RequireProject></ProtectedRoute>} />
```

娉ㄦ剰锛氬彧娉ㄩ噴杩欎袱澶勶紝鍏朵粬浠ｇ爜涓嶅彉銆?
- [x] **Step 2: 鎻愪氦**

```bash
git add frontend/src/App.jsx
git commit -m "chore: hide test suites route

Comment out the /suites route and SuitesPage import in App.jsx.
The route is no longer accessible from the browser. Code is
preserved for future restoration.

Change: hide-suites-module
Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 3: 楠岃瘉

- [x] **Step 1: 鍚姩鍓嶇纭渚ц竟鏍忓凡闅愯棌**

```bash
# 纭繚 Vite 閲嶅惎锛堢儹鏇存柊浼氳嚜鍔ㄦ帰娴嬫枃浠跺彉鏇达級
# 鍦ㄦ祻瑙堝櫒纭锛?# 1. 渚ц竟鏍?绯荤粺璁剧疆"鍒嗙粍涓嬫棤"娴嬭瘯濂椾欢"
# 2. 鐩存帴璁块棶 http://localhost:5173/suites 鈫?绌虹櫧椤垫垨 404
```
