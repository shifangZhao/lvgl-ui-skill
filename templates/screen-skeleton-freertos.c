/*
 * 手写屏幕骨架：按需建屏、数据绑定、事件投递、手势切页。
 *
 * 这个文件是模板，不参与编译。把需要的部分复制到工程里，
 * 按实际控件名和字体名调整。
 *
 * 约定：
 *   - 屏幕只创建一次，之后复用
 *   - 业务回调只投队列，不直接操作硬件
 *   - 运行期中文一律 UTF-8 字节转义
 *
 * 这是 FreeRTOS 版骨架；裸机主循环见 references/11-adapters.md。
 * 手写工程也可以不建隐藏标签，直接把字符清单交给 lv_font_conv。
 */

#include "lvgl.h"
#include "FreeRTOS.h"
#include "queue.h"
#include "task.h"
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#ifndef UI_W
#define UI_W 240
#endif
#ifndef UI_H
#define UI_H 320
#endif

LV_FONT_DECLARE(font_cjk_10);
LV_FONT_DECLARE(font_cjk_12);
LV_FONT_DECLARE(font_cjk_14);
LV_FONT_DECLARE(font_cjk_18);
LV_FONT_DECLARE(font_num_20);
LV_FONT_DECLARE(font_num_26);

/* ---------- 颜色 ---------- */

#define C_BG        lv_color_hex(0x0E1418)
#define C_SURFACE   lv_color_hex(0x18222C)
#define C_LINE      lv_color_hex(0x24303A)
#define C_TEXT      lv_color_hex(0xE6EEF3)
#define C_MUTED     lv_color_hex(0x8FA3B0)
#define C_ACCENT    lv_color_hex(0x1FBFA0)
#define C_TEMP      lv_color_hex(0xFF8A65)
#define C_HUMI      lv_color_hex(0x4FC3F7)

/* ---------- 页面与数据 ---------- */

typedef struct {
    float temp;
    float humi;
    float body;
    uint8_t body_valid;
    uint16_t lux_pct;
} sensor_snap_t;

typedef struct {
    uint8_t dev;
    int16_t val;
} ctrl_msg_t;

extern QueueHandle_t q_sensor;
extern QueueHandle_t q_ctrl;

static lv_obj_t *scr_home;
static lv_obj_t *lbl_temp;
static lv_obj_t *lbl_humi;
static lv_obj_t *lbl_lux;
static lv_obj_t *lbl_lux_level;
static lv_obj_t *lbl_body;
static lv_obj_t *lbl_body_state;
static uint8_t made_home;

/* 档位边界按样例产品划分；换产品时按实际光照重划。 */
static const char *lux_level(uint16_t pct)
{
    if (pct < 10) return "\xE5\xBE\x88\xE6\x9A\x97";   /* 很暗 */
    if (pct < 30) return "\xE5\x81\x8F\xE6\x9A\x97";   /* 偏暗 */
    if (pct < 60) return "\xE9\x80\x82\xE4\xB8\xAD";   /* 适中 */
    if (pct < 85) return "\xE6\x98\x8E\xE4\xBA\xAE";   /* 明亮 */
    return "\xE5\xBC\xBA\xE5\x85\x89";                 /* 强光 */
}

/* ---------- 样式辅助 ---------- */

static lv_obj_t *make_card(lv_obj_t *parent, int x, int y, int w, int h, int radius)
{
    lv_obj_t *card = lv_obj_create(parent);

    lv_obj_remove_style_all(card);
    lv_obj_set_pos(card, x, y);
    lv_obj_set_size(card, w, h);
    lv_obj_set_style_bg_color(card, C_SURFACE, 0);
    lv_obj_set_style_bg_opa(card, 255, 0);
    lv_obj_set_style_radius(card, radius, 0);
    lv_obj_set_style_border_width(card, 1, 0);
    lv_obj_set_style_border_color(card, C_LINE, 0);
    lv_obj_set_style_pad_all(card, 0, 0);
    lv_obj_set_scrollbar_mode(card, LV_SCROLLBAR_MODE_OFF);
    return card;
}

static lv_obj_t *make_label(lv_obj_t *parent, int x, int y, int w, int h,
                            const char *text, const lv_font_t *font,
                            lv_color_t color, lv_text_align_t align)
{
    lv_obj_t *lbl = lv_label_create(parent);

    lv_label_set_text(lbl, text);
    lv_label_set_long_mode(lbl, LV_LABEL_LONG_CLIP);
    lv_obj_set_pos(lbl, x, y);
    lv_obj_set_size(lbl, w, h);
    lv_obj_set_style_text_font(lbl, font, 0);
    lv_obj_set_style_text_color(lbl, color, 0);
    lv_obj_set_style_text_align(lbl, align, 0);
    lv_obj_set_style_bg_opa(lbl, 0, 0);
    lv_obj_set_style_border_width(lbl, 0, 0);
    return lbl;
}

/* ---------- 建屏 ---------- */

static void home_create(void)
{
    lv_obj_t *hdr;
    lv_obj_t *hero;

    scr_home = lv_obj_create(NULL);
    lv_obj_set_size(scr_home, UI_W, UI_H);
    lv_obj_set_style_bg_color(scr_home, C_BG, 0);
    lv_obj_set_style_bg_opa(scr_home, 255, 0);
    lv_obj_set_scrollbar_mode(scr_home, LV_SCROLLBAR_MODE_OFF);

    /* 标题条 */
    hdr = make_card(scr_home, 10, 40, 220, 34, 10);
    make_label(hdr, 14, 7, 140, 20,
               "\xE7\x8E\xAF\xE5\xA2\x83\xE6\x80\xBB\xE8\xA7\x88",  /* 环境总览 */
               &font_cjk_18, C_TEXT, LV_TEXT_ALIGN_LEFT);

    /* 主数据卡 */
    hero = make_card(scr_home, 10, 80, 220, 104, 12);
    make_label(hero, 14, 8, 90, 16,
               "\xE7\x8E\xAF\xE5\xA2\x83\xE6\xB8\xA9\xE5\xBA\xA6",  /* 环境温度 */
               &font_cjk_10, C_MUTED, LV_TEXT_ALIGN_LEFT);

    lbl_temp = make_label(hero, 14, 28, 64, 36, "--",
                          &font_num_26, C_TEMP, LV_TEXT_ALIGN_LEFT);
    make_label(hero, 80, 46, 20, 20, "\xE2\x84\x83",             /* ℃ */
               &font_cjk_14, C_TEMP, LV_TEXT_ALIGN_LEFT);

    /* 主数据卡右栏：体表温度 */
    make_label(hero, 132, 8, 74, 16,
               "\xE4\xBD\x93\xE8\xA1\xA8\xE6\xB8\xA9\xE5\xBA\xA6",  /* 体表温度 */
               &font_cjk_10, C_MUTED, LV_TEXT_ALIGN_LEFT);
    lbl_body = make_label(hero, 132, 34, 74, 28, "--",
                          &font_num_20, C_MUTED, LV_TEXT_ALIGN_LEFT);
    lbl_body_state = make_label(hero, 132, 70, 66, 18,
                                "\xE6\x8C\x89\xE9\x94\xAE\xE6\xB5\x8B\xE9\x87\x8F", /* 按键测量 */
                                &font_cjk_10, C_ACCENT, LV_TEXT_ALIGN_LEFT);

    /* 湿度卡 */
    {
        lv_obj_t *card = make_card(scr_home, 10, 190, 107, 68, 10);
        make_label(card, 10, 7, 50, 16,
                   "\xE6\xB9\xBF\xE5\xBA\xA6",                      /* 湿度 */
                   &font_cjk_10, C_MUTED, LV_TEXT_ALIGN_LEFT);
        lbl_humi = make_label(card, 10, 30, 52, 29, "--",
                              &font_num_20, C_HUMI, LV_TEXT_ALIGN_LEFT);
        make_label(card, 62, 38, 20, 15, "%",
                   &font_cjk_10, C_MUTED, LV_TEXT_ALIGN_LEFT);
    }

    /* 光照卡 */
    {
        lv_obj_t *card = make_card(scr_home, 123, 190, 107, 68, 10);
        make_label(card, 10, 7, 48, 16,
                   "\xE7\x8E\xAF\xE5\xA2\x83\xE5\x85\x89",          /* 环境光 */
                   &font_cjk_10, C_MUTED, LV_TEXT_ALIGN_LEFT);
        lbl_lux = make_label(card, 10, 30, 52, 29, "--",
                             &font_num_20, C_ACCENT, LV_TEXT_ALIGN_LEFT);
        make_label(card, 62, 38, 20, 15, "%",
                   &font_cjk_10, C_MUTED, LV_TEXT_ALIGN_LEFT);
        lbl_lux_level = make_label(card, 60, 8, 38, 17, "--",
                                   &font_cjk_12,
                                   C_ACCENT, LV_TEXT_ALIGN_RIGHT);
    }

    /*
     * 运行期才出现的词：每种字号一个与背景同色的标签，
     * 用于 GUI Guider 生成字库时把字收进去。手写工程可删。
     */
    make_label(scr_home, 0, 0, 220, 18,
               "\xE5\xBE\x85\xE5\x90\x8C\xE6\xAD\xA5",              /* 待同步 */
               &font_cjk_14, C_BG, LV_TEXT_ALIGN_LEFT);
    make_label(scr_home, 0, 18, 220, 16,
               "\xE5\xBE\x88\xE6\x9A\x97 \xE5\x81\x8F\xE6\x9A\x97 "
               "\xE9\x80\x82\xE4\xB8\xAD \xE6\x98\x8E\xE4\xBA\xAE "
               "\xE5\xBC\xBA\xE5\x85\x89",                          /* 很暗 偏暗 适中 明亮 强光 */
               &font_cjk_12, C_BG, LV_TEXT_ALIGN_LEFT);
    make_label(scr_home, 0, 34, 220, 14,
               "\xE5\xB7\xB2\xE6\xB5\x8B\xE9\x87\x8F "
               "\xE6\x8C\x89\xE9\x94\xAE\xE6\xB5\x8B\xE9\x87\x8F",  /* 已测量 按键测量 */
               &font_cjk_10, C_BG, LV_TEXT_ALIGN_LEFT);
}

/* ---------- 刷新 ---------- */

static void set_label(lv_obj_t *lbl, const char *text)
{
    /* 文本没变就不写，避免触发重新布局。 */
    if (lbl && strcmp(lv_label_get_text(lbl), text) != 0) {
        lv_label_set_text(lbl, text);
    }
}

static void home_update(void)
{
    sensor_snap_t s;
    char buf[24];
    int v;

    if (!made_home) return;
    /* 只读快照不消费，传感器任务保持覆盖写。 */
    if (xQueuePeek(q_sensor, &s, 0) != pdTRUE) return;

    v = (int)(s.temp * 10);
    snprintf(buf, sizeof(buf), "%d.%d", v / 10, (v < 0 ? -v : v) % 10);
    set_label(lbl_temp, buf);

    v = (int)(s.humi * 10);
    snprintf(buf, sizeof(buf), "%d.%d", v / 10, (v < 0 ? -v : v) % 10);
    set_label(lbl_humi, buf);

    snprintf(buf, sizeof(buf), "%u", (unsigned)s.lux_pct);
    set_label(lbl_lux, buf);
    set_label(lbl_lux_level, lux_level(s.lux_pct));

    if (s.body_valid) {
        v = (int)(s.body * 10);
        snprintf(buf, sizeof(buf), "%d.%d", v / 10, (v < 0 ? -v : v) % 10);
        set_label(lbl_body, buf);
        set_label(lbl_body_state,
                  "\xE5\xB7\xB2\xE6\xB5\x8B\xE9\x87\x8F");  /* 已测量 */
    } else {
        set_label(lbl_body, "--");
        set_label(lbl_body_state,
                  "\xE6\x8C\x89\xE9\x94\xAE\xE6\xB5\x8B\xE9\x87\x8F"); /* 按键测量 */
    }
}

/* ---------- 事件：只投队列 ---------- */

static void on_dev_slider(lv_event_t *e)
{
    lv_obj_t *slider = lv_event_get_target(e);
    ctrl_msg_t m;

    /* user_data 存设备编号；LVGL 用指针承载，这里转回整数。 */
    m.dev = (unsigned char)(lv_uintptr_t)lv_event_get_user_data(e);
    m.val = (short)lv_slider_get_value(slider);
    /* 队列满时丢弃，不阻塞 UI。 */
    xQueueSend(q_ctrl, &m, 0);
}

/* ---------- 页面切换 ---------- */

typedef enum {
    SWIPE_NONE = 0,
    SWIPE_LEFT = 1,
    SWIPE_RIGHT = 2,
    SWIPE_UP = 3,
    SWIPE_DOWN = 4
} swipe_t;

extern swipe_t lv_port_touch_take_swipe(void);

static void show_screen(lv_obj_t **scr, unsigned char *made,
                        void (*create)(void), lv_screen_load_anim_t anim)
{
    if (!*made) {
        create();
        *made = 1;
    }
    if (lv_screen_active() == *scr) return;   /* 已在该屏，不重播转场 */
    lv_screen_load_anim(*scr, anim, 200, 0, false);
}

/*
 * UI 任务主循环（节选）：
 *
 *   for (;;) {
 *       lv_timer_handler();
 *
 *       swipe_t sw = lv_port_touch_take_swipe();
 *       if (sw == SWIPE_DOWN && lv_screen_active() == scr_clock)
 *           show_screen(&scr_home, &made_home, home_create,
 *                       LV_SCR_LOAD_ANIM_MOVE_BOTTOM);
 *       else if (sw == SWIPE_UP && lv_screen_active() == scr_home)
 *           show_screen(&scr_clock, &made_clock, clock_create,
 *                       LV_SCR_LOAD_ANIM_MOVE_TOP);
 *
 *       if (++tick % 20 == 0) home_update();
 *       vTaskDelay(pdMS_TO_TICKS(5));
 *   }
 */
