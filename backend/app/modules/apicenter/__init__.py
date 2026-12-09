"""接口中心模块：把接口平台的全部能力迁移到 AI 测试中心。

自包含、不复用 TeamCycle 项目体系，维护自己的 Project 实体。路由挂载在
``/api/apicenter``，所有资源按 project_id 隔离。
"""
from app.modules.apicenter.router import router

__all__ = ["router"]
