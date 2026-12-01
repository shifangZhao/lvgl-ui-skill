/*
 * 测试用最小 cmap：覆盖“待”和“已”，不覆盖“同步”。
 * 只用于 scripts/font_coverage.py 的单元测试。
 */

#include "lvgl.h"

static const uint16_t unicode_list_1[] = {0x0000, 0x0005};

static const lv_font_fmt_txt_cmap_t cmaps[] = {
    {
        .range_start = 0x5F85,
        .range_length = 10,
        .glyph_id_start = 1,
        .unicode_list = NULL,
        .glyph_id_ofs_list = NULL,
        .list_length = 0,
        .type = LV_FONT_FMT_TXT_CMAP_FORMAT0_TINY
    },
    {
        .range_start = 0x5DF2,
        .range_length = 1,
        .glyph_id_start = 11,
        .unicode_list = unicode_list_1,
        .glyph_id_ofs_list = NULL,
        .list_length = 2,
        .type = LV_FONT_FMT_TXT_CMAP_SPARSE_TINY
    }
};
