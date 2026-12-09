"""环境鉴权 Token 请求头工具。"""


def normalize_auth_token(auth_token: str) -> str:
    """空值返回空字符串；未带 Bearer 前缀时自动补全。"""
    token = (auth_token or '').strip()
    if not token:
        return ''
    if token.lower().startswith('bearer '):
        return token
    return f'Bearer {token}'


def build_authorization_header(auth_token: str) -> dict[str, str]:
    token = normalize_auth_token(auth_token)
    if not token:
        return {}
    return {'Authorization': token}
