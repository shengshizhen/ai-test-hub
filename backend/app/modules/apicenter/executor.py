"""HTTP 执行引擎。

职责（对齐接口平台的核心语义）：
- ``{{ var }}`` 变量替换：URL / query / header / body / form。
- 登录令牌提取：按环境 login_config 在需要时执行登录接口，从响应 JSON 取
  ``token_path`` 的值写入变量 ``token_var``（带租约）。
- 断言：默认按 HTTP 状态码 < 400；显式断言支持 status / body.<jsonpath> /
  header.<name> / duration，操作符 eq/neq/contains/gt/gte/lt/lte/exists/in。
- 数据驱动：步骤绑定 dataset 时，按行展开执行。
- 提取：步骤 ``extract`` 把响应字段写入作用域，供后续步骤引用。
"""
from __future__ import annotations

import json
import random
import re
import string
import time
from typing import Any

import httpx

_VAR_RE = re.compile(r"\{\{\s*([\w.\-]+)\s*\}\}")
_KNOWN_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}


def json_get(obj: Any, path: str) -> Any:
    """极简 JSON 路径解析：支持 ``a.b.c`` 与 ``a[0].b``。"""
    if obj is None or not path:
        return None
    cur: Any = obj
    token = re.findall(r"([^.\[\]]+)|\[(\d+)\]", path)
    for name, idx in token:
        if name:
            if not isinstance(cur, dict) or name not in cur:
                return None
            cur = cur[name]
        elif idx != "":
            if not isinstance(cur, list) or int(idx) >= len(cur):
                return None
            cur = cur[int(idx)]
    return cur


def _cap_body(body: Any, limit: int = 50000) -> Any:
    """截断超大响应体，避免单条记录撑爆 MySQL 行/连接包（曾出现 260MB+ 响应导致连接损坏）。"""
    if isinstance(body, str):
        if len(body) <= limit:
            return body
        return body[:limit] + f"...(truncated, total {len(body)} chars)"
    if isinstance(body, (dict, list)):
        try:
            s = json.dumps(body, ensure_ascii=False)
        except Exception:
            s = str(body)
        if len(s) <= limit:
            return body
        return s[:limit] + f"...(truncated, total {len(s)} chars)"
    return body


def _substitute_scalar(value: str, scope: dict) -> str:
    def repl(m: re.Match) -> str:
        key = m.group(1)
        if key in scope:
            v = scope[key]
            return json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
        return m.group(0)

    return _VAR_RE.sub(repl, value)


def substitute(value: Any, scope: dict) -> Any:
    """递归替换 JSON 结构中的 ``{{ var }}``。

    字符串整体等于 ``{{ var }}`` 时替换为变量原始类型（数字/布尔/对象），
    否则做字符串内替换，从而同时支持 ``"/u/{{id}}"`` 与 ``{"id": {{id}}}``。
    """
    if isinstance(value, str):
        if _VAR_RE.fullmatch(value):
            key = _VAR_RE.fullmatch(value).group(1)  # type: ignore[union-attr]
            return scope.get(key, value)
        return _substitute_scalar(value, scope)
    if isinstance(value, dict):
        return {k: substitute(v, scope) for k, v in value.items()}
    if isinstance(value, list):
        return [substitute(v, scope) for v in value]
    return value


def _to_str(v: Any) -> str:
    if isinstance(v, str):
        return v
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    if v is None:
        return ""
    return str(v)


def _coerce_typed(v: Any, type_name: Any) -> Any:
    """按接口声明类型转换值（对齐原平台 coerceToType）。"""
    if v is None:
        return v
    t = str(type_name or "").lower()
    if t in ("integer", "int", "int32", "int64", "long"):
        try:
            return int(str(v).strip())
        except (TypeError, ValueError):
            return v
    if t in ("number", "float", "double", "decimal"):
        try:
            return float(str(v).strip())
        except (TypeError, ValueError):
            return v
    if t in ("boolean", "bool"):
        s = str(v).strip().lower()
        if s in ("true", "1", "yes", "y"):
            return True
        if s in ("false", "0", "no", "n"):
            return False
        return v
    # 声明为 string 时不强制转换：源契约的 string 声明并不可靠（如 agent_type 实为 int32），
    # 把数字转成字符串反而会让服务端 JSON 反序列化失败。
    return v


def _coerce_body(body: Any, params: list) -> Any:
    """按接口声明类型纠正 body 中的值类型（原平台 coerceToType 的等价物）。

    变量集里的值都是字符串，直接注入 JSON body 会让 Go 服务端报
    ``cannot unmarshal string into int64``。这里对已声明为数值的字段做转换；
    未声明但形如 ``*_id`` / ``id`` 的纯数字字符串也转成整数。
    """
    if not isinstance(body, dict):
        return body
    types = {
        p.get("name"): p.get("type")
        for p in params
        if isinstance(p, dict) and p.get("in") in ("body", "bodyForm")
    }
    out: dict = {}
    for k, v in body.items():
        t = types.get(k)
        if t:
            out[k] = _coerce_typed(v, t)
            continue
        out[k] = v
    return out


def _seed_builtins(scope: dict) -> None:
    """注入原平台内置变量（一次运行内冻结）。

    对齐 ``resolver.go``：timestamp / timestamp_ms / run_id /
    unique8 / random.*；`environment` 由 ``_build_scope`` 按环境名注入。
    """
    now = time.time()
    suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=8))
    builtins = {
        "timestamp": int(now),
        "timestamp_ms": int(now * 1000),
        "run_id": f"{int(now * 1_000_000_000)}-{suffix}",
        "unique8": suffix,
        "random.skill_name": f"skill-{suffix}",
        "random.uuid": f"uuid-{suffix}",
        "random.int": 1,
        "random.email": f"qa-{suffix}@example.com",
    }
    for k, v in builtins.items():
        scope.setdefault(k, v)


class RunContext:
    def __init__(self, base_url: str, scope: dict, login_config: dict | None, timeout_ms: int = 30000):
        self.base_url = (base_url or "").rstrip("/")
        self.scope = dict(scope)
        _seed_builtins(self.scope)
        self.login_config = login_config or {}
        self.timeout = timeout_ms / 1000.0
        # follow_redirects：对齐原平台（Go http.Client 默认跟随 301/302）
        self.client = httpx.AsyncClient(timeout=self.timeout, verify=False, follow_redirects=True)
        self._token_ok = False

    async def close(self):
        await self.client.aclose()

    async def ensure_login(self):
        cfg = self.login_config
        if not cfg.get("enabled"):
            return
        if self._token_ok:
            return
        path = _substitute_scalar(cfg.get("path", ""), self.scope) or ""
        method = (cfg.get("method") or "POST").upper()
        body = substitute(cfg.get("body") or {}, self.scope)
        url = self.base_url + path
        try:
            resp = await self.client.request(method, url, json=body if body else None)
            try:
                data = resp.json()
            except Exception:
                data = {}
            token = json_get(data, cfg.get("token_path", "")) if cfg.get("token_path") else None
            var = cfg.get("token_var") or "login_token"
            if token is not None:
                self.scope[var] = token
                self._token_ok = True
        except Exception as exc:  # 登录失败不阻断，交由步骤断言暴露
            self.scope[cfg.get("token_var") or "login_token"] = ""
            self._token_ok = True
            return f"login_failed:{exc}"


def _build_request(operation: Any, overrides: dict, scope: dict, base_url: str, login_cfg: dict):
    """构建请求，语义对齐原平台 ``engine.buildRequest``。

    原平台规则（关键）：
    1. ``values = step.Args``，按接口 ``params[].in`` 分发到 path/query/body/header/form；
       ``in: path`` 用 ``{name}`` 原地替换；
    2. **接口未声明的 args 兜底作为 query 参数**（legacy 规则）；
    3. 步骤显式桶（query/header/body/form）覆盖 args 推导值。
    """
    method = (operation.method or "GET").upper()
    if method not in _KNOWN_METHODS:
        method = "GET"

    raw_path = _substitute_scalar(operation.raw_path or "/", scope)
    params = operation.params or []
    args = substitute(overrides.get("args") or {}, scope)
    if not isinstance(args, dict):
        args = {}

    query: dict[str, Any] = {}
    header: dict[str, Any] = dict(operation.header or {})
    form: dict[str, Any] = dict(operation.form or {})
    body: Any = None
    path = raw_path

    # 1) 接口声明的 query 参数默认值（example），保留原有行为
    for p in params:
        name = p.get("name")
        if p.get("in") == "query" and name and name not in query and p.get("example") is not None:
            query[name] = p.get("example")

    # 2) 按声明位置分发步骤 args
    declared: set[str] = set()
    for p in params:
        name = p.get("name")
        loc = p.get("in")
        if not name or name not in args:
            continue
        val = _coerce_typed(args[name], p.get("type"))
        declared.add(name)
        if loc == "path":
            path = path.replace("{" + name + "}", _to_str(val))
        elif loc == "query":
            query[name] = val
        elif loc in ("body", "bodyForm"):
            if not isinstance(body, dict):
                body = {}
            body[name] = val
        elif loc == "header":
            header[name] = _to_str(val)
        elif loc in ("form", "formData"):
            form[name] = val
        else:
            # 位置未知的参数按 query 处理，避免静默丢弃
            query[name] = val

    # 3) 未声明的 args 兜底进 query（对齐原平台 legacy 规则）
    for k, v in args.items():
        if k in declared or k in query:
            continue
        query[k] = v

    # 4) 步骤显式桶覆盖
    if overrides.get("query"):
        query = {**query, **overrides["query"]}
    if overrides.get("header"):
        header = {**header, **overrides["header"]}
    if overrides.get("form"):
        form = {**form, **overrides["form"]}
    ob = overrides.get("body")
    if ob is not None:
        if isinstance(body, dict) and isinstance(ob, dict):
            body = {**body, **ob}
        else:
            body = ob

    query = substitute(query, scope)
    query = {k: (v if isinstance(v, (str, int, float, bool)) or v is None else _to_str(v))
             for k, v in query.items()}
    header = substitute(header, scope)
    body = substitute(body, scope) if body is not None else None
    body = _coerce_body(body, params)
    form = substitute(form, scope)
    # HTTP 头必须是 str/bytes（变量可能被还原成 int/bool）
    header = {k: _to_str(v) for k, v in header.items()}

    # 鉴权头注入（对齐原平台 bearer 语义）：
    # 1) 环境 login_config 配置了登录接口并写回 token_var（如 login_token）→ 优先使用；
    # 2) 否则 operation 标记为需要鉴权（auth 非空且非 none）时，从作用域取 token / atp_token。
    low_headers = {k.lower() for k in header}
    auth = (operation.auth or "").strip()
    if "authorization" not in low_headers:
        tok = None
        if login_cfg.get("enabled"):
            var = login_cfg.get("token_var") or "login_token"
            tok = scope.get(var)
        if not tok and auth and auth != "none":
            tok = scope.get("token") or scope.get("atp_token")
        if tok:
            ah = str(tok).strip()
            if not ah.lower().startswith("bearer "):
                ah = "Bearer " + ah
            header["Authorization"] = ah

    # api_key 策略：X-API-Key（原平台 resolver.go AuthAPIKey）
    if auth == "api_key" and "x-api-key" not in {k.lower() for k in header}:
        key = scope.get("atp_api_key") or scope.get("api_key")
        if key:
            header["X-API-Key"] = _to_str(key)

    # openapi_caller 策略：X-Robot-Id / X-Username / X-Usecode
    if auth == "openapi_caller":
        rid = scope.get("atp_robot_id")
        if rid is not None and "x-robot-id" not in {k.lower() for k in header}:
            header["X-Robot-Id"] = _to_str(rid)
            if scope.get("atp_username") is not None:
                header["X-Username"] = _to_str(scope["atp_username"])
            if scope.get("atp_usercode") is not None:
                header["X-Usecode"] = _to_str(scope["atp_usercode"])

    url = base_url + path
    req: dict[str, Any] = {"method": method, "url": url, "query": query, "headers": header}
    if form:
        req["form"] = form
    elif body is not None:
        req["json"] = body
    return req, query, header, body, form


# 断言操作符别名：兼容原接口平台（Go）导出的命名
_OP_ALIASES = {
    "equals": "eq", "==": "eq", "=": "eq", "equal": "eq",
    "not_equals": "neq", "ne": "neq", "!=": "neq", "not_equal": "neq",
    "match": "matches", "regex": "matches", "matches": "matches",
    "count_gte": "count_gte", "count_ge": "count_gte",
    "count_gt": "count_gt", "count_g": "count_gt",
    "contains": "contains", "in": "in",
    "gt": "gt", "gte": "gte", "ge": "gte", "lt": "lt", "lte": "lte", "le": "lte",
    "exists": "exists", "eq": "eq", "neq": "neq",
}


def _norm_target(target: str) -> str:
    """原平台用 ``$.code`` 形式表达 body 路径，统一转为本引擎的 ``body.code``。

    - ``$.code`` / ``$.data.id`` -> ``body.code`` / ``body.data.id``
    - ``status`` / ``duration`` / ``header.x`` 保持不变
    """
    if not target:
        return "body"
    if target.startswith("$."):
        return "body." + target[2:]
    if target == "$":
        return "body"
    return target


def _eval_assertion(target: str, op: str, expect: Any, resp_status: int, resp_json: Any,
                    resp_headers: dict, duration_ms: int) -> tuple[bool, Any, str]:
    target = _norm_target(target)
    op = _OP_ALIASES.get(op, op)

    if target == "status":
        actual = resp_status
    elif target == "duration":
        actual = duration_ms
    elif target.startswith("header."):
        name = target[len("header."):].lower()
        actual = resp_headers.get(name)
    elif target.startswith("body."):
        actual = json_get(resp_json, target[len("body."):])
    else:
        actual = None

    ok = True
    detail = ""
    try:
        if op == "exists":
            ok = actual is not None
        elif op == "eq":
            ok = _coerce(actual) == _coerce(expect)
        elif op == "neq":
            ok = _coerce(actual) != _coerce(expect)
        elif op == "contains":
            ok = str(expect) in str(actual) if actual is not None else False
        elif op == "in":
            ok = actual in (expect or [])
        elif op == "matches":
            ok = bool(re.search(str(expect), str(actual))) if actual is not None else False
        elif op in ("count_gte", "count_gt"):
            n = len(actual) if isinstance(actual, (list, dict, str)) else 0
            e = _num(expect)
            if e is None:
                ok = False
            elif op == "count_gte":
                ok = n >= e
            else:
                ok = n > e
        elif op in ("gt", "gte", "lt", "lte"):
            a, e = _num(actual), _num(expect)
            if a is None or e is None:
                ok = False
            elif op == "gt":
                ok = a > e
            elif op == "gte":
                ok = a >= e
            elif op == "lt":
                ok = a < e
            else:
                ok = a <= e
        else:
            ok = False
            detail = f"未知操作符 {op}"
    except Exception as exc:  # noqa: BLE001
        ok = False
        detail = str(exc)
    return ok, actual, detail


def _coerce(v: Any) -> Any:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, str):
        try:
            return int(v)
        except ValueError:
            try:
                return float(v)
            except ValueError:
                return v
    return v


def _num(v: Any) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


async def execute_one(ctx: RunContext, operation: Any, overrides: dict, name: str,
                      assertions: list[dict] | None = None, extract: list[dict] | None = None,
                      auth_override: str = "") -> dict:
    """执行单个接口，返回步骤结果字典。"""
    t0 = time.monotonic()
    step: dict[str, Any] = {
        "name": name or operation.summary or f"{operation.method} {operation.raw_path}",
        "operation_id": operation.id,
        "status": "passed",
        "request": {},
        "response": {},
        "duration_ms": 0,
        "error": "",
        "assertions_result": [],
        "extracted": {},
    }
    try:
        if ctx.login_config.get("enabled"):
            await ctx.ensure_login()
        req, query, header, body, form = _build_request(
            operation, overrides, ctx.scope, ctx.base_url, ctx.login_config
        )
        step["request"] = {
            "method": req["method"],
            "url": req["url"],
            "query": query,
            "headers": _redact(header),
            "body": body if body is not None else (form or None),
        }
        try:
            files_upload = overrides.get("files_upload") or {}
            if files_upload:
                # 文件上传：multipart，文本字段随 data 一起发送
                resp = await ctx.client.request(req["method"], req["url"], params=query,
                                               headers=header, data=form or None, files=files_upload)
            elif form:
                resp = await ctx.client.request(req["method"], req["url"], params=query,
                                               headers=header, data=form)
            else:
                resp = await ctx.client.request(req["method"], req["url"], params=query,
                                               headers=header, json=req.get("json"))
        except httpx.HTTPError as exc:
            step["error"] = f"请求失败：{exc}"
            step["status"] = "error"
            step["duration_ms"] = int((time.monotonic() - t0) * 1000)
            return step

        duration = int((time.monotonic() - t0) * 1000)
        try:
            resp_json = resp.json()
        except Exception:
            resp_json = None
        resp_headers = {k.lower(): v for k, v in resp.headers.items()}
        body = resp_json if resp_json is not None else resp.text[:5000]
        step["response"] = {
            "status_code": resp.status_code,
            "headers": dict(resp.headers),
            "body": _cap_body(body),
            "duration_ms": duration,
        }
        step["duration_ms"] = duration

        # 断言
        assertions = assertions if assertions is not None else (overrides.get("assertions") or [])
        if not assertions:
            step["status"] = "passed" if resp.status_code < 400 else "failed"
            step["assertions_result"] = [{
                "target": "status", "op": "lt", "expect": 400,
                "actual": resp.status_code, "passed": resp.status_code < 400, "label": "默认：状态码<400",
            }]
        else:
            passed_all = True
            for a in assertions:
                ok, actual, detail = _eval_assertion(
                    a.get("target", "status"), a.get("op", "eq"), a.get("expect"),
                    resp.status_code, resp_json, resp_headers, duration,
                )
                step["assertions_result"].append({
                    "target": a.get("target"), "op": a.get("op"), "expect": a.get("expect"),
                    "actual": actual, "passed": ok, "label": a.get("label", ""), "detail": detail,
                })
                if not ok:
                    passed_all = False
            step["status"] = "passed" if passed_all else "failed"

        # 提取变量
        for ex in (extract or []):
            path = ex.get("path", "") or ""
            # 原平台提取路径写作 ``$.data.id``；json_get 需要去掉 ``$.`` 前缀，否则首 token "$" 取不到
            if path.startswith("$."):
                path = path[2:]
            elif path == "$":
                path = ""
            val = json_get(resp_json, path) if resp_json is not None else None
            step["extracted"][ex.get("name")] = val
            if ex.get("scope") != "local":
                ctx.scope[ex.get("name")] = val
            else:
                ctx.scope[ex.get("name")] = val
    except Exception as exc:  # noqa: BLE001
        step["error"] = f"执行异常：{exc}"
        step["status"] = "error"
        step["duration_ms"] = int((time.monotonic() - t0) * 1000)
    return step


def _redact(headers: dict) -> dict:
    out = {}
    for k, v in headers.items():
        if k.lower() in ("authorization", "cookie"):
            out[k] = "***"
        else:
            out[k] = v
    return out
