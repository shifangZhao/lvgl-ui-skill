---
name: lvgl-ui-skill
description: LVGL 9.x embedded UI engineering for MCU screens: constraints, design systems, page specs, widgets, layout and text measurement, font subsets and CJK encoding, touch/gesture navigation, display bandwidth and memory budgets, GUI Guider or handwritten integration, QA and troubleshooting. Use for new or refactored embedded GUIs on 2-7 inch RGB565/SPI/parallel displays, and for diagnosing garbled pixels, missing glyphs, font boxes, touch/gesture errors, slow page transitions, and LVGL memory exhaustion. Chinese docs; trigger keywords: LVGL, LCD, TFT, touchscreen, GUI Guider, lv_font_conv, font subset, SPI display, MCU UI, embedded GUI.
---

# LVGL 嵌入式 UI 工程

这套方法面向 MCU 上的 LVGL 9.x 界面，覆盖从约束梳理到验收的完整过程。默认数值来自 `small-dark-240x320` preset，换屏幕、换主题或换输入方式时先换 preset 或读适配说明，不要直接照搬。

## 适用范围

默认适用：

- 2.0 至 7.0 英寸、RGB565、SPI 或并口屏
- 触摸、按键或编码器输入
- 裸机或 RTOS
- 需要中文或其它非拉丁字符
- 界面需要长期维护和验收

需要适配的情况：

- 浅色主题、大屏、非中文、RTL：复制 preset，读 `references/06` 第 8 节和 `references/11-adapters.md`。
- 编码器/按键、文本框、RGB/并口屏、PC 模拟器、文件系统图片：读 `references/11-adapters.md`。
- SquareLine、EEZ 或手写：复用本流程和检查表，不复用 GUI Guider 节点模型。
- LVGL 8.x：核心流程可用，API 按 `references/11-adapters.md` 第 7 节改写。

不覆盖：屏幕控制器初始化、PCB/电源、云平台协议、认证。只查单个函数参数时直接查本地头文件，不要套整套流程。

## 内容分层

| 层 | 位置 | 用途 |
|---|---|---|
| 核心方法 | `SKILL.md`、`references/01`~`07`、`09`、`10` | 与硬件无关的流程和检查 |
| Preset | `templates/presets/small-dark-240x320/` | 一套具体颜色、字号、坐标、触控参数 |
| 适配 | `references/00-scope.md`、`references/08`、`references/11-adapters.md` | 选型、GUI 工具、OS、显示、输入、版本差异 |

## 基本约束

1. LVGL 只在 UI 任务里调用。中断和其它任务通过队列或事件组传递请求。
2. 界面显示真实数据。没有数据时给出占位状态，不用示例值填充。
3. 运行期文本使用 UTF-8。源码编码与 LVGL 解码不一致时，改用字节转义。
4. 布局前先估算文本尺寸。汉字约 1em，数字约 0.6em，行高约 1.32em。
5. 可点对象的热区不小于 40×40 px，相邻热区间距不小于 6 px；视觉尺寸可以更小，用 `lv_obj_set_ext_click_area` 扩热区。
6. 刷屏顺序固定：等待上一块传输完成、处理像素格式、设置窗口、启动传输、报告 flush 完成。
7. 执行器只有一个属主。界面、云端、语音和告警都投递到同一个控制队列。
8. 先算带宽和内存，再决定动画、缓冲和屏幕数量。

## 流程与门禁

| 阶段 | 产出 | 通过条件 |
|---|---|---|
| S0 约束 | 屏幕参数、颜色深度、RAM 与 Flash 预算、输入方式、语言、刷新率 | 数字写下来，不靠估计 |
| S1 信息架构 | 屏幕清单、导航图、每屏主任务、状态矩阵 | 屏数控制在 5 至 7 个，任意两屏最多一条路径 |
| S2 设计系统 | 颜色、字号、间距、圆角、阴影、状态 | 所有页面只用这套 token |
| S3 页面规格 | 每屏的区块、字段、动态文案、状态 | 能照着规格逐块实现 |
| S4 生成或手写 | `.guiguider` 工程或手写 `setup_scr_*.c` | 生成可重复，命名稳定 |
| S5 移植绑定 | 按需建屏、事件回调、数据绑定 | 界面不直接操作硬件 |
| S6 性能与稳定 | 缓冲、DMA、堆栈、刷新策略 | 帧率达标，水位有记录 |
| S7 验收 | 验收清单、故障注入记录 | 清单全过，异常状态可见 |

S2 没定完不进 S3，S3 没定完不写代码。返工大多来自跳过前两步。

## 信息架构

经验值是一个产品 5 至 7 屏。超过 7 屏先考虑合并，不要用更深的层级解决；屏数由任务复杂度和 RAM 决定，不是硬性标准。

选一个主页做枢纽，其余页面从主页进出。每屏只回答一个问题，例如当前状态、设备调节、连接情况或异常提示。

先写状态矩阵，再画正常态。每屏至少覆盖：

| 状态 | 界面表现 |
|---|---|
| 正常 | 数值加单位 |
| 无数据 | `--` 或占位说明 |
| 未同步 | 明确写出等待状态 |
| 离线 | 连接状态和重试提示 |
| 禁用 | 控件灰化，不响应操作 |

导航图用文字画出来，标清手势方向和反向手势。没有反向路径的页面不允许存在。

```
            [趋势]
               ↑
[网络] ← [主页] → [控制]
               ↓
            [环境]

告警页可从任意页面进入，解除后回主页
```

## 设计系统

设计系统分三层：基础色、语义色、组件 token。页面只引用语义层，不直接写十六进制值。组件规格里的具体值统一登记在 preset 的 `color.component`，不是页面临时 hex。

### 颜色

先定背景、卡片、分割线、主文字、次文字、强调色和告警色，再为不同数据分配辅助色。深色底适合小屏和强光环境，浅色底适合室内大屏。下面是 `small-dark-240x320` preset 的语义色，仅作参考：

| 角色 | 示例值 | 用途 |
|---|---|---|
| 背景 | `#0E1418` | 屏幕底色 |
| 卡片 | `#16202A` | 一级容器 |
| 卡片次层 | `#18222C` | 二级容器 |
| 分割线 | `#24303A` | 边框、轴线 |
| 主文字 | `#E6EEF3` | 标题、数值 |
| 次文字 | `#8FA3B0` | 单位、说明 |
| 强调 | `#1FBFA0` | 主操作、在线状态 |
| 告警 | `#FF5252` | 错误、越限 |
| 数据色 A | `#FF8A65` | 第一组数据 |
| 数据色 B | `#4FC3F7` | 第二组数据 |

正文对比度不低于 4.5:1，小字不低于 7:1。强调色每屏出现一到两次。数据色与数据含义绑定，不要随页面变化。

### 字号

按 1.2 至 1.33 的比例取 4 到 6 档。小屏常用 10、12、14、18、20、26、40。大屏按比例放大，档位数不变。

字号确定后写进 token，页面不得临时新增字号。每多一个字号，中文字库就多一份，Flash 占用按字号累加。

### 间距与圆角

以 4 px 为基础网格，常用值 4、6、8、10、14、18、24。屏幕外边距、卡片间距、卡片内边距分别定值。

圆角按元素层级区分：屏幕 0，卡片 8 至 12，按钮 6 至 8，胶囊标签取高度的一半，弹窗 12 至 16。

### 组件规格

把标题条、卡片、按钮、滑条行、图表区、弹窗的坐标和尺寸写成模板。新页面直接套模板，不再逐像素决定。

组件规格至少包含：位置、尺寸、圆角、边框、背景、文字字号与颜色、内边距、**点击热区**、状态样式。

具体坐标和组件色见 `references/02-design-system.md` 与 `templates/presets/small-dark-240x320/design-tokens.json`。换分辨率时复制 preset 目录，不要改核心文档里的示例值。

## 控件选型

| 需求 | 首选 | 不建议 |
|---|---|---|
| 只读数值 | `lv_label` | 可编辑控件 |
| 开关量 | `lv_switch` 或双态按钮 | 滑条 |
| 连续调节 | `lv_slider` | 加减按钮堆叠 |
| 只显示进度 | `lv_bar` | 滑条 |
| 环形进度 | `lv_arc` | 图片拼接 |
| 少量互斥选项 | 一排按钮加高亮 | 下拉框 |
| 多项选择 | `lv_roller` 或 `lv_dropdown` | 一排按钮 |
| 时间序列 | `lv_chart` 折线 | 手绘点阵 |
| 表格 | `lv_table` | 大量 label 拼接 |
| 长列表 | `lv_list` 加滚动 | 固定高度容器 |
| 分页 | `lv_tabview` | 多个独立屏幕 |
| 全屏翻页 | `lv_tileview` 或自管手势 | 嵌套滚动容器 |
| 弹窗确认 | `lv_msgbox` 或自绘遮罩 | 直接切屏 |
| 文本输入 | `lv_textarea` 加 `lv_keyboard` | 自绘键盘 |

控件的 API、事件和常见问题见 `references/03-widgets.md`。

## 布局

对象坐标相对父对象内容区。内容区等于对象尺寸减去内边距和边框。

三种布局方式：

| 方式 | 适用 | 代价 |
|---|---|---|
| 绝对定位 | 仪表盘、叠层、像素级对齐 | 换分辨率要重排 |
| flex | 行、列、动态数量 | 文本参与计算时不稳定 |
| grid | 等分卡片、表格式排布 | 描述数组较啰嗦 |

常见做法是页面骨架用绝对定位，卡片内部用绝对定位，数量会变的行或列用 flex，等分网格用 grid。

文本宽度估算：

```
汉字、全角字符   1.00 em
空格             0.30 em
标点             0.28 em
数字             0.60 em（数字字体）
                 0.50 em（中文字体）
拉丁字母         0.52 em
行高             1.32 em
可用宽度 = 控件宽度 - 左右内边距
```

标签高度不小于字号乘 1.32。固定宽度的数值标签用 `LV_LABEL_LONG_CLIP`，列表项用 `LV_LABEL_LONG_DOT`。

安全区按屏幕尺寸取。小屏通常四周留 8 至 12 px，顶部再留出标题条高度。可点控件必须落在安全区内。

布局算法、对齐方式和自检方法见 `references/04-layout.md`。

## 数据绑定

数据源只保留一份最新快照。长度 1 的队列配合 `xQueueOverwrite`，UI 每 50 至 100 ms 取一次。

只在值变化时写标签。整数比较后再调用 `lv_label_set_text`，避免每帧重建文本。

数值格式化用整数运算：

```c
int v = (int)(value * 10);
snprintf(buf, sizeof(buf), "%d.%d", v / 10, (v < 0 ? -v : v) % 10);
```

无效值统一显示 `--`。过期数据加“待同步”或“离线”，不要保留旧值。

图表用 `lv_chart_set_next_value` 滚动，或 `lv_chart_set_value_by_id` 定点刷新。批量写入后调用一次 `lv_chart_refresh`。

滑条的 `LV_EVENT_VALUE_CHANGED` 触发很密。回调里只更新标签和投递队列，不做耗时操作。

## 字体与编码

字库流程：

1. 收集文案。静态文案来自设计稿，动态文案来自代码里的状态词、单位、提示。
2. 按字号分组，每个字号生成一份子集。
3. 生成后解析 cmap，确认每个字都在。
4. 运行期才出现的字，用与背景同色的隐藏标签注册。
5. 上板逐屏检查。

源码编码与 LVGL 不一致时，有三种处理方式：

| 方式 | 做法 | 适用 |
|---|---|---|
| 源文件用 UTF-8 | 整个源码目录改 UTF-8 | 新工程 |
| 字符串转义 | 在字符串里写 UTF-8 字节转义 | 必须保留原编码的工程 |
| 运行期转码 | 保存原字节，调用 LVGL 前转换 | 不推荐，增加 RAM 和 CPU |

转义示例：

```c
/* 待同步 */
lv_label_set_text(lbl, "\xE5\xBE\x85\xE5\x90\x8C\xE6\xAD\xA5");
```

中文转义后面紧跟 ASCII 十六进制数字时，必须断开，否则 C 的 `\x` 会贪婪吞掉后面的字符：

```c
/* "温度1A" 不能写成 "\xE6\xB8\xA9\xE5\xBA\xA61A" */
lv_label_set_text(lbl, "\xE6\xB8\xA9\xE5\xBA\xA6""1A");
```

`scripts/cjk_to_utf8_escapes.py` 会自动插入这个断点。

隐藏标签示例：

```c
lv_obj_t *hint = lv_label_create(scr);
lv_label_set_text(hint, "已连接 未连接 在线 离线 待同步");
lv_obj_set_style_text_color(hint, lv_color_hex(0x0E1418), 0);
lv_obj_set_style_text_font(hint, &font_cjk_12, 0);
```

每种字号一个隐藏标签。标签颜色与所在容器背景一致，不能只设透明度。这是 GUI Guider 的注册手段；手写工程直接把同一份字符清单交给 `lv_font_conv`，不必建隐藏标签。

字库生成、缺字检测和转义脚本见 `references/06-fonts-i18n.md`。

## 性能

先算传输时间：

```
整帧字节 = 宽 × 高 × 每像素字节
整帧耗时 = 整帧字节 × 8 / 总线频率
理论上限帧率 = 1 / 整帧耗时
```

RGB565 的参考值：

| 分辨率 | 整帧字节 | 10 MHz | 21 MHz | 40 MHz | 80 MHz |
|---|---|---|---|---|---|
| 240×320 | 153,600 | 123 ms | 59 ms | 31 ms | 15 ms |
| 320×480 | 307,200 | 246 ms | 117 ms | 61 ms | 31 ms |
| 480×272 | 261,120 | 209 ms | 100 ms | 52 ms | 26 ms |

这是纯传输时间，不含渲染和命令开销。整帧低于 20 fps 时不要做全屏位移动画。

缓冲策略：

| 模式 | 缓冲大小 | 特点 |
|---|---|---|
| 单缓冲全屏 | 宽 × 高 × 2 | 小屏以外不现实 |
| 双缓冲全屏 | 2 × 宽 × 高 × 2 | 内存充足时使用 |
| 单缓冲分块 | 宽 × N × 2 | 会闪烁 |
| 双缓冲分块 | 2 × 宽 × N × 2 | 常用方案 |

分块行数按 RAM 和局部刷新粒度取。块太小，命令开销占比高；块太大，内存吃紧。

刷新策略：

- 只重绘变化区域，不手动整屏 invalidate。
- 标签改文本会触发重新布局。固定宽度可减少计算。
- 动画只改必要属性。移动对象比改样式便宜。
- 大面积透明度、阴影、渐变、缩放和旋转都会增加渲染时间。
- 页面切换动画控制在 150 至 250 ms。

刷屏顺序、DMA、内存和测量方法见 `references/07-performance.md`。

## 导航与手势

用 `lv_screen_load_anim` 切换页面。动画方向与手势方向一致：左滑进右页用 `MOVE_LEFT`，返回用 `MOVE_RIGHT`。

屏幕按需创建并缓存，用 `made_*` 标志记录。首次进入时创建，之后复用。转场时 `auto_del` 设为 `false`。

GUI Guider 默认生成的 `setup_ui` 是开机全建，RAM 充足时也可以直接用。两种策略二选一：按需建屏就不要再调 `setup_ui`，全建就不要再逐个调 `setup_scr_*`，否则同一屏幕会创建两次。

手势自己识别，不用 `LV_EVENT_GESTURE`。按下记起点，抬起算位移，主轴超过 30 px 才判定。判定后锁 350 ms，点击后锁 200 ms。一次触摸只产生一个手势，取走后清零。

开机动画期间锁触摸，避免动画未完成就切页。

告警页用全屏遮罩，进入时暂停普通导航，解除后统一回主页。

完整状态机和参考实现见 `references/05-navigation.md`。

## 验收

十项通用检查：

1. 冷启动 3 秒内出现主页，启动画面不闪、不残留。
2. 每屏中文完整，无方框、无裁字、无溢出。
3. 每屏只有一个反向手势，连续滑动不会连跳两页。
4. 断网、断传感器、无数据时显示明确的占位状态。
5. 控件高亮与实际状态一致。
6. 告警触发后 1 秒内进入告警页并执行联动，解除后回主页。
7. 连续操作 10 分钟，堆栈水位和 LVGL 内存不持续下降。
8. 断电重启后时间、记录和设备状态符合预期。
9. 整屏切换没有明显撕裂、闪烁和颜色错位。
10. 所有界面元素都能在规格表里找到出处。

完整清单见 `references/10-qa-checklist.md`。

## 故障索引

| 现象 | 首要怀疑 | 详见 |
|---|---|---|
| 花屏、撕裂、命令混进像素 | 传输未完成就设窗口 | 09 章 A1 |
| 颜色错乱、红蓝互换 | RGB565 字节序 | 09 章 A2 |
| 显示上电残留画面 | 屏幕未显式加载 | 09 章 A3 |
| 中文全是方框 | 编码不是 UTF-8 | 09 章 B1 |
| 个别字是方框 | 字库子集缺字 | 09 章 B2 |
| 文字被裁 | 标签高度不足 | 09 章 B3 |
| 控件重叠、越界 | 没有做几何自检 | 09 章 B4 |
| 滑动误触发点击 | 手势后没有点击锁 | 09 章 C2 |
| 一次滑动连跳两页 | 手势未取走或未加锁 | 09 章 C3 |
| 切页卡顿 | 全屏动画加慢总线 | 09 章 D1 |
| 运行一段时间死机 | 堆或任务栈不足 | 09 章 E1、E2 |
| 图表不刷新 | 未 refresh 或点数为 0 | 09 章 F1 |

完整表见 `references/09-troubleshooting.md`。

## 文件地图

```
SKILL.md                         主流程与门禁
references/00-scope.md           适用范围、preset 与适配决策
references/01-principles.md      设计原则与取舍
references/02-design-system.md   颜色、字号、间距、状态、密度、热区
references/03-widgets.md         控件手册（LVGL 9.x）
references/04-layout.md          坐标系、flex 与 grid、文本测量、审计算法
references/05-navigation.md      屏幕生命周期、手势状态机、转场
references/06-fonts-i18n.md      字库流水线、编码、缺字检测、多语言/RTL
references/07-performance.md     刷屏、DMA、内存、帧率、测量
references/08-gui-guider.md      GUI Guider 节点模型与生成流程
references/09-troubleshooting.md 现象、根因、修法
references/10-qa-checklist.md    验收清单（通用 + 示例产品）
references/11-adapters.md        裸机、SPI/RGB、编码器、主题、模拟器、8.x
scripts/audit_layout.py          布局几何自检（含 padding 与热区）
scripts/font_coverage.py         字库覆盖检查
scripts/cjk_to_utf8_escapes.py   源码中文转 UTF-8 转义（含 hex 断点）
scripts/ui_budget.py             显示带宽与缓冲预算
templates/presets/small-dark-240x320/design-tokens.json  预设 token（三层）
templates/presets/small-dark-240x320/page-spec.example.json 页面规格样例
templates/screen-skeleton-freertos.c FreeRTOS 按需建屏与数据绑定骨架
tests/                            脚本测试与 fixture
```

## 脚本与测试

四个脚本零第三方依赖，Python 3.9+ 可运行：

```bash
python scripts/audit_layout.py project.guiguider --safe 10,40,230,300
python scripts/audit_layout.py project.guiguider --check-touch
python scripts/font_coverage.py ui/generated/guider_fonts --text "已连接在线离线"
python scripts/cjk_to_utf8_escapes.py user/src/app.c --check
python scripts/ui_budget.py --width 240 --height 320 --spi 21000000 --lines 20
python -m unittest discover -s tests
```

脚本有问题时先跑测试；测试覆盖 CJK 转义断点、padding 越界、缺字检测和预算计算。

## 版本差异

- 本手册按 LVGL **9.2.1** 头文件核对；9.0 和 9.1 大部分适用。
- `lv_msgbox`、`lv_chart`、`lv_display_set_buffers` 的部分函数在小版本间有调整，使用前查本地头文件。
- 9.2 的 `lv_label` 没有 `lv_span_create` / `lv_label_set_text_span`；那是 8.x 接口。
- LVGL 8.x 的主要差异、显示/输入/主题/文件系统适配见 `references/11-adapters.md` 第 7 节。
- GUI Guider 的节点 JSON 结构随版本变化，升级后需要重新验证生成流程。
