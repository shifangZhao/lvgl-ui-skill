# GUI Guider 工作流与节点模型

GUI Guider 是 NXP 的 LVGL 界面设计器。它把可视化布局保存成 `.guiguider`（JSON），再生成 C 代码。用得好可以省掉大量手写布局，用不好会在每次重新生成时丢改动。

本章按 GUI Guider 1.9.1 + LVGL 9.2 记录。

## 1. 工程结构

```
project.guiguider            工程文件，JSON，包含全部页面节点
generated/                    生成代码，每次 Generate 覆盖
├── gui_guider.c               setup_ui / ui_load_scr_animation
├── gui_guider.h               lv_ui 结构体，所有控件指针
├── setup_scr_scrXxx.c         每屏一个
├── events_init.c              生成的事件回调
├── widgets_init.c             通用控件初始化
├── guider_fonts/              按字号裁剪的字库
└── images/                    按格式转换的图片
custom/                       用户代码，Generate 不覆盖
├── custom.c
├── custom.h
└── lv_conf_ext.h
import/                       导入的原始图片
```

三条硬性约定：

- `generated/` 不手改。下次生成会被覆盖。
- `custom/` 可以放 GUI Guider 相关的钩子，但业务逻辑仍然放应用层。
- 控件指针通过 `guider_ui.scrXxx_yyy` 访问。改名会让应用层编译失败，所以命名一旦被引用就不要再改。

## 2. 节点模型

`.guiguider` 的根是一个对象，页面在 `FrontJson` 数组里。

```json
{
  "projectSettings": {
    "resolution": { "width": "240", "height": "320" }
  },
  "FrontJson": [ { "type": "scr", "name": "scrHome", "...": "..." } ]
}
```

### 2.1 通用字段

| 字段 | 含义 |
|---|---|
| `type` | `scr` / `cont` / `label` / `btn` / `slider` / `bar` / `chart` / `img` / `line` / `obj` |
| `name` | 控件名，生成后拼成 `scrXxx_name` |
| `id` | 节点 ID，屏幕 ID 用于事件跳转 |
| `left` / `top` | 相对父节点的坐标 |
| `width` / `height` | 尺寸 |
| `style` | 样式数组，按 part/state 分组 |
| `list` | 屏幕的子节点数组 |
| `child` | 容器的子节点数组 |
| `text` | 标签/按钮文字 |
| `event` | 事件配置 |
| `visible` | 是否可见 |
| `flag` | 对象标志，如 `LV_OBJ_FLAG_HIDDEN` |

屏幕用 `list`，容器用 `child`。两者不要混用。

### 2.2 样式条目

```json
{
  "part": "LV_PART_MAIN",
  "state": "LV_STATE_DEFAULT",
  "disable": false,
  "bg_color": "#16202A",
  "bg_opa": 255,
  "radius": 10,
  "border_width": 1,
  "border_color": "#24303A",
  "text_color": "#E6EEF3",
  "font": 14,
  "font_family": "SourceHanSerifSC_Regular",
  "text_align": "LV_TEXT_ALIGN_LEFT",
  "shadow_width": 6,
  "shadow_opa": 110,
  "shadow_ofs_y": 3
}
```

要点：

- `font` 是字号数字，不是字体指针。
- `font_family` 决定用哪套字体。
- 每个 part/state 组合一个条目。按钮通常有 default/pressed/checked/disabled 四条。
- `disable: true` 表示这条样式不参与生成。
- 颜色用 `#RRGGBB`，透明度 0~255。

### 2.3 事件

```json
{
  "widget": {
    "clicked": {
      "condition": [],
      "action": [
        {
          "dst": "load_screen",
          "bindCondi": "",
          "actionList": {
            "load_screen": {
              "duration": 200,
              "delay": 0,
              "scrId": "a1b2c3d4",
              "anim_type": "LV_SCR_LOAD_ANIM_FADE_ON",
              "is_clean": false,
              "is_del": false
            }
          }
        }
      ]
    }
  }
}
```

关键参数：

| 参数 | 建议 | 理由 |
|---|---|---|
| `duration` | 200 | 与手势转场一致 |
| `is_clean` | false | 清空旧屏会丢状态 |
| `is_del` | false | 删除旧屏会让缓存指针失效 |
| `anim_type` | 与手势方向一致 | 左滑用 MOVE_LEFT |

`is_clean` 和 `is_del` 都为 true 时，离开的屏幕会被清空或删除。配合“按需创建 + 缓存”策略时必须都为 false。

### 2.4 生成后的结构体

```c
typedef struct {
    lv_obj_t *scrHome;
    bool scrHome_del;
    lv_obj_t *scrHome_hv;
    lv_obj_t *scrHome_h_v;
    lv_obj_t *scrHome_l_lvl;
    /* ... */
} lv_ui;

extern lv_ui guider_ui;
```

应用层只通过 `guider_ui.scrXxx_yyy` 访问。不要自己再保存一份控件指针，重生成后容易失效。

## 3. 从设计到上板的流程

### 3.1 新建

1. GUI Guider 新建工程，分辨率 240×320，颜色深度 16。
2. 设置主题为深色，字体按设计系统选。
3. 逐屏搭建，先骨架后细节。
4. 每屏放一个隐藏标签，写入该字号下所有运行期动态文案。
5. 设置页面跳转事件，方向与手势一致。

### 3.2 生成

1. 点击 Generate。
2. 检查 `generated/guider_fonts/` 是否新增了字号文件。
3. 检查 `generated/images/` 是否新增图片。
4. 把 `generated/` 和 `custom/` 同步到工程。
5. 文件清单变化后重新生成 Keil 工程（新增 `.c` 必须加入编译）。

### 3.3 移植

```c
lv_init();
lv_port_disp_init();
lv_port_tick_init();
lv_port_indev_init();

/* 默认：按需创建，只建开机页 */
setup_scr_scrBoot(&guider_ui);
lv_screen_load(guider_ui.scrBoot);

/* 或者：RAM 充足、屏少时全建 */
/* setup_ui(&guider_ui); */
/* lv_screen_load(guider_ui.scrBoot); */
```

要点：

- 二选一，不要同时调用 `setup_ui` 和 `setup_scr_*`，否则同一屏幕会被创建两次。
- 生成代码如果提供 `ui_init()`，它通常内部调用 `setup_ui()` 并加载首个屏幕；用 `ui_init()` 就不要再手动 `setup_scr_*`。
- 按需建屏要求生成代码的样式初始化不依赖 `setup_ui`。不同 GUI Guider 版本结构不同，先看生成代码再改。
- 不要在屏幕 setup 之前访问任何 `guider_ui.scrXxx`。
- `lv_port_tick_init` 必须在 `lv_init` 之后。FreeRTOS 下用 `lv_tick_set_cb(xTaskGetTickCount)`。
- 触摸初始化放在 `lv_port_indev_init` 里。

### 3.4 绑定业务

生成的事件只做纯导航（load_screen）。涉及硬件、网络、状态机的事件，在应用层用 `lv_obj_add_event_cb` 重新挂。

```c
lv_obj_add_event_cb(guider_ui.scrCtrl_f_s, on_slider,
                    LV_EVENT_VALUE_CHANGED, (void *)(lv_uintptr_t)0);
```

坑：如果生成器里也给同一个控件配了事件，会出现一次点击触发两次逻辑。生成器事件只保留导航，业务回调一律手写。

## 4. 命名规范

```
scrXxx                屏幕
scrXxx_yyy            屏幕下的控件
scrXxx_yyy_z          复合控件的子元素（按钮文字、卡片单位）
```

约束：

- 同一屏内控件名唯一。重名会导致结构体成员重复，编译报错或指针错乱。
- 名字只用小写字母、数字、下划线。
- 语义化：`hv`（hero value）、`f_s`（fan slider）、`mq_c`（mqtt chip）。
- 被应用层引用后不再改名。必须改时，全局搜索旧名一起替换。
- 不要用 `label1`、`cont2` 这类自动名。

## 5. 字体与图片

### 5.1 字体

GUI Guider 只为界面上实际出现的字符生成字形。运行期动态文案必须用隐藏标签注册（见 `06-fonts-i18n.md`）。

生成后检查：

- 每个用到的字号都有对应文件。
- 文件大小在预算内。
- 缺字检查通过。

### 5.2 图片

- 格式选 RGB565，与显示一致。
- 尺寸按目标像素导出，不要依赖运行时缩放。
- 一张 220×220 的 RGB565 图片约 96.8KB，占 Flash 近 10%。能不用就不用。
- 背景图优先用纯色 + 渐变 + 少量装饰，而不是整张位图。
- 图片文件名会成为 C 数组名，避免中文和空格。

## 6. 规格驱动生成

页面多、反复调整时，手点 GUI Guider 容易漏改。可以把页面写成 JSON 规格，用脚本生成 `.guiguider`。

本包不附带 `gen_pages.py` / `copy_ui.py`，只附带生成前可用的 `scripts/audit_layout.py`。下面是自建生成器时的流程：

```
page-spec.json
    │  自建 gen_pages.py
    ▼
project.guiguider
    │  GUI Guider 打开检查 / Generate
    ▼
generated/*.c
    │  自建 copy_ui.py
    ▼
工程
```

生成器的做法：

1. 读一份参考工程的节点模板（每种控件一个样板）。
2. 按规格克隆模板，填 `name`、坐标、尺寸、文字、样式。
3. 用稳定的 key 生成节点 ID（如 `md5(name + seq)[:8]`），保证重复生成结果一致。
4. 写回 `FrontJson`，保留 `projectSettings`。
5. 生成前跑布局自检。

参考实现思路是“模板克隆 + 稳定 ID + 生成前自检”：每种控件留一份样板节点，按规格克隆后填坐标、尺寸、文字和样式；节点 ID 用名称加序号的哈希生成，保证重复生成结果一致；写回前先跑布局自检。

注意：

- `.guiguider` 的 JSON 结构不是公开稳定 API，升级 GUI Guider 后要重新验证。
- 生成器只写 `FrontJson`，不要动其他顶层字段。
- 生成前备份原文件。
- 生成后用 GUI Guider 打开一次，确认没有节点丢失。

## 7. 重新生成时的检查清单

每次 Generate 之后：

- [ ] `generated/` 已同步到工程，旧文件没有残留。
- [ ] 新增的 `.c` 已加入编译（Keil 工程文件清单）。
- [ ] `guider_ui` 结构体成员没有重命名。
- [ ] 应用层引用的控件名仍然存在。
- [ ] 新静态文案对应的字库已更新，缺字检查通过。
- [ ] 图片格式和尺寸正确。
- [ ] 生成事件没有和手写回调重复。
- [ ] 编译零错误零警告。
- [ ] 上板逐屏检查，布局没有偏移。

## 8. 常见问题

| 现象 | 原因 | 修法 |
|---|---|---|
| 重新生成后改动消失 | 改了 `generated/` | 逻辑移到应用层或 `custom/` |
| 编译报结构体成员重复 | 同屏控件重名 | 改名，重新生成 |
| 应用层编译报未定义 | 控件改名或删除 | 全局替换引用 |
| 新页面不显示 | 新 `.c` 没加入工程 | 重新生成工程文件 |
| 字体变大很多 | 新增了字号或大量汉字 | 收敛字号，精简文案 |
| 图片花屏 | 颜色格式不是 RGB565 | 重新导入 |
| 点击触发两次 | 生成事件 + 手写回调 | 只保留一种 |
| 切页后黑屏 | `is_del` 为 true，缓存指针失效 | 改为 false |
| 中文方框 | 动态文案没注册进字库 | 加隐藏标签 |
| 布局整体偏移 8px | 容器默认内边距 | 生成器里设 `pad_all=0` |

## 9. 版本管理建议

- 把 `.guiguider` 纳入版本控制，生成物也纳入。
- 每次重新生成单独提交，diff 里能看出哪些控件变了。
- 生成器和模板一起版本化，避免“规格没变但生成结果变了”。
- 记录 GUI Guider 版本号。换版本后先做一次全量回归。
