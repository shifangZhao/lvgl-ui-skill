# lvgl-ui-skill

面向 MCU 屏的 LVGL 9.x 嵌入式 UI 工程技能包，供 AI 编程助手加载。它把“从约束到验收”的完整流程写成可执行文档：先定屏幕、RAM、输入和语言，再定设计系统与页面规格，最后才写代码；同时提供四个零依赖 Python 工具，用来做布局几何自检、字库覆盖检查、中文转义和显示带宽预算。

默认配方是 240×320、RGB565、深色主题、中文界面，其余尺寸和场景通过 preset 与适配章节切换。

## 能做什么

- 新建 LVGL 界面：信息架构、导航图、状态矩阵、颜色/字号/间距 token、页面规格。
- 改造现有界面：统一设计系统，清理临时颜色和字号，补齐空数据、离线、禁用等状态。
- 生成或手写 UI：GUI Guider 节点工程，或直接写 `setup_scr_*.c`。
- 移植与绑定：FreeRTOS 按需建屏、数据快照、事件队列、手势切页。
- 排查问题：花屏、颜色错乱、中文方框、缺字、文字裁切、控件越界、误触、连跳页、切页卡顿、内存耗尽。
- 验收：十项通用检查、故障注入、帧率与内存水位记录。

不覆盖屏幕控制器初始化、PCB/电源、云平台协议和认证；只查单个 API 参数时直接查本地头文件，不必套整套流程。

## 适用范围

默认适用：

- 2.0 至 7.0 英寸，RGB565，SPI 或并口屏
- 触摸、按键或编码器输入
- 裸机或 RTOS
- 需要中文或其它非拉丁字符
- 界面需要长期维护和验收

需要额外适配：

- 浅色主题、大屏、非中文、RTL：复制 preset，读 `references/06-fonts-i18n.md` 第 8 节和 `references/11-adapters.md`
- 编码器/按键、文本框、RGB/并口屏、PC 模拟器、文件系统图片：读 `references/11-adapters.md`
- SquareLine、EEZ 或纯手写：复用流程和检查表，不复用 GUI Guider 节点模型
- LVGL 8.x：核心流程可用，API 按 `references/11-adapters.md` 第 7 节改写

## 安装

把整个仓库放进宿主的 skills 目录，目录名保持 `lvgl-ui-skill`（与 `SKILL.md` 的 `name` 一致）。

Qoder：

```bash
# 用户级
git clone https://github.com/shifangZhao/lvgl-ui-skill.git ~/.qoder-cn/skills/lvgl-ui-skill
# 或项目级
git clone https://github.com/shifangZhao/lvgl-ui-skill.git .qoder/skills/lvgl-ui-skill
```

Claude Code：

```bash
git clone https://github.com/shifangZhao/lvgl-ui-skill.git ~/.claude/skills/lvgl-ui-skill
```

OpenCode：

```bash
git clone https://github.com/shifangZhao/lvgl-ui-skill.git ~/.config/opencode/skills/lvgl-ui-skill
```

已有仓库时，也可以在原位置用符号链接或目录联接挂到 skills 目录，更新只需 `git pull`。Windows 下目录联接示例：

```powershell
New-Item -ItemType Junction -Path "$HOME\.claude\skills\lvgl-ui-skill" -Target "<仓库路径>"
```

## 使用

直接用自然语言描述任务，技能按关键词触发（LVGL、LCD、TFT、触摸屏、GUI Guider、字库子集、SPI 屏、MCU UI 等）。例如：

```text
用 LVGL 9 做一个 240x320 的设备面板：主页显示温度和连接状态，左滑进设置，右滑回主页，顶部告警条能进告警页。
```

```text
这块 ST7789 SPI 屏切页时花屏，偶尔红蓝互换，帮我对一遍刷屏顺序和字节序。
```

```text
检查这个 .guiguider 工程：标签有没有超出安全区，可点控件热区够不够 40x40。
```

```text
中文字库按 12/14/18 三个字号做了子集，上板后“待同步”的“待”是方框，帮我定位是缺字还是编码问题。
```

## 工作流

| 阶段 | 产出 | 通过条件 |
| --- | --- | --- |
| S0 约束 | 屏幕参数、色深、RAM/Flash 预算、输入方式、语言、刷新率 | 数字写下来，不靠估计 |
| S1 信息架构 | 屏幕清单、导航图、每屏主任务、状态矩阵 | 5 至 7 屏，任意两屏最多一条路径 |
| S2 设计系统 | 颜色、字号、间距、圆角、阴影、状态 | 所有页面只用这套 token |
| S3 页面规格 | 每屏区块、字段、动态文案、状态 | 能照着规格逐块实现 |
| S4 实现 | `.guiguider` 工程或手写 `setup_scr_*.c` | 生成可重复，命名稳定 |
| S5 移植绑定 | 按需建屏、事件回调、数据绑定 | 界面不直接操作硬件 |
| S6 性能与稳定 | 缓冲、DMA、堆栈、刷新策略 | 帧率达标，水位有记录 |
| S7 验收 | 验收清单、故障注入记录 | 清单全过，异常状态可见 |

S2 没定完不进 S3，S3 没定完不写代码。返工大多来自跳过前两步。

## 目录结构

```text
SKILL.md                          主流程、约束、门禁与故障索引
references/
  00-scope.md                     适用范围、preset 与适配决策
  01-principles.md                设计原则与取舍
  02-design-system.md             颜色、字号、间距、状态、密度、热区
  03-widgets.md                   控件手册（LVGL 9.x）
  04-layout.md                    坐标系、flex/grid、文本测量、审计算法
  05-navigation.md                屏幕生命周期、手势状态机、转场
  06-fonts-i18n.md                字库流水线、编码、缺字、多语言/RTL
  07-performance.md               刷屏、DMA、内存、帧率、测量
  08-gui-guider.md                GUI Guider 节点模型与生成流程
  09-troubleshooting.md           现象、根因、修法
  10-qa-checklist.md              验收清单
  11-adapters.md                  裸机、SPI/RGB、编码器、主题、模拟器、8.x
scripts/
  audit_layout.py                 布局几何自检
  font_coverage.py                字库覆盖检查
  cjk_to_utf8_escapes.py          中文转 UTF-8 字节转义
  ui_budget.py                    显示带宽与缓冲预算
templates/
  presets/small-dark-240x320/     三层设计 token + 页面规格样例
  screen-skeleton-freertos.c      FreeRTOS 按需建屏与数据绑定骨架
tests/                            脚本测试与 fixture
```

## 内置工具

四个脚本只用 Python 标准库，Python 3.9+ 可运行。退出码统一：`0` 通过，`1` 发现问题，`2` 参数或文件错误。

### 布局自检

检查文本溢出、行高不足、同级重叠和越界；加 `--check-touch` 再检查点击热区。坐标按父对象内容区计算，考虑 `border_width` 和 `padding`，不模拟 flex/grid 的运行时结果。

```bash
python scripts/audit_layout.py project.guiguider
python scripts/audit_layout.py project.guiguider --safe 10,40,230,300
python scripts/audit_layout.py project.guiguider --check-touch --min-target 40
python scripts/audit_layout.py project.guiguider --skip mask,bg,hot_1 --json
```

`--safe` 省略时按工程设置或 `--width/--height` 的屏幕边界检查；两者都没有则跳过越界检查。

### 字库覆盖

解析 `lv_font_*.c` 的 cmap（`FORMAT0_TINY` 与 `SPARSE_TINY`），确认给定文本在指定字号里都有字形。

```bash
python scripts/font_coverage.py ui/generated/guider_fonts --text "已连接在线离线"
python scripts/font_coverage.py ui/generated/guider_fonts --file runtime.txt --size 12
python scripts/font_coverage.py ui/generated/guider_fonts --text "待同步" --json
```

### 中文转义

把 C 窄字符串里的非 ASCII 字符转成 `\xNN`，注释和字符常量不动。中文后紧跟 ASCII 十六进制数字时自动插入 `""` 断点，避免 C 的 `\x` 贪婪吞字符。宽字符串 `L"..."`、`u"..."`、`U"..."` 和多行续行串不处理。

```bash
python scripts/cjk_to_utf8_escapes.py user/src/app.c --check
python scripts/cjk_to_utf8_escapes.py user/src/*.c --write
python scripts/cjk_to_utf8_escapes.py user/src/*.c --write --encoding gbk
```

### 带宽与缓冲预算

算整帧传输时间、理论帧率上限、分块刷新耗时和双缓冲 RAM 占用。结果是理论值，不含渲染、命令和 DMA 启动开销。

```bash
python scripts/ui_budget.py --width 240 --height 320 --spi 21000000 --lines 20
python scripts/ui_budget.py --width 320 --height 480 --bpp 16 --spi 40000000 --json
```

## Preset 与模板

`templates/presets/small-dark-240x320/` 是默认配方：

- `design-tokens.json`：三层 token（基础色 / 语义色 / 组件 token），含颜色、字号、间距、圆角、阴影、布局、触控和动效。
- `page-spec.example.json`：一屏一文件的页面规格样例，覆盖入口/出口手势、状态列表和区块定义。

换分辨率、换主题或换输入方式时复制整个 preset 目录再改，不要修改核心文档里的示例数值。

`templates/screen-skeleton-freertos.c` 是手写工程的参考骨架：屏幕按需创建并缓存，业务回调只投队列，运行期中文用 UTF-8 字节转义。模板不参与编译，按实际控件名和字体名取用。

## 测试

```bash
python -m unittest discover -s tests -v
```

测试覆盖中文转义的 hex 断点、padding 越界、缺字检测、字号解析、预算计算和 preset token 完整性。脚本改完后先跑测试，再回到实际工程验证。

## 版本与边界

- 手册按 LVGL **9.2.1** 头文件核对，9.0 和 9.1 大部分适用。
- `lv_msgbox`、`lv_chart`、`lv_display_set_buffers` 的部分函数在小版本间有调整，使用前查本地头文件。
- LVGL 8.x 的 API 差异见 `references/11-adapters.md` 第 7 节。
- GUI Guider 的节点 JSON 结构随版本变化，升级后需要重新验证生成流程。
- 带宽和帧率是理论上限，实际值要用示波器、`lv_timer_handler` 耗时或 DMA 完成回调测量。

## 许可

MIT，见 [LICENSE](LICENSE)。
