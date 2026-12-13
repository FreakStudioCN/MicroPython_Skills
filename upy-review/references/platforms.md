# MicroPythonOS、机器人与视觉目标

仅对对应平台检查。普通 MicroPython 固件跳过。版本敏感的 API 以项目实际绑定为准。

## App、LVGL 和包

- **mpos-dev**　先核对目标仓库、系统版本、App 层修改范围、实际 API 索引及源码。逐个核查 lv、mpos 和可选原生模块，模拟器存在不能替代真机能力。新布局为 internal_filesystem/apps/<fullname>/ 下 MANIFEST.JSON、icon_64x64.png、assets/<入口>.py。旧 META-INF 和 res 路径根据原项目兼容策略评估。Activity/Service 的 classname、entrypoint、intent_filters 与源码逐一对应。
- **mpos-plan-app**　从工程记录还原当前阶段、每个应用的输入、版本、依赖、工件与下一步。核对 plan_state.json 与 activity_log.jsonl 是否由工具维护，恢复后不能用过期结果推进。预览构建使用隔离副本时产物不得误写主工程。
- **mpos-analyze-app**　需求映射到页面、导航、输入事件、异步服务、存储、网络权限和硬件能力。确认必选、可选与降级路径，分清桌面替代行为和真机要求。
- **mpos-prepare-deps**　区分系统内置、应用内模块与外部依赖，查异步替代检索、来源、版本、许可、拒绝原因和测试计划。检查应用依赖在 assets 下、缓存按 fullname 隔离，正式包不引用临时路径。同步依赖须评估适配成本。
- **mpos-gen-app**　核对 App-only 边界和 API 证据，检查首次展示、暂停、恢复、退出及重复进入时的任务、回调、屏幕、音频和计时器释放。慢 I/O 不得卡住 UI。核对图片路径、尺寸、解码能力、内存与加载失败回退。
- **mpos-test-app**　验证真实入口、交互和退出重入，分别记录静态检查、桌面、Web、模拟和真机证据。截图必须属于当前版本和目标页。验证空白屏、资源加载失败、焦点、输入和权限拒绝。
- **mpos-package-app**　核对 fullname 与目录、publisher 非空、version 数字段、入口及图标。MPK 为 ZIP，按该契约首个 local header 为 fullname/ 目录，所有成员归属唯一顶层目录。核对重复路径、越界、遗漏资源、调试残留与文件摘要。
- **mpos-deploy-app**　区分 desktop、Web preview、device-copy 与 mpk-install。核对目标、版本和结果，复制源码不能证明安装包可用。记录授权、重启与启动证据。
- **mpos-publish-app**　核对 publisher、版本比较、发布修订、<fullname>_rN.mpk、大小、SHA-256、索引、描述、图标、截图、硬件标签与归属说明。逐个 App 验收，准备好发布不代表已上传。

### 对应 LVGL 9 绑定的常见错误

1. 检查 import lvgl as lv、screen_active、button、image 与实际绑定。类型桩的 *_t 别名不是运行时枚举。布局应适配屏幕尺寸、输入方式和语言。
2. 使用目标枚举如 lv.EVENT.VALUE_CHANGED。核对 add_event_cb 的回调、事件和用户数据，回调接收 event，兼作普通调用时处理缺省参数。核实事件目标而非误取当前容器。检查事件重入和销毁后迟到事件。
3. 核对 lv.obj.FLAG、add_flag/remove_flag、remove_state 与浮动布局。style_t 先 init，再设值，部件和状态选择器传给 add_style。确认颜色、透明度枚举真实存在，持有必要资源引用。
4. 核对 label 默认文字、换行和长度，msgbox 初始化顺序，buttonmatrix 映射中的换行元素与末尾空字符串。查异步事件、键盘焦点、图片解码、快照内存和释放时机。

## 浏览器编排与发布证据

- **mpos-dev-web**　检查协议版本、状态机、能力声明、错误码、路径作用域、权限、会话及 artifact_manifest。浏览器、runner 和设备能力分别验证。
- **mpos-plan-app-web**　批量和 final_artifacts_only 模式仍需按 App 对应最新截图、MPK、上传指引，未完成项标 partial。不能仅因产物隐藏而跳过测试。
- **mpos-analyze-app-web**　结构化输入中的应用清单、目标硬件、受限能力、用户确认与需求结果逐项对应。缺失能力应有降级或待确认记录。
- **mpos-prepare-deps-web**　检查每个依赖的来源、权限、隔离路径、缓存、目标、兼容与风险。不能将 runner 上的依赖当成已进入 App。
- **mpos-gen-app-web**　逐项核对生成计划、文件清单、API 检查、视觉资源来源、再分发依据、署名和 SHA-256。检查资源落在 assets/images 下，运行路径与封包一致。
- **mpos-test-app-web**　分开标明浏览器限制、外部素材获取失败及真实 App 渲染失败。检查 M: 路径、损坏图、空白画面及回退。发布证据使用 PNG、JPEG 或 WebP，BMP 只作原始记录。
- **mpos-package-app-web**　重新核对实际 MPK 内的图片、摘要、署名与生成记录；源码改动后须重新打包并比对修订，不能沿用旧包。
- **mpos-deploy-app-web**　核实预览和设备操作模式、权限、路径与真实运行结果。Web 无法验证的摄像头、音频或网络功能列为待真机验证。
- **mpos-publish-app-web**　核对逐应用 publish_result 或 upystore_upload_manifest、可下载文件、截图和上传说明。缺任一必要产物时不得宣称整批发布就绪。

## 专用目标

- **mpos-robot-app**　仅针对默认机器人配置，核对六路直接 PWM、50 Hz、左右关节映射及可选摄像头的引脚冲突。保留显示、触摸、IMU、电源、USB、Flash、PSRAM、启动与串口资源。候选、当前、最近可用配置分离，保存不触发硬件。检查受保护模板、动作取消、音频收发互斥、Wi-Fi 直连语音服务、fastb64 能力探测以及日志与工件脱敏。
- **upy-maixpy-export-plugin**　区分 MaixPy、MaixCAM Pro 和主 MCU 的运行环境。核对 API 索引、视觉任务支持级别、模型、字体、输入尺寸、相机方向、坐标、帧协议和缺少资源时的说明。阶段 A 单独导出视觉项目，不能把主控接收代码、firmware 或项目清单写入视为其产物。确认 next_phase 为空，未运行校验或缺少必要参考时标明限制，不虚构端侧识别结果。
