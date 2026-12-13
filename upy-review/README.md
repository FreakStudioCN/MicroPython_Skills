# upy-review · MicroPython 工程审阅

给出一个 MicroPython 项目目录、一段代码、一份补丁或 README，就能开始审阅。适用于手写的单文件脚本、传感器库、联网应用和多任务控制系统。无需固定目录、项目清单、网络服务或开发板。

## 在 Codex 使用

将整个 `upy-review` 目录放入个人的 `~/.agents/skills/` 或目标项目的 `.agents/skills/`。保留 [SKILL.md](SKILL.md)、[界面描述](agents/openai.yaml)、references、data 和 scripts。更新时用新版完整目录替换旧安装，避免残留过时文件。Claude Code 可放入 `~/.claude/skills/`。

```text
$upy-review 审阅当前工程。先检查启动到异常退出的路径，再检查文件划分、接口和 README。
$upy-review 只看这次修改。传感器由同步改为异步后，有没有漏改的调用和示例？
$upy-review 检查 main.py 的限位读取，给出最坏响应时间和需要实测的部分。
$upy-review 审阅并修复这个库，保留现有公开接口，同步 README 和回归测试。
$upy-review 目标是 ESP32-S3，MicroPython v1.26.0。按模块核对所有固件 API，列出实参、官方方法链接与版本差异。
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

## 逐项使用 400 条规则

14 组各自独立编号。完整工程逐项判断适用性，纯计算脚本无须执行接线检查。只有明确采用严格格式时才将相应模板条款作为硬性约束。

| 编号 | 逐条检查内容 |
|---|---|
| [AR01–48](references/architecture.md) | 入口、分层、板型、配置、日志、构建 |
| [CQ01–50](references/code-quality.md) | 文件、命名、类、函数、参数、异常、注解与注释 |
| [API01–15](references/api.md) | 固件版本、限定名称、调用签名与官方语义 |
| [HW01–36、IRQ01–07](references/hardware.md) | 板卡、电气、通信、计数、定时、回调 |
| [RT01–12](references/realtime.md) | 事件采集、方向联锁、剩余输出和实测证据 |
| [AS01–40](references/concurrency.md) | 调度、异步、取消、互斥和并发恢复 |
| [NET01–14、LIB01–20、PORT01–08](references/modules.md) | 网络通信、标准库、端口实现与扩展 |
| [PF01–35](references/performance.md) | 基准、瓶颈、算法、原生代码与硬件加速 |
| [MM01–40](references/memory.md) | RAM、Flash、缓冲、碎片、GC 与资源寿命 |
| [QA01–30](references/testing.md) | 主机模拟、设备证据、边界与故障注入 |
| [PK01–45](references/examples-packaging.md) | 用例、README、安装路径与包元数据 |

### 清单与官方文档

从技能目录调用 [清单工具](scripts/checklist.py) 查看全部规则或按组筛选。它输出待检查的标准，不会对项目自动打分。[接口查询工具](scripts/api_lookup.py) 可批量查模块、类、方法、常量及子项。

```sh
python -I -B scripts/checklist.py
python -I -B scripts/checklist.py CQ PK RT09 --json
python -I -B scripts/api_lookup.py machine.Pin machine.Pin.irq --members
python -I -B scripts/api_lookup.py --version v1.26.0 --details machine.Pin.irq machine.UART.readinto
```

离线 [API 索引](data/api.tsv) 是 2026-12-14 读取的开发版快照，含 1,596 个公开对象，见 [来源与许可](data/NOTICE.txt)。指定 --version 后才在线查询，按实际版本填写。官方 [英文入口](https://docs.micropython.org/en/) 指向开发版。缺少精确版本时不会静默改查新版。厂商扩展、可选模块与端口行为仍须结合真实固件确认。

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
