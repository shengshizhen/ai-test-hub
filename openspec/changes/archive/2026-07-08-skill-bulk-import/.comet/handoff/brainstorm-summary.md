# Brainstorm Summary

- Change: skill-bulk-import
- Date: 2026-07-08

## 确认的技术方案

统一导入端点 `POST /api/skills/import`（multipart/form-data），`mode` 参数区分 zip/folder：
- ZIP：解压 → 遍历子文件夹 → 校验 SKILL.md 合法性 → 复制整个文件夹到 skills_dir
- Folder：接收文件夹所有文件 → 校验 SKILL.md → 复制到 skills_dir
- 无效的跳过并记录原因

## 关键取舍与风险

- 方案 A（统一端点）vs 方案 B（分开端点）→ 选 A，减少重复
- ZIP 需要防 Zip Slip 路径穿越攻击
- 单个文件夹上传通过 `<input webkitdirectory>` 实现

## 测试策略

- 后端：pytest 测试 ZIP 上传成功/跳过/冲突/无效场景

## Spec Patch

无
