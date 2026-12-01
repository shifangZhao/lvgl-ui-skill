# 适配：OS、显示、输入、工具与版本

核心流程不变，换环境只换这一层的接线方式。代码按 LVGL 9.2 头文件核对，移植时以本地版本为准。

## 1. 裸机主循环

没有 RTOS 时，仍然要保持“一个 UI 上下文”：

- 所有 LVGL 调用都在主循环里。
- 中断只填快照、置标志，不调用 LVGL。
- 主循环不长时间阻塞；`lv_timer_handler` 每 5ms 左右调用一次。
- 没有 systick 回调时，每 1ms 调 `lv_tick_inc(1)`，或用 `lv_tick_set_cb` 绑定现有毫秒计数。

生产者和消费者用双缓冲交换，避免读到半更新数据：

```c
static sensor_snap_t g_buf[2];
static volatile uint8_t g_idx;
static volatile uint8_t g_ready;

/* 中断或低优先级采样任务 */
void sensor_produce(const sensor_snap_t *next)
{
    uint8_t back = g_idx ^ 1;
    g_buf[back] = *next;
    __disable_irq();          /* 换成项目的临界区原语 */
    g_idx = back;
    g_ready = 1;
    __enable_irq();
}

/* 主循环 */
int main(void)
{
    lv_init();
    lv_port_disp_init();
    lv_port_indev_init();

    for (;;) {
        lv_timer_handler();

        if (g_ready) {
            sensor_snap_t snap;
            uint8_t idx;
            __disable_irq();
            idx = g_idx;
            snap = g_buf[idx];
            g_ready = 0;
            __enable_irq();
            ui_update(&snap);     /* 只改变化的标签 */
        }

        delay_ms(5);
    }
}
```

要点：

- `__disable_irq` / `__enable_irq` 是示意，换成 CMSIS、HAL 或项目自己的临界区。
- 快照结构体不要含指针；跨上下文传指针容易悬空。
- 主循环里不要 `delay_ms(100)`；界面会明显卡顿。
- 裸机也可以用长度 1 的环形缓冲，不必依赖 FreeRTOS 队列。

## 2. 显示接口

### 2.1 SPI 小屏（分块刷新）

```c
static uint8_t buf1[UI_W * 20 * 2];
static uint8_t buf2[UI_W * 20 * 2];

lv_display_t *disp = lv_display_create(UI_W, UI_H);
lv_display_set_color_format(disp, LV_COLOR_FORMAT_RGB565);
lv_display_set_flush_cb(disp, flush_cb);
lv_display_set_buffers(disp, buf1, buf2, sizeof(buf1),
                       LV_DISPLAY_RENDER_MODE_PARTIAL);
```

`flush_cb` 只做三件事：设窗口、启动传输、在传输真正完成时报告。

```c
static void flush_cb(lv_display_t *disp, const lv_area_t *area, uint8_t *px_map)
{
    panel_set_window(area->x1, area->y1, area->x2, area->y2);
    spi_send_dma(px_map, lv_area_get_size(area) * 2);
    /* 不要在 DMA 还在跑时调用 flush_ready */
}

/* DMA 完成中断 */
void spi_dma_done_isr(void)
{
    lv_display_flush_ready(g_disp);
}
```

要点：

- 双缓冲分块时，可以在 `flush_cb` 里立即 `flush_ready`，让 CPU 渲染下一块；但前提是你的驱动确实在下一块开始前等待上一块传输完成。单缓冲必须等传输完成再报告。
- 字节序按屏幕控制器要求处理。LVGL 输出 RGB565 的字节顺序由 `LV_COLOR_16_SWAP` 或绘制缓冲区格式决定，不要同时在驱动里再交换一次。
- 分块行数按 RAM 和局部刷新粒度取；块太小命令开销高，块太大挤占堆。
- 颜色格式、字节序、窗口坐标三者任意一个错，都会表现为花屏或偏色。

### 2.2 RGB/并口屏（全帧缓冲）

```c
lv_display_set_buffers(disp, fb1, fb2, UI_W * UI_H * 2,
                       LV_DISPLAY_RENDER_MODE_DIRECT);
```

要点：

- `DIRECT` / `FULL` 模式下，缓冲区至少是一整帧。头文件对大小有明确要求，传小了会断言或越界。
- 有 TE 信号时，在 TE 有效沿切换缓冲区，避免撕裂。没有 TE 时只能用双缓冲 + 控制器同步，或接受轻微撕裂。
- 全帧缓冲吃 RAM：240×320×2 = 150KB，320×480×2 = 300KB。放外部 PSRAM 时确认带宽和 cache 一致性。
- 有 DMA2D/GPU 时按厂商端口开启，不要假设 LVGL 自动使用。
- 旋转、镜像在显示控制器或 LVGL 显示层做一次，不要两边都做。

## 3. 输入

### 3.1 触摸

```c
lv_indev_t *indev = lv_indev_create();
lv_indev_set_type(indev, LV_INDEV_TYPE_POINTER);
lv_indev_set_read_cb(indev, touch_read);

static void touch_read(lv_indev_t *indev, lv_indev_data_t *data)
{
    static int16_t last_x, last_y;
    if (touch_pressed()) {
        data->point.x = touch_x();
        data->point.y = touch_y();
        last_x = data->point.x;
        last_y = data->point.y;
        data->state = LV_INDEV_STATE_PRESSED;
    } else {
        data->point.x = last_x;
        data->point.y = last_y;
        data->state = LV_INDEV_STATE_RELEASED;
    }
}
```

要点：

- `read_cb` 不阻塞，不要在里面对 I2C 触摸芯片做长等待；用缓存的最新坐标。
- 坐标要按旋转和镜像变换到 LVGL 坐标系。
- 触摸采样率低时，`LV_EVENT_GESTURE` 不稳定；手势状态机见 `05`。

### 3.2 编码器与按键

```c
lv_group_t *g = lv_group_create();
lv_group_add_obj(g, btn_ok);
lv_group_add_obj(g, slider);
lv_group_set_wrap(g, true);

lv_indev_t *enc = lv_indev_create();
lv_indev_set_type(enc, LV_INDEV_TYPE_ENCODER);
lv_indev_set_read_cb(enc, encoder_read);
lv_indev_set_group(enc, g);
lv_group_focus_obj(btn_ok);
```

要点：

- 编码器 `read_cb` 填 `data->enc_diff` 和按键状态；按键键盘填 `data->key`。
- 编辑态用 `lv_group_set_editing(g, true/false)` 切换；否则旋转只移动焦点。
- 焦点样式必须明显：`LV_STATE_FOCUSED` 下改边框或背景，不能只改 1~2 级明度。
- 页面切换时移除旧页对象或使用独立 group，避免焦点指向已删除对象。
- 纯按键设备可以不用编码器，但仍建议用 group 管理焦点。

### 3.3 文本输入

```c
lv_obj_t *ta = lv_textarea_create(scr);
lv_textarea_set_one_line(ta, true);
lv_textarea_set_placeholder_text(ta, "SSID");

lv_obj_t *kb = lv_keyboard_create(scr);
lv_keyboard_set_textarea(kb, ta);
lv_keyboard_set_mode(kb, LV_KEYBOARD_MODE_TEXT_LOWER);
```

`LV_EVENT_READY` 取文本并隐藏键盘，`LV_EVENT_CANCEL` 直接隐藏。密码用 `lv_textarea_set_password_mode(ta, true)`。

## 4. GUI 工具

核心流程和验收清单与工具无关，节点模型和生成代码要按工具适配。

| 工具 | 复用 | 注意 |
|---|---|---|
| GUI Guider | `08` 的节点模型、脚本 | 生成的 `setup_ui` 默认全建；按需建屏要改初始化 |
| SquareLine Studio | 设计系统、页面规格、验收 | 导出结构不同，不要套 `guider_ui` 命名 |
| EEZ Studio | 设计系统、事件模型 | 以导出代码为准，先生成一屏验证 |
| 手写 | 全部 | 用 `screen-skeleton-freertos.c` 起步，按需建屏 |

换工具时，先做一屏“静态 + 一个事件 + 一次切页”的纵向验证，再批量迁移。不要一次迁移全部页面。

## 5. 主题、多语言与 RTL

### 5.1 主题

```c
lv_theme_t *th = lv_theme_default_init(disp,
                                       lv_palette_main(LV_PALETTE_TEAL),
                                       lv_palette_main(LV_PALETTE_RED),
                                       true, &font_cjk_14);
lv_display_set_theme(disp, th);
```

要点：

- 主题只提供默认样式。页面里显式设过的颜色/字号优先级更高。
- 切换明暗主题后，检查所有显式 hex；它们不会自动反转。
- 自定义 token 和主题是两套东西：主题管控件默认值，token 管产品视觉。不要只改主题就以为换了设计系统。

### 5.2 多语言

- 文案表按语言保存 UTF-8 字符串；切换语言后遍历页面重设文本。
- 每个语言、每个字号都要过 `font_coverage.py`。
- 语言切换后重新跑布局检查，德语/俄语通常更长。
- 不要在代码里用 `#ifdef` 复制整套页面；用文案表和同一套布局。

### 5.3 RTL

```c
lv_obj_set_style_base_dir(obj, LV_BASE_DIR_RTL, 0);
```

需要 `LV_USE_BIDI 1`；阿拉伯/波斯字符整形另开 `LV_USE_ARABIC_PERSIAN_CHARS 1`。图标、返回方向、滑动手势都要镜像。

## 6. 模拟器、文件系统与图片

### 6.1 PC 模拟器

```c
lv_init();
lv_display_t *disp = lv_sdl_window_create(UI_W, UI_H);
lv_sdl_mouse_create();
lv_sdl_keyboard_create();
```

需要 `LV_USE_SDL 1`。模拟器配置尽量与目标一致：颜色深度、字体、`LV_MEM_SIZE`、刷新周期。模拟器流畅不代表目标屏流畅，最终以目标板带宽和 RAM 为准。

### 6.2 文件系统与图片

```c
lv_fs_stdio_init();                       /* 需要 LV_USE_FS_STDIO 和盘符 */
lv_image_set_src(img, "A:/images/bg.bin");
```

要点：

- 文件系统路径用 LVGL 盘符，不是操作系统绝对路径；盘符在 `lv_conf.h` 里配置。
- 图片优先用 LVGL 图像转换器生成 `lv_image_dsc_t`，直接放 Flash，避免运行期解码。
- 大图、多图要算解码缓存和 PSRAM 带宽；不要只看 Flash 占用。
- 文件系统读失败时要能显示占位图，不能让界面卡死。

## 7. LVGL 配置与 8.x 差异

### 7.1 常用配置

| 宏 | 建议 | 说明 |
|---|---|---|
| `LV_COLOR_DEPTH` | 16 | RGB565 屏 |
| `LV_MEM_SIZE` | 先 32KB，按实测加 | 控件、样式、文本、图表 |
| `LV_USE_STDLIB_MALLOC` | 内置或 libc，二选一 | 混用会重复占堆 |
| `LV_USE_OS` | 裸机 `LV_OS_NONE`，FreeRTOS `LV_OS_FREERTOS` | 仍需自己保证 UI 调用串行 |
| `LV_USE_LOG` | 开发开，量产关 | 日志本身影响帧率 |
| `LV_USE_PERF_MONITOR` | 调试开 | 看 CPU 和帧率 |
| `LV_USE_MEM_MONITOR` | 调试开 | 看堆和碎片 |
| `LV_USE_OBSERVER` | 用 subject 时开 | 9.x 默认开 |
| `LV_USE_BIDI` | 需要 RTL 时开 | 配合 base_dir |
| `LV_USE_FS_STDIO` | 需要文件图片时开 | 配盘符 |
| `LV_USE_SDL` | 仅模拟器 | 目标工程关掉 |

### 7.2 LVGL 8.x 主要差异

| 8.x | 9.x |
|---|---|
| `lv_scr_act()` | `lv_screen_active()` |
| `lv_scr_load()` | `lv_screen_load()` |
| `lv_img` / `lv_img_set_src` | `lv_image` / `lv_image_set_src` |
| `lv_btn` | `lv_button` |
| `lv_disp_drv_t` + `lv_disp_draw_buf_t` | `lv_display_set_buffers` |
| `lv_disp_flush_ready` | `lv_display_flush_ready` |
| `lv_indev_drv_t` 注册 | `lv_indev_create` + `lv_indev_set_read_cb` |
| `lv_span_*` + `lv_label_set_text_span` | 9.2 的 label 没有 span 接口 |

8.x 项目要么整体留在 8.x，要么先做一屏迁移验证。不要在同一工程里混用两套 API。
