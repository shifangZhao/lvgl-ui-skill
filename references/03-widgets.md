# 控件手册（LVGL 9.x）

按“对象树 → 样式 → 控件分类 → 组合模式”组织。每个控件给出适用场景、关键 API、事件和至少一个坑。API 以 9.2 为准，8.x 的差异单独标注。

## 1. 对象树与生命周期

LVGL 的界面是一棵树。屏幕是根，容器是枝，控件是叶。

```c
lv_obj_t *scr = lv_obj_create(NULL);        /* NULL 表示创建屏幕 */
lv_obj_t *card = lv_obj_create(scr);        /* 普通容器 */
lv_obj_t *label = lv_label_create(card);    /* 标签 */
```

规则：

- 父对象删除时，所有子对象一起删除。不要手动删子对象再删父对象。
- 控件指针在删除后立即失效。保存指针的变量要同步置空，或用一个 `made` 标志表示整屏是否还存在。
- 屏幕用 `lv_screen_load` / `lv_screen_load_anim` 切换，不要手动 `lv_obj_add_flag` 显示隐藏来模拟切屏。
- 删除屏幕用 `lv_obj_delete`，或让 `lv_screen_load_anim` 的 `auto_del` 处理。自动删除后原来的指针就是野指针。
- `lv_obj_clean(parent)` 只删子对象，保留父对象本身。
- 对象的坐标是相对父对象的，不是相对屏幕的。

## 2. 样式模型

### Part 与 State

一个控件由多个部件（part）组成，每个部件在不同状态（state）下可以有不同的样式。

| Part | 含义 | 常见控件 |
|---|---|---|
| `LV_PART_MAIN` | 主体 | 全部 |
| `LV_PART_INDICATOR` | 指示部分 | bar、slider、arc、switch |
| `LV_PART_KNOB` | 旋钮 | slider、arc、switch |
| `LV_PART_ITEMS` | 数据项 | chart、table、calendar |
| `LV_PART_SCROLLBAR` | 滚动条 | 可滚动容器 |
| `LV_PART_CURSOR` | 光标 | textarea |
| `LV_PART_SELECTED` | 选中项 | roller、dropdown、list |
| `LV_PART_TICKS` | 刻度 | scale、chart |

| State | 触发 |
|---|---|
| `LV_STATE_DEFAULT` | 默认 |
| `LV_STATE_PRESSED` | 按下 |
| `LV_STATE_CHECKED` | 选中/打开 |
| `LV_STATE_DISABLED` | 禁用 |
| `LV_STATE_FOCUSED` | 焦点 |
| `LV_STATE_EDITED` | 编辑中 |
| `LV_STATE_USER_1..4` | 自定义 |

写法：

```c
lv_obj_set_style_bg_color(obj, lv_color_hex(0x16202A), LV_PART_MAIN | LV_STATE_DEFAULT);
lv_obj_set_style_bg_color(obj, lv_color_hex(0x1FBFA0), LV_PART_MAIN | LV_STATE_CHECKED);
lv_obj_set_style_text_color(obj, lv_color_hex(0x0E1418), LV_PART_MAIN | LV_STATE_CHECKED);
```

### 局部属性与样式对象

- `lv_obj_set_style_*` 把样式挂到对象本地，简单直接，适合页面级一次性设置。
- `lv_style_t` 可以复用，适合大量相同控件。初始化一次，`lv_obj_add_style(obj, &style, selector)`。
- 不要在每帧回调里改样式。样式变化会触发重绘和重新布局。改状态用 `lv_obj_add_state` / `lv_obj_remove_state`。
- 容器默认带内边距、边框、圆角和滚动。做纯布局容器时先 `lv_obj_remove_style_all(obj)`，再按需加回。

### 常用通用属性

| 目的 | API |
|---|---|
| 位置 | `lv_obj_set_pos(obj, x, y)` |
| 尺寸 | `lv_obj_set_size(obj, w, h)` |
| 百分比尺寸 | `lv_obj_set_width(obj, lv_pct(100))` |
| 内容自适应 | `lv_obj_set_size(obj, LV_SIZE_CONTENT, LV_SIZE_CONTENT)` |
| 对齐父对象 | `lv_obj_align(obj, LV_ALIGN_CENTER, 0, 0)` |
| 相对另一对象 | `lv_obj_align_to(obj, ref, LV_ALIGN_OUT_RIGHT_MID, 6, 0)` |
| 内边距 | `lv_obj_set_style_pad_all(obj, 8, 0)` |
| 隐藏 | `lv_obj_add_flag(obj, LV_OBJ_FLAG_HIDDEN)` |
| 显示 | `lv_obj_remove_flag(obj, LV_OBJ_FLAG_HIDDEN)` |
| 可点击 | `lv_obj_add_flag(obj, LV_OBJ_FLAG_CLICKABLE)` |
| 穿透点击 | `lv_obj_remove_flag(obj, LV_OBJ_FLAG_CLICKABLE)` |
| 滚动方向 | `lv_obj_set_scroll_dir(obj, LV_DIR_VER)` |
| 滚动条 | `lv_obj_set_scrollbar_mode(obj, LV_SCROLLBAR_MODE_OFF)` |
| 置顶 | `lv_obj_move_foreground(obj)` |
| 重绘 | `lv_obj_invalidate(obj)` |

## 3. 容器

### `lv_obj` / `lv_obj_create`

用途：卡片、面板、分组、纯布局容器。

```c
lv_obj_t *card = lv_obj_create(parent);
lv_obj_remove_style_all(card);                  /* 去掉默认内边距和滚动 */
lv_obj_set_size(card, 107, 68);
lv_obj_set_pos(card, 10, 190);
lv_obj_set_style_bg_color(card, lv_color_hex(0x18222C), 0);
lv_obj_set_style_bg_opa(card, 255, 0);
lv_obj_set_style_radius(card, 10, 0);
lv_obj_set_style_border_width(card, 1, 0);
lv_obj_set_style_border_color(card, lv_color_hex(0x24303A), 0);
lv_obj_set_style_pad_all(card, 0, 0);
lv_obj_set_scrollbar_mode(card, LV_SCROLLBAR_MODE_OFF);
```

坑：

- 默认容器有 `pad_all=8` 和可滚动标志。子控件坐标从内容区算起，容易整体偏移 8px。
- 默认 `LV_OBJ_FLAG_SCROLLABLE` 会让容器在内容超出时滚动，仪表盘上通常要关掉。
- 透明容器也要设 `bg_opa=0`，否则默认主题可能给它一个背景色。

### flex 布局

适合行/列、动态数量、按钮组。

```c
lv_obj_set_layout(box, LV_LAYOUT_FLEX);
lv_obj_set_flex_flow(box, LV_FLEX_FLOW_COLUMN);
lv_obj_set_flex_align(box,
    LV_FLEX_ALIGN_START,      /* 主轴 */
    LV_FLEX_ALIGN_CENTER,     /* 交叉轴 */
    LV_FLEX_ALIGN_CENTER);    /* 轨道 */
lv_obj_set_style_pad_row(box, 6, 0);
lv_obj_set_style_pad_column(box, 6, 0);
lv_obj_set_style_flex_grow(child, 1, 0);   /* 子项占满剩余空间 */
```

坑：

- flex 下 `lv_obj_set_pos` 无效，位置由布局决定。
- 主轴方向的可滚动容器需要固定高度，否则高度会随内容增长。
- 文本宽度参与 flex 计算时，`LV_SIZE_CONTENT` 可能比实际渲染宽或窄，中文尤其明显。关键位置用固定尺寸。

### grid 布局

适合仪表盘等分卡片、表格式排布。

```c
static int32_t cols[] = {LV_GRID_FR(1), LV_GRID_FR(1), LV_GRID_TEMPLATE_LAST};
static int32_t rows[] = {LV_GRID_FR(1), LV_GRID_FR(1), LV_GRID_TEMPLATE_LAST};

lv_obj_set_layout(grid, LV_LAYOUT_GRID);
lv_obj_set_grid_dsc_array(grid, cols, rows);
lv_obj_set_style_pad_column(grid, 6, 0);
lv_obj_set_style_pad_row(grid, 6, 0);

lv_obj_set_grid_cell(card, LV_GRID_ALIGN_STRETCH, 0, 1,
                           LV_GRID_ALIGN_STRETCH, 0, 1);
```

坑：

- 列描述数组必须以 `LV_GRID_TEMPLATE_LAST` 结尾。
- `LV_GRID_FR(n)` 是剩余空间比例，不是像素。
- 单元格内的控件仍然可以用绝对定位微调，但不要同时依赖 grid 和绝对坐标做主要布局。

## 4. 文本

### `lv_label`

用途：所有只读文字。

```c
lv_obj_t *lbl = lv_label_create(card);
lv_label_set_text(lbl, "26.5");
lv_obj_set_style_text_font(lbl, &lv_font_montserrat_26, 0);
lv_obj_set_style_text_color(lbl, lv_color_hex(0xFF8A65), 0);
lv_obj_set_style_text_align(lbl, LV_TEXT_ALIGN_LEFT, 0);
lv_label_set_long_mode(lbl, LV_LABEL_LONG_CLIP);
```

长文本模式：

| 模式 | 行为 | 用途 |
|---|---|---|
| `LV_LABEL_LONG_WRAP` | 自动换行，高度随内容 | 说明段落 |
| `LV_LABEL_LONG_DOT` | 末尾省略号 | 固定高度列表项 |
| `LV_LABEL_LONG_SCROLL` | 循环滚动 | 状态栏消息 |
| `LV_LABEL_LONG_SCROLL_CIRCULAR` | 环形滚动 | 跑马灯 |
| `LV_LABEL_LONG_CLIP` | 直接裁剪 | 数值、固定宽度 |

坑：

- 标签默认宽度是内容宽度。设了固定宽度但不设长文本模式，超出部分仍然按内容撑开或裁剪，行为依版本而定。固定布局一律显式设 `LV_LABEL_LONG_CLIP`。
- 高度小于 `字号 × 1.32` 会裁掉上下笔画，尤其是汉字。
- `lv_label_set_text_fmt` 支持 `%d`、`%s`、`%c`，不支持浮点（`LV_USE_FLOAT=0` 时）。
- `lv_label_set_text` 会复制文本并管理自己的缓冲区，传入局部数组后立即返回是安全的。
- `lv_label_set_text_static` 只保存指针，不复制。传给它的缓冲区必须是静态、全局或长期有效的堆内存，不能是函数内局部数组。
- 高频刷新数值时，两者都会重建文本；真正省时间的是先比较字符串或数值，值没变就不调用 set_text。

### 一段文字里混排颜色/字号

LVGL 9.2 的 `lv_label` 没有 `lv_span_create` / `lv_label_set_text_span` 接口。不要照抄 8.x 的 span 示例。

通用做法：

- 数值和单位分成两个标签，分别设色和字号。这是最稳、最省内存的方案。
- 必须在一行里混排多段样式时，用 `lv_obj` 容器 + 多个 `lv_label`，交给 flex 排列。
- 只有极少数场景（例如富文本段落）才需要自己维护样式分段，成本高，优先改设计。

如果项目必须停留在 LVGL 8.x，按 8.x 的 `lv_span` 接口写，并单独验证；不要和 9.x 代码混用。

## 5. 按钮与选择

### `lv_button`

```c
lv_obj_t *btn = lv_button_create(card);
lv_obj_set_size(btn, 80, 28);
lv_obj_set_style_radius(btn, 8, 0);
lv_obj_set_style_bg_color(btn, lv_color_hex(0x173A33), 0);
lv_obj_set_style_border_width(btn, 1, 0);
lv_obj_set_style_border_color(btn, lv_color_hex(0x1FBFA0), 0);

lv_obj_t *txt = lv_label_create(btn);
lv_label_set_text(txt, "全开");
lv_obj_center(txt);
```

事件：

```c
lv_obj_add_event_cb(btn, on_click, LV_EVENT_CLICKED, (void *)(lv_uintptr_t)2);
```

坑：

- 按钮本身不显示文字，文字是子标签。改文字要拿子标签的指针，或遍历子对象。
- 用 `user_data` 区分多个按钮，比写三个回调函数干净。
- 按下态默认由主题处理。自定义背景色后，按下态可能没有反馈，要显式设置 `LV_STATE_PRESSED`。

### `lv_switch`

```c
lv_obj_t *sw = lv_switch_create(card);
lv_obj_add_state(sw, LV_STATE_CHECKED);       /* 打开 */
bool on = lv_obj_has_state(sw, LV_STATE_CHECKED);
```

事件：`LV_EVENT_VALUE_CHANGED`。不要用 `LV_EVENT_CLICKED` 判断开关状态，用户可能用键盘或程序改状态。

### `lv_checkbox`

```c
lv_obj_t *cb = lv_checkbox_create(card);
lv_checkbox_set_text(cb, "启用上报");
```

### `lv_roller`

适合 5 项以上、只需要选一个值的场景。

```c
lv_obj_t *r = lv_roller_create(card);
lv_roller_set_options(r, "关闭\n半开\n全开", LV_ROLLER_MODE_NORMAL);
lv_roller_set_visible_row_count(r, 3);
lv_roller_set_selected(r, 1, LV_ANIM_OFF);
uint16_t idx = lv_roller_get_selected(r);
char buf[16];
lv_roller_get_selected_str(r, buf, sizeof(buf));
```

坑：选项字符串用 `\n` 分隔，不要带尾随空格。`lv_roller_set_selected` 的第三个参数是动画，批量初始化时用 `LV_ANIM_OFF`。

### `lv_dropdown`

```c
lv_obj_t *dd = lv_dropdown_create(card);
lv_dropdown_set_options(dd, "低\n中\n高");
lv_dropdown_set_selected(dd, 1);
```

坑：展开的列表是独立对象，父对象删除后列表可能残留。切换屏幕前调用 `lv_dropdown_close(dd)`。

## 6. 连续输入

### `lv_slider`

```c
lv_obj_t *s = lv_slider_create(card);
lv_obj_set_size(s, 192, 12);
lv_slider_set_range(s, 0, 100);
lv_slider_set_value(s, 60, LV_ANIM_OFF);

int v = lv_slider_get_value(s);
```

样式：

```c
lv_obj_set_style_bg_color(s, lv_color_hex(0x24303A), LV_PART_MAIN);       /* 轨道 */
lv_obj_set_style_bg_color(s, lv_color_hex(0x1FBFA0), LV_PART_INDICATOR);  /* 已填充 */
lv_obj_set_style_bg_color(s, lv_color_hex(0x1FBFA0), LV_PART_KNOB);       /* 旋钮 */
lv_obj_set_style_radius(s, 6, LV_PART_MAIN);
lv_obj_set_style_radius(s, 9, LV_PART_KNOB);
```

坑：

- `LV_EVENT_VALUE_CHANGED` 在拖动过程中每个像素都触发。回调里只做轻量工作：格式化文本、投队列。
- 不要在回调里再调用 `lv_slider_set_value`，会形成递归。
- 程序设置值也会触发 `VALUE_CHANGED`。如果回调会下发硬件命令，需要区分“用户操作”和“程序同步”，或直接避免程序设置时用同一个回调。

### `lv_arc`

```c
lv_obj_t *arc = lv_arc_create(card);
lv_arc_set_range(arc, 0, 100);
lv_arc_set_bg_angles(arc, 135, 45);
lv_arc_set_value(arc, 70);
```

坑：角度以 3 点钟方向为 0，顺时针增加。`bg_angles` 决定背景弧范围，`angles` 决定指示弧范围。

### `lv_bar`

只显示，不可操作。

```c
lv_obj_t *bar = lv_bar_create(card);
lv_bar_set_range(bar, 0, 100);
lv_bar_set_value(bar, 45, LV_ANIM_OFF);
```

坑：`lv_bar_set_value` 的第三个参数是动画时间，不是布尔值。批量刷新用 `LV_ANIM_OFF`，否则多次动画叠加会看到延迟。

## 7. 数据可视化

### `lv_chart`

```c
lv_obj_t *ch = lv_chart_create(panel);
lv_obj_set_size(ch, 160, 120);
lv_chart_set_type(ch, LV_CHART_TYPE_LINE);
lv_chart_set_point_count(ch, 24);
lv_chart_set_range(ch, LV_CHART_AXIS_PRIMARY_Y, 15, 35);
lv_chart_set_range(ch, LV_CHART_AXIS_SECONDARY_Y, 0, 100);
lv_chart_set_div_line_count(ch, 4, 6);

lv_chart_series_t *s1 = lv_chart_add_series(ch, lv_color_hex(0xFF8A65), LV_CHART_AXIS_PRIMARY_Y);
lv_chart_series_t *s2 = lv_chart_add_series(ch, lv_color_hex(0x4FC3F7), LV_CHART_AXIS_SECONDARY_Y);

lv_chart_set_next_value(ch, s1, 26);
lv_chart_set_next_value(ch, s2, 45);
```

定点刷新：

```c
lv_chart_set_value_by_id(ch, s1, i, 26);
lv_chart_set_all_value(ch, s1, LV_CHART_POINT_NONE);   /* 清空 */
lv_chart_refresh(ch);                                   /* 批量改完再刷 */
```

坑：

- `point_count` 改小会丢历史点，改大后新点是未定义值，先清空。
- 双 Y 轴时，系列必须绑定到对应轴，否则量程不对。
- 轴刻度标签在不同版本表现不一致。要求精确刻度时，用独立 label 画，关掉自带 label。
- 每加一个点都 `lv_chart_refresh` 会重绘多次。批量写入后刷新一次。

### `lv_table`

```c
lv_obj_t *t = lv_table_create(card);
lv_table_set_column_count(t, 3);
lv_table_set_row_count(t, 5);
lv_table_set_col_width(t, 0, 80);
lv_table_set_cell_value(t, 0, 0, "时间");
```

坑：表格不会自动算列宽，必须手动设。单元格文本指针由表格管理，重复设置会重新分配。

### `lv_led`

```c
lv_obj_t *led = lv_led_create(card);
lv_led_set_color(led, lv_color_hex(0x1FBFA0));
lv_led_on(led);
```

用途：在线状态点、告警指示。比用图片省 Flash。

## 8. 容器型控件

### `lv_list`

```c
lv_obj_t *list = lv_list_create(scr);
lv_obj_set_size(list, 220, 200);
lv_list_add_text(list, "设备");
lv_obj_t *b = lv_list_add_button(list, LV_SYMBOL_WIFI, "网络设置");
```

### `lv_tabview`

```c
lv_obj_t *tv = lv_tabview_create(scr);
lv_obj_t *t1 = lv_tabview_add_tab(tv, "实时");
lv_obj_t *t2 = lv_tabview_add_tab(tv, "历史");
lv_tabview_set_active(tv, 0, LV_ANIM_OFF);
```

坑：tab 内容区的坐标从内容区左上角算起，不是屏幕坐标。标签页按钮高度会占用内容空间。

### `lv_tileview`

```c
lv_obj_t *tv = lv_tileview_create(scr);
lv_obj_t *t1 = lv_tileview_add_tile(tv, 0, 0, LV_DIR_RIGHT);
lv_obj_t *t2 = lv_tileview_add_tile(tv, 1, 0, LV_DIR_LEFT | LV_DIR_RIGHT);
```

坑：tileview 自己处理滑动，和自定义手势会冲突。用了 tileview 就不要再在屏幕级识别左右滑。

## 9. 弹层与反馈

### `lv_msgbox`

```c
lv_obj_t *mbox = lv_msgbox_create(lv_screen_active());
lv_msgbox_add_title(mbox, "火灾预警");
lv_msgbox_add_text(mbox, "温度传感器触发");
lv_obj_t *btn = lv_msgbox_add_footer_button(mbox, "解除");
lv_obj_add_event_cb(btn, on_confirm, LV_EVENT_CLICKED, NULL);
```

坑：

- 9.x 的 msgbox API 与 8.x 差异较大，按钮文本获取函数在不同小版本里名字不同，以本地 `lv_msgbox.h` 为准。
- `lv_msgbox_close_async` 用于在事件回调里关闭，直接 `lv_msgbox_close` 可能在回调返回前释放对象。

### `lv_spinner`

```c
lv_obj_t *sp = lv_spinner_create(parent);
lv_spinner_set_anim_params(sp, 1000, 60);
```

只用于加载指示。不要在主界面上常驻。

## 10. 图片与绘制

### `lv_image`

```c
LV_IMAGE_DECLARE(bg_boot);
lv_obj_t *img = lv_image_create(scr);
lv_image_set_src(img, &bg_boot);
```

坑：

- 图片颜色格式必须与显示一致（RGB565）。格式不对会花屏或偏色。
- 图片尺寸不要超过屏幕。超过部分仍然占 RAM/Flash，且绘制慢。
- 缩放和旋转在软件渲染下很慢，静态图直接按目标尺寸导出。

### `lv_line`

```c
static lv_point_precise_t pts[] = {{0, 0}, {0, 80}};
lv_obj_t *line = lv_line_create(card);
lv_line_set_points(line, pts, 2);
```

坑：点数组必须是静态或全局的，LVGL 保存指针。

### `lv_canvas`

```c
static uint8_t cbuf[100 * 100 * 2];
lv_obj_t *cv = lv_canvas_create(card);
lv_canvas_set_buffer(cv, cbuf, 100, 100, LV_COLOR_FORMAT_RGB565);
lv_canvas_fill_bg(cv, lv_color_hex(0x101820), LV_OPA_COVER);
```

用途：自定义绘制、简单图表、签名板。坑：缓冲区大小必须按颜色格式算足，RGB565 是 `w*h*2`。

## 11. 组合模式

### 卡片 + 数值 + 单位

```c
static lv_obj_t *make_metric(lv_obj_t *parent, const char *title,
                             const char *value, const char *unit,
                             uint32_t color)
{
    lv_obj_t *card = lv_obj_create(parent);
    lv_obj_remove_style_all(card);
    lv_obj_set_size(card, 107, 68);
    lv_obj_set_style_bg_color(card, lv_color_hex(0x18222C), 0);
    lv_obj_set_style_bg_opa(card, 255, 0);
    lv_obj_set_style_radius(card, 10, 0);

    lv_obj_t *t = lv_label_create(card);
    lv_label_set_text(t, title);
    lv_obj_set_style_text_font(t, &font_cjk_12, 0);
    lv_obj_set_style_text_color(t, lv_color_hex(0x8FA3B0), 0);
    lv_obj_set_pos(t, 10, 7);

    lv_obj_t *v = lv_label_create(card);
    lv_label_set_text(v, value);
    lv_obj_set_style_text_font(v, &font_num_20, 0);
    lv_obj_set_style_text_color(v, lv_color_hex(color), 0);
    lv_obj_set_pos(v, 10, 30);

    lv_obj_t *u = lv_label_create(card);
    lv_label_set_text(u, unit);
    lv_obj_set_style_text_font(u, &font_cjk_12, 0);
    lv_obj_set_style_text_color(u, lv_color_hex(0x8FA3B0), 0);
    lv_obj_set_pos(u, 62, 38);
    return card;
}
```

### 三档选择按钮

```c
static void set_mode(lv_obj_t *btn[3], uint8_t mode)
{
    for (uint8_t i = 0; i < 3; i++) {
        bool on = (i == mode);
        lv_obj_set_style_bg_color(btn[i],
            lv_color_hex(on ? 0x173A33 : 0x1B2731), 0);
        lv_obj_set_style_border_color(btn[i],
            lv_color_hex(on ? 0x1FBFA0 : 0x24303A), 0);
        lv_obj_set_style_text_color(btn[i],
            lv_color_hex(on ? 0x1FBFA0 : 0x8FA3B0), 0);
    }
}
```

注意：`text_color` 是可继承属性。设在按钮上，会传给没有显式设色的子标签；如果子标签自己设过颜色，则以子标签为准。手写按钮建议直接给子标签设色，避免以后加样式时继承链被覆盖。GUI Guider 生成的按钮通常已经给子标签设了颜色，所以改按钮的 `text_color` 可能看不出变化，要改子标签。

### 11.1 文本输入与键盘

```c
lv_obj_t *ta = lv_textarea_create(scr);
lv_textarea_set_one_line(ta, true);
lv_textarea_set_placeholder_text(ta, "SSID");
lv_obj_set_size(ta, 200, 40);

lv_obj_t *kb = lv_keyboard_create(scr);
lv_keyboard_set_textarea(kb, ta);
lv_keyboard_set_mode(kb, LV_KEYBOARD_MODE_TEXT_LOWER);

lv_obj_add_event_cb(kb, on_kb_ready, LV_EVENT_READY, ta);
lv_obj_add_event_cb(kb, on_kb_cancel, LV_EVENT_CANCEL, ta);
```

要点：

- 键盘是独立对象，不是 textarea 的子对象；用 `lv_keyboard_set_textarea` 绑定。
- `LV_EVENT_READY` 里用 `lv_textarea_get_text(ta)` 取内容，再决定是否隐藏键盘。
- 密码输入用 `lv_textarea_set_password_mode(ta, true)`，不要自己用星号替换。
- 数字输入把键盘模式设为 `LV_KEYBOARD_MODE_NUMBER`，并在 textarea 上限制字符集。
- 键盘占屏幕下半部分时，textarea 要滚到可见区域，否则被挡住。

### 11.2 编码器与按键焦点

触摸之外，LVGL 用 `lv_group` 管理焦点。编码器和按键都必须绑定 group。

```c
lv_group_t *g = lv_group_create();
lv_group_add_obj(g, btn1);
lv_group_add_obj(g, btn2);
lv_group_add_obj(g, slider);

lv_indev_t *indev = lv_indev_get_next(NULL);
while (indev) {
    lv_indev_type_t t = lv_indev_get_type(indev);
    if (t == LV_INDEV_TYPE_ENCODER || t == LV_INDEV_TYPE_KEYPAD) {
        lv_indev_set_group(indev, g);
    }
    indev = lv_indev_get_next(indev);
}

lv_group_focus_obj(btn1);
```

要点：

- 只把可操作对象加进 group，装饰标签不要加。
- 编码器进入编辑态用 `lv_group_set_editing(g, true)`，退出再设回 `false`；否则旋转只会移动焦点，不会改值。
- 按键导航要保证焦点可见。自定义控件在 `LV_STATE_FOCUSED` 下必须改变边框或背景，不能只靠颜色微差。
- 页面切换时把旧页对象从 group 移除，或给每页建独立 group，避免焦点跑到已删除对象。
- 触摸和编码器可以共存，但不要同时改同一控件的值。

### 11.3 Subject / Observer

LVGL 9 自带 subject/observer，适合“数据变化自动更新控件”，可以减少手写回调。

```c
static lv_subject_t s_count;
static lv_subject_t s_level;
static lv_subject_t s_on;

lv_subject_init_int(&s_count, 0);
lv_subject_init_int(&s_level, 50);
lv_subject_init_int(&s_on, 1);

lv_label_bind_text(lbl_count, &s_count, "count: %d");
lv_slider_bind_value(slider, &s_level);
lv_obj_bind_checked(sw, &s_on);
```

要点：

- 需要 `LV_USE_OBSERVER 1`。
- subject 是 UI 层的数据快照，不是硬件寄存器。硬件数据仍然通过队列进入 UI 任务，再 `lv_subject_set_int`。
- 绑定文本的格式化能力有限，浮点和小数位仍在 UI 任务里格式化好再写入。
- 删除绑定的控件前不需要手动解绑，但不要在控件删除后继续写它的 subject。

## 12. 选型补充

| 场景 | 建议 |
|---|---|
| 只有两个状态，且需要立即生效 | `lv_switch` |
| 两个状态，但属于一组互斥选项 | 两个按钮 + 选中态 |
| 三个档位（关/半/全） | 三个按钮 + 选中态，不用滑条 |
| 连续调节且需要看到当前百分比 | 滑条 + 右侧数值标签 |
| 只需要显示百分比 | 进度条 + 数值标签 |
| 选择 5 个以上选项 | roller 或 dropdown |
| 输入 WiFi 密码 | textarea + keyboard，一次只显示一行 |
| 多页但内容相关 | tabview |
| 多页且需要手势翻页 | 自定义手势，不要叠 tileview |

## 13. 版本敏感清单

以下 API 在 9.x 小版本间有过调整，升级前先查本地头文件：

- `lv_msgbox_*` 的按钮文本获取与关闭方式
- `lv_span_*` 与 `lv_label_set_text_span`：属于 LVGL 8.x；9.2 的 label 没有这组接口
- `lv_chart_set_axis_tick` 的参数
- `lv_obj_set_style_transform_*` 的缩放单位（256 = 1x）
- `lv_image_set_src` 对 `lv_image_dsc_t` 与文件路径的支持
- `lv_display_set_buffers` 的渲染模式枚举名
