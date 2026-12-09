"""回归数据运行时上下文。

Runner 不直接访问数据库，只消费 ``RegressionDataContext``。
解密后的 robot_key / robot_token 仅存在于该上下文与局部变量中，
绝不落库、绝不写入 debug_result、绝不打日志。
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class RegressionDataContext:
    id: int
    environment_id: int
    environment_name: str
    data_type: str
    verification_method: str
    project_id: int = 0
    file_format: str = ""
    agent: str = ""
    workflow_name: str = ""
    username: str = ""
    robot_id: str = ""
    flow_uuid: str = ""
    tenant_name: str = ""
    questions: list = field(default_factory=list)
    expected_answers: list = field(default_factory=list)
    robot_key: str = ""
    robot_token: str = ""
