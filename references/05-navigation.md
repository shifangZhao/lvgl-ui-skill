# 导航、手势与屏幕生命周期

导航是嵌入式界面最容易返工的部分。规则定得越早，后面加页面越省事。

## 1. 屏幕图设计

原则：

- 5~7 屏。超过 7 屏先合并。
- 一个主页做枢纽，其余页面从主页进出。
- 任意两屏之间最多一条路径。存在第二条路径时，用户会迷路，代码会出现两套返回逻辑。
- 每个页面有且只有一个反向手势，方向与进入方向相反。
- 告警/弹窗是覆盖层，不参与常规导航图。

示例：

```
              [趋势]
                 ↑ 上滑
[网络] ← 左滑 ─ [时钟] ─ 右滑 → [控制]
                 ↓ 下滑
              [环境]

环境 → 上滑 → 时钟
趋势 → 下滑 → 时钟
网络 → 右滑 → 时钟
控制 → 左滑 → 时钟
告警 → 解除 → 时钟
```

规则落地后，`ui_task` 里就是一张 switch 表，不写复杂条件。

## 2. 屏幕生命周期

### 2.1 三种策略

| 策略 | 行为 | 内存 | 切换速度 | 适用 |
|---|---|---|---|---|
| 每次重建 | 进入时创建，离开时删除 | 最低 | 慢，有可见构建 | 屏很多、内存极紧 |
| 按需创建 + 缓存 | 第一次进入时创建，之后复用 | 中 | 首次慢，之后快 | 多数产品 |
| 开机全建 | 启动时全部创建 | 最高 | 最快 | 内存充足、屏少 |

推荐“按需创建 + 缓存”。实现只需要两个东西：屏幕指针和一个 `made` 标志。

策略在 S0 阶段定死，不要两种混用。下面代码里的 `u8`/`u32` 是项目 typedef，移植时换成 `<stdint.h>` 的 `uint8_t`/`uint32_t`。

```c
static u8 made_home, made_chart, made_ctrl, made_net, made_alarm, made_clock;

static void ui_show(lv_obj_t **scr, u8 *made, void (*setup)(lv_ui *),
                    lv_screen_load_anim_t anim)
{
    if (!*made) {
        setup(&guider_ui);
        *made = 1;
        if (setup == setup_scr_scrChart) chart_setup();
        if (setup == setup_scr_scrCtrl)  ctrl_setup();
        if (setup == setup_scr_scrNet)   net_ui_update();
        if (setup == setup_scr_scrAlarm) alarm_setup();
    }
    if (lv_screen_active() == *scr) return;

    if (setup == setup_scr_scrChart) chart_reload();
    if (setup == setup_scr_scrClock) clock_refresh();

    lv_screen_load_anim(*scr, anim, 200, 0, false);
}
```

要点：

- `setup` 只调用一次。事件回调和样式绑定放在 `*_setup()` 里，也只执行一次。
- 每次进入都要刷新的数据放在 `ui_show` 的后半段，不要放进 `setup`。
- `lv_screen_load_anim` 的最后一个参数 `auto_del` 必须为 `false`，否则离开的屏幕会被删除，缓存指针失效。
- 屏幕已经处于激活状态时直接返回，避免重复加载导致动画闪烁。

### 2.2 生命周期钩子

| 时机 | 做什么 | 不做什么 |
|---|---|---|
| 首次创建 | 建控件、挂事件、设初始样式 | 读传感器、发网络请求 |
| 每次进入 | 刷新动态数据、恢复状态 | 重建控件 |
| 离开 | 关闭下拉框、停止局部动画 | 删除屏幕 |
| 告警进入 | 停普通导航、置遮罩 | 清空其他页面状态 |

### 2.3 开机立绘

按需策略只创建开机页，其余页面交给 `ui_show`：

```c
setup_scr_scrBoot(&guider_ui);        /* 只建开机页 */
lv_screen_load(guider_ui.scrBoot);

boot_at = xTaskGetTickCount() + pdMS_TO_TICKS(2000);

if (!booted) {
    if (lv_screen_active() != guider_ui.scrBoot ||
        xTaskGetTickCount() >= boot_at) {
        booted = 1;
        ui_boot_lock = 0;
        ui_show(&guider_ui.scrClock, &made_clock,
                setup_scr_scrClock, LV_SCR_LOAD_ANIM_FADE_ON);
    }
}
```

如果 GUI Guider 生成的是 `ui_init()`，它内部通常调用 `setup_ui()` 创建全部屏幕并加载首个屏幕。要么接受“开机全建”策略，要么把生成代码里的样式初始化抽出来，再逐个调用 `setup_scr_*`。不要同时调用 `ui_init()` 和 `setup_scr_*`，否则同一屏幕会被创建两次。

```c
/* 全建策略：RAM 充足、屏少时更简单 */
setup_ui(&guider_ui);
lv_screen_load(guider_ui.scrBoot);
```

坑：只调用 `setup_scr_scrBoot` 而不调用 `lv_screen_load`，屏幕显示的是上电残留画面，看起来像“立绘闪一下就没了”。立绘必须显式加载。

`ui_boot_lock` 在触摸读取里直接返回释放状态，防止动画期间误触切页。

## 3. 转场动画

| 手势 | 动画 | 说明 |
|---|---|---|
| 左滑进右页 | `LV_SCR_LOAD_ANIM_MOVE_LEFT` | 新页从右进，旧页向左出 |
| 右滑进左页 | `LV_SCR_LOAD_ANIM_MOVE_RIGHT` | 反向 |
| 上滑进下页 | `LV_SCR_LOAD_ANIM_MOVE_TOP` | 新页从下进 |
| 下滑进上页 | `LV_SCR_LOAD_ANIM_MOVE_BOTTOM` | 反向 |
| 告警/弹窗 | `LV_SCR_LOAD_ANIM_FADE_ON` | 不做位移动画 |

规则：

- 进入和返回必须用相反方向。左滑进入的页面，返回必须右滑。
- 时长固定 200ms。低于 150ms 看不出过渡，高于 300ms 在慢速屏上会阻塞感明显。
- 不做全屏透明度渐变，RGB565 + SPI 下会掉帧。
- 转场期间不响应新手势。用 350ms 锁覆盖。

## 4. 手势识别

### 4.1 为什么不用 `LV_EVENT_GESTURE`

- 判定依赖 LVGL 内部的滑动阈值和采样，慢速总线、低采样率触摸下不稳定。
- 事件在释放后才发，无法做“跟手”效果。
- 与滚动容器、tileview 的滑动会冲突。
- 一次快速滑动可能同时触发点击和手势。

自己读触摸点更可控：按下记起点，抬起算位移，主轴超过阈值才判定。

### 4.2 状态机

```
IDLE
  │ finger > 0 且非抬起事件
  ▼
PRESSED（记录 down_x/down_y，向 LVGL 报 PRESSED）
  │ 手指抬起 / 离开
  ▼
RELEASED
  │ dx/dy 计算
  ├── |dx| > 30 且 |dx| > |dy| → 左/右
  ├── |dy| > 30              → 上/下
  └── 否则                    → 点击
```

阈值：

| 参数 | 值 | 理由 |
|---|---|---|
| 滑动判定 | 30px | 小于此值容易把点击误判为滑动 |
| 主轴优势 | `|dx| > |dy|` | 斜滑时只取一个方向 |
| 手势锁 | 350ms | 覆盖一次转场动画 |
| 点击锁 | 200ms | 防止抬手后立即触发点击 |
| 坐标保持 | 抬起后沿用最后坐标 | 避免 LVGL 收到 (0,0) 导致误点左上角 |

### 4.3 参考实现

```c
static volatile u8 swipe_pending = 0;
static u32 swipe_lock_until = 0;

u8 lv_port_touch_take_swipe(void)
{
    u8 s = swipe_pending;
    swipe_pending = 0;          /* 取走即清零，一次触摸只产生一个手势 */
    return s;
}

static void touchpad_read(lv_indev_t *indev, lv_indev_data_t *data)
{
    static int32_t last_x, last_y;
    static u16 down_x, down_y;
    static u8 down = 0, wait_lift = 0;
    static u32 lock_until = 0;

    u8 gesture, finger, event;
    u16 x = 0, y = 0;
    u32 now = lv_tick_get();
    s32 dx, dy;

    if (ui_boot_lock) {
        data->state = LV_INDEV_STATE_RELEASED;
        data->point.x = LCD_W / 2;
        data->point.y = LCD_H / 2;
        return;
    }

    if (touch_read(&gesture, &finger, &x, &y, &event) == 0) {
        if (finger == 0) wait_lift = 0;

        if (finger > 0 && event != 1 && !wait_lift && (s32)(now - lock_until) >= 0) {
            if (!down) { down_x = x; down_y = y; }
            down = 1;
            last_x = x;
            last_y = y;
            data->state = LV_INDEV_STATE_PRESSED;
        } else {
            if (down) {
                if (finger > 0) { last_x = x; last_y = y; }
                dx = last_x - down_x;
                dy = last_y - down_y;

                if ((dx > 30 || dx < -30) &&
                    (dx > dy ? dx : -dx) > (dy > 0 ? dy : -dy)) {
                    swipe_pending = (dx < 0) ? 1 : 2;       /* 左 / 右 */
                    swipe_lock_until = now + 350;
                } else if (dy > 30 || dy < -30) {
                    swipe_pending = (dy < 0) ? 3 : 4;       /* 上 / 下 */
                    swipe_lock_until = now + 350;
                }
                down = 0;
                lock_until = now + 200;
                if (event == 1) wait_lift = 1;
            }
            data->state = LV_INDEV_STATE_RELEASED;
        }
    } else {
        if (down) { down = 0; lock_until = now + 200; }
        data->state = LV_INDEV_STATE_RELEASED;
    }

    data->point.x = last_x;
    data->point.y = last_y;
}
```

要点：

- `swipe_pending` 是“待消费事件”，不是状态。UI 任务每轮取一次。
- 判定后立刻锁 350ms，防止同一次滑动在下一轮采样里再次命中。
- `wait_lift` 保证一次按下只结算一次。
- 坐标始终保持最后一次有效值，不要归零。

### 4.4 手势分发

```c
sw = lv_port_touch_take_swipe();
if (sw && booted) {
    lv_obj_t *cur = lv_screen_active();

    if (cur == guider_ui.scrClock) {
        if (sw == 1)      ui_show(&scrNet,   &made_net,   setup_scr_scrNet,   MOVE_LEFT);
        else if (sw == 2) ui_show(&scrCtrl,  &made_ctrl,  setup_scr_scrCtrl,  MOVE_RIGHT);
        else if (sw == 3) ui_show(&scrChart, &made_chart, setup_scr_scrChart, MOVE_TOP);
        else if (sw == 4) ui_show(&scrHome,  &made_home,  setup_scr_scrHome,  MOVE_BOTTOM);
    } else if (cur == guider_ui.scrHome && sw == 3) {
        ui_show(&scrClock, &made_clock, setup_scr_scrClock, MOVE_TOP);
    } else if (cur == guider_ui.scrNet && sw == 2) {
        ui_show(&scrClock, &made_clock, setup_scr_scrClock, MOVE_RIGHT);
    } else if (cur == guider_ui.scrCtrl && sw == 1) {
        ui_show(&scrClock, &made_clock, setup_scr_scrClock, MOVE_LEFT);
    } else if (cur == guider_ui.scrChart && sw == 4) {
        ui_show(&scrClock, &made_clock, setup_scr_scrClock, MOVE_BOTTOM);
    }
}
```

坑：子页面的分支只写“反向回主页”，不要再加同级的其他方向。曾出现过环境页保留了左右滑进网络/控制，导致页面可以绕过主页跳转，返回路径混乱。

## 5. 告警与弹层

告警页不是普通页面，是覆盖层。

```c
if (!active) {
    active = 1;
    ctrl_post(DEV_FAN, 0);      /* 停运动部件 */
    ctrl_post(DEV_LOCK, 2);     /* 执行联动动作 */
    ctrl_post(DEV_LED, 1);      /* 打开告警指示 */
    ui_show(&guider_ui.scrAlarm, &made_alarm,
            setup_scr_scrAlarm, LV_SCR_LOAD_ANIM_FADE_ON);
}
```

规则：

- 告警进入时暂停普通导航，只保留“静音”和“解除”。
- 告警期间其他手势不生效。可以在分发前判断当前屏是否为告警页。
- 解除后统一回主页，不要回到触发前的页面。触发前页面可能已经过期。
- 告警状态由传感器任务置事件位，UI 任务和告警任务都只读事件位，不各自维护标志。
- 静音只关声音提示，不解除告警。

## 6. 按键与手势并存

- 物理按键用于兜底：复位、静音、强制回主页。
- 按键扫描 10ms 一次，3 次采样消抖。
- 按键触发的事件走事件组，不直接调 LVGL。
- 触摸与按键同时触发时，以触摸为准，按键做幂等处理。

## 7. 导航审查清单

- [ ] 屏幕图不超过 7 屏，任意两屏最多一条路径。
- [ ] 每个页面有且只有一个反向手势，方向与进入相反。
- [ ] 转场动画方向与手势方向一致。
- [ ] 一次触摸只产生一个手势，连续滑动不会连跳。
- [ ] 屏幕按需创建并缓存，`auto_del` 为 `false`。
- [ ] 开机立绘显式加载，动画期间锁触摸。
- [ ] 告警页拦截普通导航，解除后回主页。
- [ ] 切页后旧页面的下拉框、弹窗已关闭。
- [ ] 页面首次创建不读传感器、不发网络请求。
- [ ] 返回主页时动态数据已刷新。
