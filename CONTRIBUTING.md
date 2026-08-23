# 贡献指南

感谢您对 FRAS 项目的关注与贡献！以下是参与本项目的一些指导信息。

## 开发环境搭建

1. **Fork 本仓库** 到您的 GitHub 账号下
2. **Clone 您的 Fork 仓库** 到本地：
   ```bash
   git clone https://github.com/<your-username>/Fras_all.git
   cd Fras_all
   ```
3. **安装依赖**：
   ```bash
   pip install -r requirements.txt
   ```
4. **配置数据库连接**：参考 README.md 中的数据库配置说明

## 代码规范

- **编码**：所有 Python 文件顶部添加 `# -*- coding: utf-8 -*-`
- **注释**：关键逻辑添加中文注释，公开类和方法添加 docstring
- **缩进**：使用 4 空格缩进，不使用 Tab
- **命名**：
  - 文件 / 目录：小写 + 下划线（snake_case），如 `i_day_dma.py`
  - 类名：大写开头 + 驼峰（PascalCase），如 `IDayDma`
  - 方法 / 变量：小写 + 下划线（snake_case），如 `open_logic`

## 提交策略

1. 从 `main` / `master` 分支创建新的功能分支：
   ```bash
   git checkout -b feature/your-feature-name
   ```
2. 完成修改后提交：
   ```bash
   git add .
   git commit -m "feat: 描述你的变更内容"
   ```
   建议使用如下提交前缀：
   - `feat:` 新功能
   - `fix:` Bug 修复
   - `docs:` 文档更新
   - `refactor:` 重构（非功能修改）
   - `perf:` 性能优化
   - `chore:` 构建/工具链相关变动

3. 推送并发起 **Pull Request**

## Pull Request 流程

1. 确保您的 PR 目标分支是项目的 `main`（或 `master`）分支
2. PR 描述中请包含：
   - **变更内容摘要**：您做了什么修改？
   - **动机/背景**：为什么需要这个修改？
   - **测试方式**：您如何验证修改的正确性？
3. 等待代码审查，根据反馈进行修改

## 新增策略的建议

1. 策略文件放置在 `strategy/` 目录下
2. 命名遵守 `<品种>_<周期>_<策略名>.py` 约定
3. 建议附带：
   - 策略逻辑说明（类 docstring 中）
   - 关键参数默认取值建议
   - 已知风险/适用行情说明（可选）

## 遇到问题？

欢迎通过 **GitHub Issues** 反馈问题。提交 Issue 时请尽量提供：

- 使用的 Python 版本和依赖包版本
- 复现步骤（配置内容、运行命令等）
- 完整的错误堆栈信息
- 期望行为与实际行为的对比

---

再次感谢您的贡献！
