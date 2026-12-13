# 代理使用入口

本仓库的通用约定和验证命令见 [AGENTS.md](AGENTS.md)。Codex 自动读取该标准文件，其他工具可以从本页进入。

| 任务 | 入口 |
|---|---|
| 审阅完整工程、代码变更或 README | [upy-review 执行说明](upy-review/SKILL.md) |
| 了解独立项目审阅范围、安装和验收方法 | [upy-review 使用说明](upy-review/README.md) |
| 按固件版本核查模块、类和调用参数 | [官方接口核验](upy-review/references/api.md) |
| 查询上游 MicroPython 历史评审 | [mpy-review](review/SKILL.md) |
| 项目生成、驱动规范化或应用打包 | [根目录技能导览](README.md) |

Codex 示例：`$upy-review 检查当前项目的架构、命名、注释、故障路径与 README 同步情况，仅报告问题。`
