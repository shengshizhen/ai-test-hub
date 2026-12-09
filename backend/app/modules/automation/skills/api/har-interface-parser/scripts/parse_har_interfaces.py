import argparse
import base64
import json
import re
from pathlib import Path
from urllib.parse import parse_qsl, urlparse


def pairs_to_dict(items):
    result = {}
    for item in items or []:
        name = item.get("name", "")
        value = item.get("value", "")
        if not name or name.startswith(":"):
            continue
        if name in result:
            if not isinstance(result[name], list):
                result[name] = [result[name]]
            result[name].append(value)
        else:
            result[name] = value
    return result


def get_header(headers, target_name):
    target_name = target_name.lower()
    for item in headers or []:
        if item.get("name", "").lower() == target_name:
            return item.get("value")
    return None


def is_sentry_telemetry_request(request, parsed_url):
    path = (parsed_url.path or "").lower().rstrip("/")
    if not re.search(r"/api/\d+/envelope$", path):
        return False

    headers = request.get("headers") or []
    content_type = str(get_header(headers, "content-type") or "").lower()
    query_names = {name.lower() for name, _value in parse_qsl(parsed_url.query, keep_blank_values=True)}
    host = (parsed_url.netloc or "").lower()
    return (
        "sentry-envelope" in content_type
        or get_header(headers, "x-sentry-auth") is not None
        or any(name.startswith("sentry_") for name in query_names)
        or "sentry" in host
    )


def parse_cookie_header(value):
    cookies = {}
    if not value:
        return cookies
    for part in value.split(";"):
        part = part.strip()
        if not part:
            continue
        if "=" in part:
            name, cookie_value = part.split("=", 1)
        else:
            name, cookie_value = part, ""
        cookies[name.strip()] = cookie_value.strip()
    return cookies


def parse_body_from_text(text, mime_type):
    if text is None:
        return None

    mime_type = (mime_type or "").lower()
    if "json" in mime_type:
        try:
            return {"type": "json", "value": json.loads(text)}
        except json.JSONDecodeError:
            return {"type": "text", "value": text}

    if "x-www-form-urlencoded" in mime_type:
        return {
            "type": "form-urlencoded",
            "value": dict(parse_qsl(text, keep_blank_values=True)),
            "raw": text,
        }

    try:
        return {"type": "json", "value": json.loads(text)}
    except Exception:
        return {"type": "text", "value": text}


def parse_request_body(post_data):
    if not post_data:
        return None

    params = post_data.get("params") or []
    if params:
        return {
            "type": "form",
            "mimeType": post_data.get("mimeType"),
            "value": pairs_to_dict(params),
            "raw": post_data.get("text"),
        }

    parsed = parse_body_from_text(post_data.get("text"), post_data.get("mimeType"))
    if isinstance(parsed, dict):
        parsed["mimeType"] = post_data.get("mimeType")
    return parsed


def parse_response_body(content):
    if not content:
        return None

    text = content.get("text")
    if text is None:
        return None

    decoded_from_base64 = False
    if content.get("encoding") == "base64":
        try:
            text = base64.b64decode(text).decode("utf-8")
            decoded_from_base64 = True
        except Exception:
            return {
                "type": "base64",
                "mimeType": content.get("mimeType"),
                "encoding": "base64",
                "value": content.get("text"),
            }

    parsed = parse_body_from_text(text, content.get("mimeType"))
    if isinstance(parsed, dict):
        parsed["mimeType"] = content.get("mimeType")
        parsed["decoded_from_base64"] = decoded_from_base64
    return parsed


def safe_prefix(path):
    prefix = path.stem
    prefix = re.sub(r"[^A-Za-z0-9._-]+", "_", prefix)
    return prefix.strip("._-") or "har"


def fenced_json(value):
    if value is None or value == {} or value == []:
        return "_None_"
    return "```json\n" + json.dumps(value, ensure_ascii=False, indent=2) + "\n```"


def table_row(values):
    return "| " + " | ".join(str(v).replace("|", "\\|").replace("\n", " ") for v in values) + " |"


def extract_interfaces(har_path):
    with har_path.open("r", encoding="utf-8-sig") as f:
        har = json.load(f)

    interfaces = []
    for index, entry in enumerate(har.get("log", {}).get("entries", []), 1):
        request = entry.get("request", {})
        response = entry.get("response", {})
        request_headers = request.get("headers", [])
        response_headers = response.get("headers", [])
        parsed_url = urlparse(request.get("url", ""))
        if is_sentry_telemetry_request(request, parsed_url):
            continue
        authorization = get_header(request_headers, "authorization")
        cookie_header = get_header(request_headers, "cookie")
        content = response.get("content", {}) or {}

        interfaces.append(
            {
                "index": len(interfaces) + 1,
                "startedDateTime": entry.get("startedDateTime"),
                "resourceType": entry.get("_resourceType"),
                "method": request.get("method", ""),
                "url": request.get("url", ""),
                "scheme": parsed_url.scheme,
                "host": parsed_url.netloc,
                "path": parsed_url.path or "/",
                "path_with_query": (parsed_url.path or "/") + (("?" + parsed_url.query) if parsed_url.query else ""),
                "status": response.get("status"),
                "statusText": response.get("statusText"),
                "mimeType": content.get("mimeType"),
                "request": {
                    "httpVersion": request.get("httpVersion"),
                    "headers": pairs_to_dict(request_headers),
                    "headers_list": request_headers,
                    "authorization": authorization,
                    "cookie_header": cookie_header,
                    "cookies_from_cookie_header": parse_cookie_header(cookie_header),
                    "cookies_from_har": pairs_to_dict(request.get("cookies")),
                    "query_params": pairs_to_dict(request.get("queryString")),
                    "body": parse_request_body(request.get("postData")),
                    "headersSize": request.get("headersSize"),
                    "bodySize": request.get("bodySize"),
                },
                "response": {
                    "status": response.get("status"),
                    "statusText": response.get("statusText"),
                    "httpVersion": response.get("httpVersion"),
                    "headers": pairs_to_dict(response_headers),
                    "headers_list": response_headers,
                    "cookies_from_har": pairs_to_dict(response.get("cookies")),
                    "content": {
                        "size": content.get("size"),
                        "mimeType": content.get("mimeType"),
                        "encoding": content.get("encoding"),
                    },
                    "body": parse_response_body(content),
                    "headersSize": response.get("headersSize"),
                    "bodySize": response.get("bodySize"),
                },
                "timings": entry.get("timings"),
            }
        )
    return interfaces


def write_json(interfaces, output_path):
    output_path.write_text(json.dumps(interfaces, ensure_ascii=False, indent=2), encoding="utf-8")


def write_markdown(har_path, interfaces, output_path):
    authorization_count = sum(1 for item in interfaces if item["request"]["authorization"])
    cookie_count = sum(1 for item in interfaces if item["request"]["cookie_header"])

    md = [
        "# HAR Interface Parse Report",
        "",
        f"- HAR file: `{har_path}`",
        f"- Interface count: {len(interfaces)}",
        f"- Authorization present: {authorization_count}/{len(interfaces)}",
        f"- Cookie header present: {cookie_count}/{len(interfaces)}",
        "- Order: original HAR `log.entries` order",
        "",
        "## Overview",
        "",
        table_row(["Index", "Method", "Status", "Host", "Path", "Auth", "Cookie"]),
        table_row(["---", "---", "---", "---", "---", "---", "---"]),
    ]

    for item in interfaces:
        md.append(
            table_row(
                [
                    item["index"],
                    item["method"],
                    item["status"],
                    item["host"],
                    item["path_with_query"],
                    "yes" if item["request"]["authorization"] else "no",
                    "yes" if item["request"]["cookie_header"] else "no",
                ]
            )
        )

    md.extend(["", "## Details"])

    for item in interfaces:
        md.extend(
            [
                "",
                f"### {item['index']:02d}. {item['method']} {item['path_with_query']}",
                "",
                f"- Host: `{item['host']}`",
                f"- Status: `{item['status']}`",
                f"- MIME type: `{item['mimeType']}`",
                "",
                "**Request Headers and Credentials**",
                fenced_json(
                    {
                        "headers": item["request"]["headers"],
                        "authorization": item["request"]["authorization"],
                        "cookie_header": item["request"]["cookie_header"],
                        "cookies_from_cookie_header": item["request"]["cookies_from_cookie_header"],
                        "cookies_from_har": item["request"]["cookies_from_har"],
                    }
                ),
                "",
                "**Request Parameters**",
                fenced_json(
                    {
                        "query_params": item["request"]["query_params"],
                        "body": item["request"]["body"],
                    }
                ),
                "",
                "**Response Headers**",
                fenced_json(
                    {
                        "headers": item["response"]["headers"],
                        "cookies_from_har": item["response"]["cookies_from_har"],
                        "content": item["response"]["content"],
                    }
                ),
                "",
                "**Response Parameters**",
                fenced_json(item["response"]["body"]),
            ]
        )

    output_path.write_text("\n".join(md) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Parse HAR files into ordered interface JSON and Markdown.")
    parser.add_argument("har", type=Path, help="Path to the HAR file.")
    parser.add_argument("--out-dir", type=Path, default=Path.cwd(), help="Directory for JSON and Markdown outputs.")
    parser.add_argument("--prefix", help="Output filename prefix. Defaults to the HAR filename stem.")
    args = parser.parse_args()

    har_path = args.har.resolve()
    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    prefix = args.prefix or safe_prefix(har_path)
    json_out = out_dir / f"{prefix}_interfaces.json"
    md_out = out_dir / f"{prefix}_interfaces.md"

    interfaces = extract_interfaces(har_path)
    write_json(interfaces, json_out)
    write_markdown(har_path, interfaces, md_out)

    print(f"interfaces={len(interfaces)}")
    print(f"json={json_out}")
    print(f"markdown={md_out}")
    print(f"authorization_present={sum(1 for item in interfaces if item['request']['authorization'])}")
    print(f"cookie_header_present={sum(1 for item in interfaces if item['request']['cookie_header'])}")


if __name__ == "__main__":
    main()
