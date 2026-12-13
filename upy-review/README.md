# upy-review · MicroPython 工程审阅

给出一个 MicroPython 项目目录、一段代码、一份补丁或 README，就能开始审阅。适用于手写的单文件脚本、传感器库、联网应用和多任务控制系统。无需固定目录、项目清单、网络服务或开发板。

## 在 Codex 使用

将整个 `upy-review` 目录放入个人的 `~/.agents/skills/` 或目标项目的 `.agents/skills/`。保留 [SKILL.md](SKILL.md)、[界面描述](agents/openai.yaml)、references 和 scripts。更新时用新版完整目录替换旧安装，避免残留过时文件。Claude Code 可放入 `~/.claude/skills/`。

```text
$upy-review 审阅当前工程。先检查启动到异常退出的路径，再检查文件划分、接口和 README。
$upy-review 只看这次修改。传感器由同步改为异步后，有没有漏改的调用和示例？
$upy-review 检查 main.py 的限位读取，给出最坏响应时间和需要实测的部分。
$upy-review 审阅并修复这个库，保留现有公开接口，同步 README 和回归测试。
```

默认只读。审阅时不运行设备入口、不操作外设。明确要求修复时，先记录可复现条件，再修改、复查和报告剩余风险。

## 审什么

| 维度 | 关键问题 | 检查表 |
|---|---|---|
| 架构和文件 | 入口是否承载了所有业务？模块依赖有无环路和隐藏副作用？ | [结构](references/project.md) |
| 命名和注释 | 文件名、导入、单位、注解、注释与实现是否一致？ | [结构](references/project.md) |
| 类、函数和协议 | 谁拥有资源？参数、返回、失败和清理的契约是否成立？ | [模块](references/library.md) |
| 应用行为 | 启动、状态变化、降级、恢复和停止各有什么可观察结果？ | [系统](references/product.md) |
| 中断和控制 | 会漏掉哪个事件？从输入变化到输出停止需要多久？ | [实时性](references/realtime.md) |
| 调度和资源 | 哪些调用会阻塞？能否处理计时回绕、低内存和重复运行？ | [运行时](references/verification.md) |
| 测试 | 哪个断言能捕获故障？哪些结论只能由台架数据证实？ | [验证](references/verification.md) |
| README | 新用户照着做能否复现？公开行为变化是否都已记录？ | [文档](references/project.md) |

## 一条有效的发现

假设需求要求保留每次到位事件。示例中的 `stage.py:Stage.update` 每隔 5 ms 读取一次开关，且没有其他捕获路径。如果开关仅在第 1–2 ms 有效，两次读取都看不到变化，下一批输出仍可能提交。应核实最短信号宽度与最大采样间隔，必要时锁存边沿，同时保留启动电平检查。回归时注入上述事件，断言没有追加批次。这个反例证明了条件风险，实际停机时间还需测量。

详见 [判断案例](references/cases.md) 和 [报告格式](references/workflow.md)。没有发现问题时仍列已核对内容和证据缺口。

## 可选的本地检查

在本目录用主机 Python 3.9 及以上执行。仅使用标准库。第一条将目标路径替换为实际目录或文件，第二条运行本工具自身的测试。

```sh
python -I -B scripts/inventory.py "<目标路径>"
python -I -B -m unittest discover -s tests -v
```

索引以 JSON 输出定义、导入、硬件与调度调用、文档示例和链接线索。逐项回读原文，尤其注意动态导入、不同固件差异、未解析文件与仅单文件可见的情况。没有主机 Python 时可直接按检查表审阅。
