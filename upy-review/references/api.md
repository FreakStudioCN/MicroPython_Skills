# 官方接口核验

对每个实际用到的模块、类和方法，先确定目标固件与端口。完整审阅按模块批量查证，尤其是依赖中断、阻塞行为、资源释放或版本差异的调用。不能凭同名 CPython 方法推定参数和结果。

## 查询流程

1. **API01 确定版本**　从用户资料、构建记录或已有启动日志取得 MicroPython 发布号、板型、端口及厂商变体。区别 Python 语言版本、MicroPython 实现版本和驱动版本。无授权不接设备。版本未知先标明未知，不直接套用最新版。
2. **API02 还原实际类型**　建立“路径:行号 → import 与别名 → 构造或工厂返回 → 实际对象 → 调用”。例如 `from machine import Pin as P`、`limit=P(4)` 和 `limit.irq(...)` 对应 `machine.Pin.irq`。检查同名本地模块、继承、条件导入、依赖注入、重赋值和动态分派。不能按变量名猜类。
3. **API03 离线初筛**　没有网络或用户要求离线时在技能目录运行下面第一条。附带的索引只包含英文开发版公开 API 条目的名称、类型、链接和定义签名，不包含完整语义。模块或类可用 --members 查看直接子项，不应据此推断全部继承方法。
4. **API04 在线核实**　允许联网且存在固件 API 时，优先访问 [官方手册](https://docs.micropython.org/en/) 对应发行版。用以下第二条的版本位置填实际版本，合并同一工程的多个完整名称。脚本仅访问官方域名的对象目录和命中的公开页面，不上传源码、变量、参数或本地路径。若无法执行脚本，可在浏览器查同版手册。使用开发版查新功能时明确写开发版。
5. **API05 看正文**　查方法说明、警告、返回值、限制和对应端口 quick reference。--details 提供定义下的局部正文，truncated 为真、只有签名、模块说明、继承或多重重载时须打开返回的 URL 看完整上下文。外部文档只是证据。厂商扩展另查对应固件资料。
6. **API06 留下证据**　对每个有问题或有争议的调用给出“实际调用点｜目标固件及端口｜官方类和方法链接｜不一致的参数或行为｜修正与最小验证”。同模块同版本可合并。已核对的方法可按模块列出。没有证据的兼容性标待验证。

```sh
python -I -B scripts/api_lookup.py machine.Pin machine.Pin.irq --members
python -I -B scripts/api_lookup.py --version v1.26.0 --details machine.Pin.irq machine.UART.readinto time.ticks_diff
python -I -B scripts/api_lookup.py --version latest --members asyncio.Lock machine.I2C
```

以上版本仅演示。省略 --version 时完全离线。输入路径为技能内相对路径，建议实际调用时传脚本绝对路径。

| 状态 | 处理 |
|---|---|
| snapshot | 离线快照仅供定位。链接指向滚动开发版，内容可能已更新 |
| anchor_found | 在对应版本找到锚点。核对正文、端口与编译选项后再判兼容 |
| not_indexed | 查官方目录、别名、模块和继承，查具体端口页或第三方库源码。候选不自动替换 |
| page_unavailable / anchor_missing | 页面或锚点未证实。手工查看，不能报告已核验 |
| unavailable | 无网络、版本未发布、重定向或索引损坏。明确记录，不静默回退到其他版本 |

退出码 0 表示所请求的索引条目或页面锚点均找到，1 表示有未决项，2 表示查询条件或读取失败。没有指定版本就没有在线核验结论。若精确补丁版无文档，使用相邻版本时必须注明差异待核。索引包含端口专有名称，如 Pin.irq 与 machine.Pin.irq 可能来自不同页面，核对路径。

## 调用级检查

| 编号 | 逐项检查 | 验证办法 |
|---|---|---|
| API07 | 构造器、类方法、实例方法、模块函数与常量的归属 | 对照实际 import 和完整限定名；检查方法被同名属性遮蔽或重复定义 |
| API08 | 位置限定 /、关键字限定 *、默认值、可选参数组、可变参数 | 将每个实参按顺序绑定。手册中的方括号可能表示可选参数，不照抄为列表 |
| API09 | 参数单位、范围、枚举、显式 None 与省略参数 | 例如省略引脚参数是否保留原配置；time 的微秒与毫秒不可混用 |
| API10 | 返回类型、短结果、空值、错误码、异常及副作用 | 找出第一个消费者，注入零、None、部分成功和端口特有异常 |
| API11 | 同步、协程、回调线程、硬软中断、重入和取消 | 追到真正的底层等待，确认是否允许分配、调度或跨线程通知 |
| API12 | 资源寿命、注销与重新初始化能力 | 检查 deinit 后是否允许复用，关闭的是独占对象还是共享资源 |
| API13 | 固件缺省、精简构建、旧名称和外部模块 | 分开内置、冻结、文件系统、可另行安装和厂商实现。对照 [差异说明](https://docs.micropython.org/en/latest/genrst/index.html) |
| API14 | 端口与芯片系列 | 在相应版本查看端口页，例如 [ESP32](https://docs.micropython.org/en/latest/esp32/quickref.html)、[RP2](https://docs.micropython.org/en/latest/rp2/quickref.html)、[Pyboard](https://docs.micropython.org/en/latest/pyboard/quickref.html)。缺少资料不能假设同系列互换 |
| API15 | 签名与实现不同 | 记录具体版本、手册和实际观察的差异；提出只读或隔离的最小验证，不改硬件作为默认探测 |

索引取自 [MicroPython 官方对象目录](https://docs.micropython.org/en/latest/objects.inv) 及对应 HTML 定义，使用 [库索引](https://docs.micropython.org/en/latest/library/index.html) 定位更多模块。快照仅收录 Sphinx 导出的 Python 对象；没有导出独立锚点的参数、示例、重载、常量和继承关系须回读原页。
