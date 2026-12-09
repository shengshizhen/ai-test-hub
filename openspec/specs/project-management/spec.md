# project-management Specification

## Purpose
TBD - created by archiving change project-management. Update Purpose after archive.
## Requirements
### Requirement: 项目容器与生命周期
系统 SHALL 允许已认证用户手动创建项目（注册时不自动建默认项目），创建者 SHALL 自动成为该项目的 owner；系统 SHALL 提供项目列表（当前用户作为 owner 或 member 的所有项目）、重命名、删除；删除项目 SHALL 硬删除并级联删除其下所有会话、配置、秘钥与成员关系。

#### Scenario: 创建项目
- **WHEN** 已登录用户提交项目名称创建项目
- **THEN** 系统创建项目，创建者自动成为 owner，项目出现在其项目列表

#### Scenario: 列出我的项目
- **WHEN** 已登录用户请求项目列表
- **THEN** 系统返回其作为 owner 或 member 的所有项目

#### Scenario: 重命名项目
- **WHEN** 项目 owner 修改项目名称
- **THEN** 系统更新项目名称，member 无权重命名（403）

#### Scenario: 删除项目级联清理
- **WHEN** 项目 owner 删除项目
- **THEN** 系统硬删除项目及其所有会话、配置、秘钥、成员关系

#### Scenario: member 不可删除项目
- **WHEN** member 尝试删除项目
- **THEN** 系统拒绝（403）

### Requirement: 项目成员与角色
系统 SHALL 以两级角色管理项目成员：owner（全权）与 member（使用资源）；owner SHALL 能按用户名添加成员；非 owner SHALL 不可管理成员。

#### Scenario: 创建者自动为 owner
- **WHEN** 用户创建项目
- **THEN** 该用户在该项目中角色为 owner

#### Scenario: owner 按用户名加成员
- **WHEN** 项目 owner 提交一个已注册用户名添加为成员
- **THEN** 该用户成为该项目 member，可访问该项目资源

#### Scenario: 添加不存在用户名被拒
- **WHEN** owner 提交一个不存在的用户名添加成员
- **THEN** 系统返回友好错误，不创建成员关系

#### Scenario: owner 移除成员
- **WHEN** owner 移除某成员
- **THEN** 该用户不再是项目成员，失去访问权

### Requirement: 项目级访问控制
系统 SHALL 对每个项目级资源 API 强制校验请求者的项目成员资格与角色；非成员请求 SHALL 被拒绝（403）且不泄露资源存在性（不区分「项目不存在」与「无权限」）；member SHALL 可使用项目资源（建会话、跑、改配置）但不可执行 owner 专属操作。

#### Scenario: 非成员访问被拒不泄露存在性
- **WHEN** 已认证用户请求其非成员资格项目的任意资源
- **THEN** 系统返回 403，不返回该项目任何数据

#### Scenario: 跨项目访问被拒
- **WHEN** 项目 A 的成员请求访问项目 B（非成员）的资源
- **THEN** 系统拒绝（403）

#### Scenario: member 使用项目资源
- **WHEN** member 在其成员资格项目内创建会话或修改配置
- **THEN** 系统允许操作，资源归属该项目

#### Scenario: 无 JWT 访问项目 API 被拒
- **WHEN** 未携带有效 JWT 请求任意项目级 API
- **THEN** 系统返回 401

