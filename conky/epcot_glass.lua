-- EPCOT Center Illuminated Glass — Sculpted Spaceship Earth Wing Renderer
-- Shapes left & right 580x515 glass wings with exact concave circular arcs
-- hugging the Spaceship Earth sphere on a 1920x1080 wallpaper, complete with:
--   * Frosted smoked blue-slate glass gradient & crisp double-bevel rim
--   * Glowing cyan-to-violet halo along the sphere-facing concave arc
--   * Subtle geodesic triangular lattice & delicate 4-point starlight glints
--   * Cairo-rendered frosted section header bars + pixel-locked Montserrat titles
--   * Left wing: glowing 5-ring EPCOT geometric emblem
--   * Right wing: glowing circular CPU & RAM telemetry rings + status beacon

require 'cairo'

local ok_xlib, cairo_xlib = pcall(require, 'cairo_xlib')
if ok_xlib and type(cairo_xlib) == 'table' then
    for k, v in pairs(cairo_xlib) do
        if _G[k] == nil then
            _G[k] = v
        end
    end
end

-- Measured Spaceship Earth sphere on 1920x1080 ('zoom' wallpaper crop)
local SCREEN_W = 1920.0
local GAP_X = 24.0
local GAP_Y = 48.0
local SPHERE_CX = 971.0
local SPHERE_CY = 930.0
local ARC_R = 738.0

local function clamp(val, lo, hi)
    if val < lo then return lo end
    if val > hi then return hi end
    return val
end

local function arc_x_left(y_local, cx, cy, r)
    local dy = y_local - cy
    local inside = r * r - dy * dy
    if inside <= 0 then return cx end
    return cx - math.sqrt(inside)
end

local function arc_x_right(y_local, cx, cy, r)
    local dy = y_local - cy
    local inside = r * r - dy * dy
    if inside <= 0 then return cx end
    return cx + math.sqrt(inside)
end

local function arc_y_top(x_local, cx, cy, r)
    local dx = x_local - cx
    local inside = r * r - dx * dx
    if inside <= 0 then return cy - r end
    return cy - math.sqrt(inside)
end

local function estimate_text_width(text, size)
    local w = 0.0
    for i = 1, #text do
        local ch = text:sub(i, i)
        if ch == '%' then
            w = w + size * 0.78
        elseif ch == ' ' or ch == '.' or ch == '/' or ch == ':' or ch == 'I' or ch == 'T' then
            w = w + size * 0.36
        elseif ch:match('%d') then
            w = w + size * 0.56
        elseif ch == 'W' or ch == 'M' then
            w = w + size * 0.80
        else
            w = w + size * 0.58
        end
    end
    return w
end

local function draw_text_left(cr, x, y, text, font_family, weight, size, r, g, b, a)
    cairo_save(cr)
    cairo_select_font_face(cr, font_family, CAIRO_FONT_SLANT_NORMAL, weight)
    cairo_set_font_size(cr, size)
    cairo_set_source_rgba(cr, r, g, b, a)
    cairo_move_to(cr, x, y)
    cairo_show_text(cr, text)
    cairo_restore(cr)
end

local function draw_text_right(cr, x_right, y, text, font_family, weight, size, r, g, b, a)
    local w = estimate_text_width(text, size)
    draw_text_left(cr, x_right - w, y, text, font_family, weight, size, r, g, b, a)
end

local function draw_text_centered(cr, cx, y, text, font_family, weight, size, r, g, b, a)
    local w = estimate_text_width(text, size)
    draw_text_left(cr, cx - w * 0.5, y, text, font_family, weight, size, r, g, b, a)
end

-- Build the sculpted panel silhouette (side = 'left' or 'right')
local function trace_wing_path(cr, w, h, side)
    local pad = 2.0
    local r_out = 16.0
    local r_fil = 14.0
    local x0, y0 = pad, pad
    local x1, y1 = w - pad, h - pad

    local win_screen_x = (side == 'left') and GAP_X or (SCREEN_W - GAP_X - w)
    local cx = SPHERE_CX - win_screen_x
    local cy = SPHERE_CY - GAP_Y

    cairo_new_sub_path(cr)

    if side == 'left' then
        local y_join = clamp(arc_y_top(x1, cx, cy, ARC_R), y0 + r_out + 20, y1 - 30)
        local x_join = clamp(arc_x_left(y1, cx, cy, ARC_R), x0 + r_out + 40, x1 - 30)

        cairo_arc(cr, x0 + r_out, y0 + r_out, r_out, math.pi, 1.5 * math.pi)
        cairo_arc(cr, x1 - r_out, y0 + r_out, r_out, 1.5 * math.pi, 2.0 * math.pi)

        local y_start = math.min(y_join - r_fil, y1 - 30)
        cairo_line_to(cr, x1, y_start)
        local y_arc0 = y_join + r_fil * 0.8
        local x_arc0 = arc_x_left(y_arc0, cx, cy, ARC_R)
        cairo_curve_to(cr, x1, y_join, x1, y_join, x_arc0, y_arc0)

        local y_arc1 = y1 - r_fil * 0.75
        local steps = 44
        for i = 1, steps do
            local t = i / steps
            local yy = y_arc0 + (y_arc1 - y_arc0) * t
            local xx = arc_x_left(yy, cx, cy, ARC_R)
            cairo_line_to(cr, xx, yy)
        end

        cairo_curve_to(cr, x_join, y1, x_join, y1, x_join - r_fil, y1)
        cairo_arc(cr, x0 + r_out, y1 - r_out, r_out, 0.5 * math.pi, math.pi)
        cairo_close_path(cr)

        return y_arc0, y_arc1, cx, cy
    else
        local y_join = clamp(arc_y_top(x0, cx, cy, ARC_R), y0 + r_out + 20, y1 - 30)
        local x_join = clamp(arc_x_right(y1, cx, cy, ARC_R), x0 + 30, x1 - r_out - 40)

        cairo_arc(cr, x0 + r_out, y0 + r_out, r_out, math.pi, 1.5 * math.pi)
        cairo_arc(cr, x1 - r_out, y0 + r_out, r_out, 1.5 * math.pi, 2.0 * math.pi)
        cairo_arc(cr, x1 - r_out, y1 - r_out, r_out, 0.0, 0.5 * math.pi)

        cairo_line_to(cr, x_join + r_fil, y1)
        local y_arc1 = y1 - r_fil * 0.75
        local x_arc1 = arc_x_right(y_arc1, cx, cy, ARC_R)
        cairo_curve_to(cr, x_join, y1, x_join, y1, x_arc1, y_arc1)

        local y_arc0 = y_join + r_fil * 0.8
        local steps = 44
        for i = 1, steps do
            local t = i / steps
            local yy = y_arc1 + (y_arc0 - y_arc1) * t
            local xx = arc_x_right(yy, cx, cy, ARC_R)
            cairo_line_to(cr, xx, yy)
        end

        local y_start = math.min(y_join - r_fil, y1 - 30)
        cairo_curve_to(cr, x0, y_join, x0, y_join, x0, y_start)
        cairo_close_path(cr)

        return y_arc0, y_arc1, cx, cy
    end
end

-- Delicate 4-point starlight sparkle (crisp pinprick + fine diamond rays)
local function draw_starlight(cr, gx, gy, ray_len, r, g, b)
    local halo = cairo_pattern_create_radial(gx, gy, 0.3, gx, gy, ray_len * 1.15)
    cairo_pattern_add_color_stop_rgba(halo, 0.0, 1.0, 1.0, 1.0, 0.72)
    cairo_pattern_add_color_stop_rgba(halo, 0.25, r, g, b, 0.35)
    cairo_pattern_add_color_stop_rgba(halo, 1.0, r, g, b, 0.0)
    cairo_set_source(cr, halo)
    cairo_arc(cr, gx, gy, ray_len * 1.15, 0, 2 * math.pi)
    cairo_fill(cr)
    cairo_pattern_destroy(halo)

    -- Tapered 4-point diamond flare
    cairo_set_source_rgba(cr, 240 / 255, 249 / 255, 255 / 255, 0.82)
    cairo_new_sub_path(cr)
    cairo_move_to(cr, gx, gy - ray_len)
    cairo_line_to(cr, gx + 1.1, gy - 1.1)
    cairo_line_to(cr, gx + ray_len, gy)
    cairo_line_to(cr, gx + 1.1, gy + 1.1)
    cairo_line_to(cr, gx, gy + ray_len)
    cairo_line_to(cr, gx - 1.1, gy + 1.1)
    cairo_line_to(cr, gx - ray_len, gy)
    cairo_line_to(cr, gx - 1.1, gy - 1.1)
    cairo_close_path(cr)
    cairo_fill(cr)
end

-- Subtle geodesic equilateral-triangle mesh in the inner spandrel zone
local function draw_geodesic_mesh(cr, w, h, side)
    cairo_save(cr)
    local step_x = 36.0
    local step_y = step_x * 0.8660254
    local mesh_x0 = (side == 'left') and 350.0 or 0.0
    local mesh_x1 = (side == 'left') and w or 220.0

    local pat = cairo_pattern_create_linear(
        (side == 'left') and mesh_x0 or mesh_x1, 0,
        (side == 'left') and mesh_x1 or mesh_x0, h * 0.65
    )
    cairo_pattern_add_color_stop_rgba(pat, 0.0, 148 / 255, 163 / 255, 184 / 255, 0.0)
    cairo_pattern_add_color_stop_rgba(pat, 0.45, 192 / 255, 132 / 255, 252 / 255, 0.10)
    cairo_pattern_add_color_stop_rgba(pat, 0.80, 244 / 255, 114 / 255, 182 / 255, 0.15)
    cairo_pattern_add_color_stop_rgba(pat, 1.0, 251 / 255, 113 / 255, 133 / 255, 0.17)

    cairo_set_source(cr, pat)
    cairo_set_line_width(cr, 0.75)

    local rows = math.ceil(h / step_y) + 2
    local cols = math.ceil((mesh_x1 - mesh_x0) / step_x) + 3
    for r = -1, rows do
        local y_top = r * step_y
        local y_bot = (r + 1) * step_y
        local offset = (r % 2 == 0) and 0.0 or (step_x * 0.5)
        for c = -1, cols do
            local x = mesh_x0 + c * step_x + offset
            cairo_move_to(cr, x, y_top)
            cairo_line_to(cr, x + step_x, y_top)
            cairo_move_to(cr, x, y_top)
            cairo_line_to(cr, x + step_x * 0.5, y_bot)
            cairo_move_to(cr, x + step_x, y_top)
            cairo_line_to(cr, x + step_x * 0.5, y_bot)
        end
    end
    cairo_stroke(cr)
    cairo_pattern_destroy(pat)

    -- Delicate pinpoint starlight glints (cool cyan high -> warm Beacon pink/rose lower)
    local glints
    if side == 'left' then
        glints = {
            { 514, 62, 9.0, 125 / 255, 211 / 255, 252 / 255 },
            { 542, 186, 7.0, 244 / 255, 114 / 255, 182 / 255 },
            { 438, 282, 6.5, 251 / 255, 113 / 255, 133 / 255 },
        }
    else
        glints = {
            { 66, 62, 9.0, 125 / 255, 211 / 255, 252 / 255 },
            { 38, 186, 7.0, 244 / 255, 114 / 255, 182 / 255 },
            { 142, 282, 6.5, 251 / 255, 113 / 255, 133 / 255 },
        }
    end
    for _, g in ipairs(glints) do
        draw_starlight(cr, g[1], g[2], g[3], g[4], g[5], g[6])
    end

    cairo_restore(cr)
end

-- Glowing cyan -> violet light-pipe hugging the concave Spaceship Earth arc
local function draw_concave_halo(cr, y_arc0, y_arc1, cx, cy, side)
    local function trace_arc()
        cairo_new_sub_path(cr)
        local steps = 44
        for i = 0, steps do
            local t = i / steps
            local yy = y_arc0 + (y_arc1 - y_arc0) * t
            local xx = (side == 'left') and arc_x_left(yy, cx, cy, ARC_R) or arc_x_right(yy, cx, cy, ARC_R)
            if i == 0 then
                cairo_move_to(cr, xx, yy)
            else
                cairo_line_to(cr, xx, yy)
            end
        end
    end

    -- Beacon of Magic spectrum: Cyan crown -> Violet -> Warm Magenta-Pink -> Beacon Rose-Red
    local grad = cairo_pattern_create_linear(0, y_arc0, 0, y_arc1)
    cairo_pattern_add_color_stop_rgba(grad, 0.00, 125 / 255, 211 / 255, 252 / 255, 0.94)
    cairo_pattern_add_color_stop_rgba(grad, 0.34, 192 / 255, 132 / 255, 252 / 255, 0.94)
    cairo_pattern_add_color_stop_rgba(grad, 0.70, 236 / 255, 72 / 255, 153 / 255, 0.95)
    cairo_pattern_add_color_stop_rgba(grad, 1.00, 251 / 255, 113 / 255, 133 / 255, 0.92)

    cairo_save(cr)
    cairo_set_line_cap(cr, CAIRO_LINE_CAP_ROUND)

    local bloom = cairo_pattern_create_linear(0, y_arc0, 0, y_arc1)
    cairo_pattern_add_color_stop_rgba(bloom, 0.00, 125 / 255, 211 / 255, 252 / 255, 0.22)
    cairo_pattern_add_color_stop_rgba(bloom, 0.34, 192 / 255, 132 / 255, 252 / 255, 0.24)
    cairo_pattern_add_color_stop_rgba(bloom, 0.70, 236 / 255, 72 / 255, 153 / 255, 0.26)
    cairo_pattern_add_color_stop_rgba(bloom, 1.00, 244 / 255, 63 / 255, 94 / 255, 0.24)
    trace_arc()
    cairo_set_source(cr, bloom)
    cairo_set_line_width(cr, 8.0)
    cairo_stroke(cr)
    cairo_pattern_destroy(bloom)

    trace_arc()
    cairo_set_source(cr, grad)
    cairo_set_line_width(cr, 2.5)
    cairo_stroke(cr)

    local core = cairo_pattern_create_linear(0, y_arc0, 0, y_arc1)
    cairo_pattern_add_color_stop_rgba(core, 0.0, 240 / 255, 249 / 255, 255 / 255, 0.72)
    cairo_pattern_add_color_stop_rgba(core, 1.0, 255 / 255, 228 / 255, 238 / 255, 0.68)
    trace_arc()
    cairo_set_source(cr, core)
    cairo_set_line_width(cr, 0.9)
    cairo_stroke(cr)
    cairo_pattern_destroy(core)

    cairo_pattern_destroy(grad)
    cairo_restore(cr)
end

-- Frosted section header bar with pixel-locked Montserrat title + optional right subtitle
local function draw_section_bar(cr, x, y, width, height, title, subtitle)
    local r = 7.0
    cairo_save(cr)
    cairo_new_sub_path(cr)
    cairo_arc(cr, x + r, y + r, r, math.pi, 1.5 * math.pi)
    cairo_arc(cr, x + width - r, y + r, r, 1.5 * math.pi, 2.0 * math.pi)
    cairo_arc(cr, x + width - r, y + height - r, r, 0.0, 0.5 * math.pi)
    cairo_arc(cr, x + r, y + height - r, r, 0.5 * math.pi, math.pi)
    cairo_close_path(cr)

    local bar_grad = cairo_pattern_create_linear(x, y, x + width, y)
    cairo_pattern_add_color_stop_rgba(bar_grad, 0.0, 148 / 255, 163 / 255, 184 / 255, 0.20)
    cairo_pattern_add_color_stop_rgba(bar_grad, 0.55, 192 / 255, 132 / 255, 252 / 255, 0.12)
    cairo_pattern_add_color_stop_rgba(bar_grad, 1.0, 244 / 255, 114 / 255, 182 / 255, 0.13)
    cairo_set_source(cr, bar_grad)
    cairo_fill_preserve(cr)
    cairo_pattern_destroy(bar_grad)

    local bar_rim = cairo_pattern_create_linear(x, y, x + width, y)
    cairo_pattern_add_color_stop_rgba(bar_rim, 0.0, 186 / 255, 230 / 255, 253 / 255, 0.24)
    cairo_pattern_add_color_stop_rgba(bar_rim, 0.6, 216 / 255, 180 / 255, 254 / 255, 0.20)
    cairo_pattern_add_color_stop_rgba(bar_rim, 1.0, 251 / 255, 113 / 255, 133 / 255, 0.26)
    cairo_set_source(cr, bar_rim)
    cairo_set_line_width(cr, 0.85)
    cairo_stroke(cr)
    cairo_pattern_destroy(bar_rim)

    -- Vertically centered Montserrat title inside bar
    local text_y = y + height * 0.5 + 4.0
    draw_text_left(cr, x + 12, text_y, title, 'Montserrat', CAIRO_FONT_WEIGHT_BOLD, 11.5, 241 / 255, 245 / 255, 249 / 255, 0.96)
    if subtitle and subtitle ~= '' then
        draw_text_right(cr, x + width - 6, text_y - 0.5, subtitle, 'Outfit', CAIRO_FONT_WEIGHT_NORMAL, 10.0, 148 / 255, 163 / 255, 184 / 255, 0.92)
    end
    cairo_restore(cr)
end

-- Classic 5-ring EPCOT Center geometric emblem on the left masthead
local function draw_epcot_emblem(cr, cx, cy, scale)
    cairo_save(cr)
    local grad = cairo_pattern_create_linear(cx - 28 * scale, cy - 28 * scale, cx + 28 * scale, cy + 28 * scale)
    cairo_pattern_add_color_stop_rgba(grad, 0.0, 125 / 255, 211 / 255, 252 / 255, 0.96)
    cairo_pattern_add_color_stop_rgba(grad, 0.48, 192 / 255, 132 / 255, 252 / 255, 0.96)
    cairo_pattern_add_color_stop_rgba(grad, 1.0, 244 / 255, 114 / 255, 182 / 255, 0.96)

    local glow = cairo_pattern_create_radial(cx, cy, 4 * scale, cx, cy, 34 * scale)
    cairo_pattern_add_color_stop_rgba(glow, 0.0, 236 / 255, 72 / 255, 153 / 255, 0.24)
    cairo_pattern_add_color_stop_rgba(glow, 1.0, 125 / 255, 211 / 255, 252 / 255, 0.0)
    cairo_set_source(cr, glow)
    cairo_arc(cr, cx, cy, 34 * scale, 0, 2 * math.pi)
    cairo_fill(cr)
    cairo_pattern_destroy(glow)

    local ring_dist = 12.5 * scale
    local ring_r = 12.2 * scale
    cairo_set_source(cr, grad)
    cairo_set_line_width(cr, 2.0 * scale)
    for i = 0, 4 do
        local ang = -math.pi / 2 + i * (2 * math.pi / 5)
        local rx = cx + math.cos(ang) * ring_dist
        local ry = cy + math.sin(ang) * ring_dist
        cairo_new_sub_path(cr)
        cairo_arc(cr, rx, ry, ring_r, 0, 2 * math.pi)
        cairo_stroke(cr)
    end

    local globe_r = 8.5 * scale
    cairo_set_source_rgba(cr, 15 / 255, 23 / 255, 42 / 255, 0.85)
    cairo_arc(cr, cx, cy, globe_r, 0, 2 * math.pi)
    cairo_fill(cr)

    cairo_set_source(cr, grad)
    cairo_set_line_width(cr, 1.4 * scale)
    cairo_arc(cr, cx, cy, globe_r, 0, 2 * math.pi)
    cairo_stroke(cr)

    cairo_set_line_width(cr, 0.85 * scale)
    cairo_move_to(cr, cx - globe_r, cy)
    cairo_line_to(cr, cx + globe_r, cy)
    cairo_move_to(cr, cx, cy - globe_r)
    cairo_line_to(cr, cx, cy + globe_r)
    cairo_stroke(cr)

    cairo_pattern_destroy(grad)
    cairo_restore(cr)
end

-- World Celebration Spaceship Earth Geodesic Medallion (mirrors the 5-ring EPCOT emblem)
local function draw_world_celebration_emblem(cr, cx, cy, scale)
    cairo_save(cr)
    local r_outer = 25.5 * scale
    local r_sphere = 20.5 * scale

    local grad = cairo_pattern_create_linear(cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer)
    cairo_pattern_add_color_stop_rgba(grad, 0.00, 125 / 255, 211 / 255, 252 / 255, 0.96)
    cairo_pattern_add_color_stop_rgba(grad, 0.48, 192 / 255, 132 / 255, 252 / 255, 0.96)
    cairo_pattern_add_color_stop_rgba(grad, 1.00, 244 / 255, 114 / 255, 182 / 255, 0.96)

    -- Soft ambient Beacon glow behind medallion
    local glow = cairo_pattern_create_radial(cx, cy, 4 * scale, cx, cy, 34 * scale)
    cairo_pattern_add_color_stop_rgba(glow, 0.0, 236 / 255, 72 / 255, 153 / 255, 0.24)
    cairo_pattern_add_color_stop_rgba(glow, 1.0, 125 / 255, 211 / 255, 252 / 255, 0.0)
    cairo_set_source(cr, glow)
    cairo_arc(cr, cx, cy, 34 * scale, 0, 2 * math.pi)
    cairo_fill(cr)
    cairo_pattern_destroy(glow)

    -- Outer glowing medallion halo ring
    cairo_set_source(cr, grad)
    cairo_set_line_width(cr, 1.8 * scale)
    cairo_arc(cr, cx, cy, r_outer, 0, 2 * math.pi)
    cairo_stroke(cr)

    -- Dark translucent geodesic sphere core
    cairo_set_source_rgba(cr, 15 / 255, 23 / 255, 42 / 255, 0.86)
    cairo_arc(cr, cx, cy, r_sphere, 0, 2 * math.pi)
    cairo_fill(cr)

    -- Triangulated geodesic facets clipped cleanly to the sphere
    cairo_save(cr)
    cairo_arc(cr, cx, cy, r_sphere, 0, 2 * math.pi)
    cairo_clip(cr)

    local tri_w = 10.5 * scale
    local tri_h = tri_w * 0.8660254
    cairo_set_source(cr, grad)
    cairo_set_line_width(cr, 1.05 * scale)
    for row = -3, 3 do
        local y_top = cy + row * tri_h
        local y_bot = cy + (row + 1) * tri_h
        local x_off = (row % 2 == 0) and 0.0 or (tri_w * 0.5)
        for col = -3, 3 do
            local x = cx + col * tri_w + x_off
            cairo_move_to(cr, x, y_top)
            cairo_line_to(cr, x + tri_w, y_top)
            cairo_move_to(cr, x, y_top)
            cairo_line_to(cr, x + tri_w * 0.5, y_bot)
            cairo_move_to(cr, x + tri_w, y_top)
            cairo_line_to(cr, x + tri_w * 0.5, y_bot)
        end
    end
    cairo_stroke(cr)

    -- Tiny Beacon of Magic light points at central geodesic vertices
    local nodes = {
        { 0, 0 },
        { -tri_w, 0 }, { tri_w, 0 },
        { -tri_w * 0.5, -tri_h }, { tri_w * 0.5, -tri_h },
        { -tri_w * 0.5, tri_h }, { tri_w * 0.5, tri_h },
    }
    cairo_set_source_rgba(cr, 255 / 255, 241 / 255, 247 / 255, 0.90)
    for _, pt in ipairs(nodes) do
        cairo_new_sub_path(cr)
        cairo_arc(cr, cx + pt[1], cy + pt[2], 1.25 * scale, 0, 2 * math.pi)
        cairo_fill(cr)
    end
    cairo_restore(cr)

    -- Crisp sphere rim
    cairo_set_source(cr, grad)
    cairo_set_line_width(cr, 1.5 * scale)
    cairo_arc(cr, cx, cy, r_sphere, 0, 2 * math.pi)
    cairo_stroke(cr)

    cairo_pattern_destroy(grad)
    cairo_restore(cr)
end

-- Glowing EPCOT circular telemetry ring (inspired by the Luminous ring)
local function draw_telemetry_ring(cr, cx, cy, radius, pct, label, sublabel, primary_cyan)
    local p = clamp(pct or 0, 0, 100) / 100.0
    local start_ang = -math.pi / 2
    local end_ang = start_ang + (2 * math.pi * p)

    cairo_save(cr)

    local disc = cairo_pattern_create_radial(cx, cy - radius * 0.25, 2, cx, cy, radius)
    cairo_pattern_add_color_stop_rgba(disc, 0.0, 51 / 255, 65 / 255, 85 / 255, 0.45)
    cairo_pattern_add_color_stop_rgba(disc, 1.0, 15 / 255, 23 / 255, 42 / 255, 0.68)
    cairo_set_source(cr, disc)
    cairo_arc(cr, cx, cy, radius - 3, 0, 2 * math.pi)
    cairo_fill(cr)
    cairo_pattern_destroy(disc)

    cairo_set_source_rgba(cr, 148 / 255, 163 / 255, 184 / 255, 0.24)
    cairo_set_line_width(cr, 4.5)
    cairo_arc(cr, cx, cy, radius, 0, 2 * math.pi)
    cairo_stroke(cr)

    if p > 0.005 then
        local grad = cairo_pattern_create_linear(cx - radius, cy - radius, cx + radius, cy + radius)
        if primary_cyan then
            cairo_pattern_add_color_stop_rgba(grad, 0.0, 125 / 255, 211 / 255, 252 / 255, 0.98)
            cairo_pattern_add_color_stop_rgba(grad, 0.55, 192 / 255, 132 / 255, 252 / 255, 0.96)
            cairo_pattern_add_color_stop_rgba(grad, 1.0, 244 / 255, 114 / 255, 182 / 255, 0.95)
        else
            cairo_pattern_add_color_stop_rgba(grad, 0.0, 192 / 255, 132 / 255, 252 / 255, 0.98)
            cairo_pattern_add_color_stop_rgba(grad, 0.55, 236 / 255, 72 / 255, 153 / 255, 0.96)
            cairo_pattern_add_color_stop_rgba(grad, 1.0, 251 / 255, 113 / 255, 133 / 255, 0.95)
        end

        cairo_set_line_cap(cr, CAIRO_LINE_CAP_ROUND)

        cairo_set_source_rgba(
            cr,
            primary_cyan and 125 / 255 or 236 / 255,
            primary_cyan and 211 / 255 or 72 / 255,
            primary_cyan and 252 / 255 or 153 / 255,
            0.26
        )
        cairo_set_line_width(cr, 9.0)
        cairo_arc(cr, cx, cy, radius, start_ang, end_ang)
        cairo_stroke(cr)

        cairo_set_source(cr, grad)
        cairo_set_line_width(cr, 4.6)
        cairo_arc(cr, cx, cy, radius, start_ang, end_ang)
        cairo_stroke(cr)

        local tx = cx + math.cos(end_ang) * radius
        local ty = cy + math.sin(end_ang) * radius
        cairo_set_source_rgba(cr, 248 / 255, 250 / 255, 252 / 255, 0.96)
        cairo_arc(cr, tx, ty, 2.8, 0, 2 * math.pi)
        cairo_fill(cr)

        cairo_pattern_destroy(grad)
    end

    cairo_set_source_rgba(cr, 248 / 255, 250 / 255, 252 / 255, 0.14)
    cairo_set_line_width(cr, 0.8)
    cairo_arc(cr, cx, cy, radius - 5.0, 0, 2 * math.pi)
    cairo_stroke(cr)

    local pct_text = string.format('%d%%', math.floor((pct or 0) + 0.5))
    draw_text_centered(cr, cx, cy + 5, pct_text, 'Outfit', CAIRO_FONT_WEIGHT_BOLD, 19.0, 248 / 255, 250 / 255, 252 / 255, 0.98)
    draw_text_centered(cr, cx, cy + 20, label, 'Montserrat', CAIRO_FONT_WEIGHT_BOLD, 9.5, 148 / 255, 163 / 255, 184 / 255, 0.95)
    if sublabel and sublabel ~= '' then
        draw_text_centered(cr, cx, cy + radius + 15, sublabel, 'Outfit', CAIRO_FONT_WEIGHT_NORMAL, 11.0, 148 / 255, 163 / 255, 184 / 255, 0.95)
    end

    cairo_restore(cr)
end

local function draw_status_dot(cr, cx, cy)
    cairo_save(cr)
    local glow = cairo_pattern_create_radial(cx, cy, 1.0, cx, cy, 8.5)
    cairo_pattern_add_color_stop_rgba(glow, 0.0, 52 / 255, 211 / 255, 153 / 255, 0.78)
    cairo_pattern_add_color_stop_rgba(glow, 1.0, 52 / 255, 211 / 255, 153 / 255, 0.0)
    cairo_set_source(cr, glow)
    cairo_arc(cr, cx, cy, 8.5, 0, 2 * math.pi)
    cairo_fill(cr)
    cairo_pattern_destroy(glow)

    cairo_set_source_rgba(cr, 74 / 255, 222 / 255, 128 / 255, 1.0)
    cairo_arc(cr, cx, cy, 3.6, 0, 2 * math.pi)
    cairo_fill(cr)
    cairo_restore(cr)
end

local function draw_panel(side)
    if conky_window == nil then return end
    if type(cairo_xlib_surface_create) ~= 'function' then return end

    local w = conky_window.width
    local h = conky_window.height
    if not w or not h or w <= 10 or h <= 10 then return end

    local cs = cairo_xlib_surface_create(
        conky_window.display,
        conky_window.drawable,
        conky_window.visual,
        w,
        h
    )
    local cr = cairo_create(cs)

    -- 1. Sculpted frosted smoked blue-slate glass fill
    local y_arc0, y_arc1, cx, cy = trace_wing_path(cr, w, h, side)
    local bg = cairo_pattern_create_linear(0, 0, w, h)
    cairo_pattern_add_color_stop_rgba(bg, 0.0, 34 / 255, 46 / 255, 68 / 255, 0.56)
    cairo_pattern_add_color_stop_rgba(bg, 0.5, 18 / 255, 25 / 255, 42 / 255, 0.65)
    cairo_pattern_add_color_stop_rgba(bg, 1.0, 12 / 255, 14 / 255, 26 / 255, 0.74)
    cairo_set_source(cr, bg)
    cairo_fill_preserve(cr)
    cairo_pattern_destroy(bg)

    -- 2. Internal frosted sheen, geodesic lattice, masthead divider, header bars & art
    cairo_save(cr)
    cairo_clip(cr)

    local sheen = cairo_pattern_create_linear(0, 0, 0, 140)
    cairo_pattern_add_color_stop_rgba(sheen, 0.0, 248 / 255, 250 / 255, 252 / 255, 0.11)
    cairo_pattern_add_color_stop_rgba(sheen, 0.4, 148 / 255, 163 / 255, 184 / 255, 0.03)
    cairo_pattern_add_color_stop_rgba(sheen, 1.0, 15 / 255, 23 / 255, 42 / 255, 0.0)
    cairo_set_source(cr, sheen)
    cairo_rectangle(cr, 0, 0, w, 140)
    cairo_fill(cr)
    cairo_pattern_destroy(sheen)

    draw_geodesic_mesh(cr, w, h, side)

    -- Masthead divider line at y = 110 (Cyan -> Violet -> Warm Beacon Pink)
    local div_grad = cairo_pattern_create_linear(18, 110, w - 18, 110)
    cairo_pattern_add_color_stop_rgba(div_grad, 0.0, 125 / 255, 211 / 255, 252 / 255, 0.34)
    cairo_pattern_add_color_stop_rgba(div_grad, 0.5, 192 / 255, 132 / 255, 252 / 255, 0.32)
    cairo_pattern_add_color_stop_rgba(div_grad, 1.0, 244 / 255, 114 / 255, 182 / 255, 0.38)
    cairo_set_source(cr, div_grad)
    cairo_set_line_width(cr, 1.0)
    cairo_move_to(cr, 18, 110)
    cairo_line_to(cr, w - 18, 110)
    cairo_stroke(cr)
    cairo_pattern_destroy(div_grad)

    if side == 'left' then
        draw_epcot_emblem(cr, 58, 55, 1.18)

        -- Wide upper Todoist bar (uses full wide wing above the dome curve)
        draw_section_bar(cr, 18, 122, 420, 28, 'T O D O I S T   T O D A Y', '')
        -- Lower Scoreboard bar (tapered to hug the concave curve cleanly)
        draw_section_bar(cr, 18, 304, 308, 28, 'S C O R E B O A R D', 'MY TEAMS')
    else
        -- World Celebration Spaceship Earth Geodesic Medallion mirroring the left EPCOT emblem
        draw_world_celebration_emblem(cr, 522, 55, 1.18)

        -- Wide top slot for full Disney World attraction names, cascading cleanly along the dome arc
        draw_section_bar(cr, 178, 122, 384, 28, 'D I S N E Y   W O R L D', 'WAIT TIMES')
        draw_section_bar(cr, 232, 258, 330, 28, 'N O W   P L A Y I N G', 'SPOTIFY')
        draw_section_bar(cr, 284, 370, 278, 28, 'S Y S T E M   T E L E M E T R Y', '')

        local cpu_pct = tonumber(conky_parse('${cpu cpu0}')) or 0
        local mem_pct = tonumber(conky_parse('${memperc}')) or 0
        local mem_used = (conky_parse('${mem}') or ''):gsub('%s+', '')
        local mem_max = (conky_parse('${memmax}') or ''):gsub('%s+', '')
        local mem_sub = (mem_used ~= '' and mem_max ~= '') and (mem_used .. '/' .. mem_max) or ''
        local cpu_freq = (conky_parse('${freq_g}') or ''):gsub('%s+', '')
        local cpu_sub = (cpu_freq ~= '') and (cpu_freq .. ' GHz') or ''

        draw_telemetry_ring(cr, 358, 446, 36, cpu_pct, 'CPU', cpu_sub, true)
        draw_telemetry_ring(cr, 490, 446, 36, mem_pct, 'RAM', mem_sub, false)
    end

    cairo_restore(cr)

    -- 3. Crisp outer frosted glass bevel border (Cyan-Ice top -> Violet -> Warm Beacon Pink/Rose bottom)
    trace_wing_path(cr, w, h, side)
    local rim = cairo_pattern_create_linear(0, 0, 0, h)
    cairo_pattern_add_color_stop_rgba(rim, 0.00, 186 / 255, 230 / 255, 253 / 255, 0.44)
    cairo_pattern_add_color_stop_rgba(rim, 0.45, 216 / 255, 180 / 255, 254 / 255, 0.32)
    cairo_pattern_add_color_stop_rgba(rim, 0.78, 244 / 255, 114 / 255, 182 / 255, 0.38)
    cairo_pattern_add_color_stop_rgba(rim, 1.00, 251 / 255, 113 / 255, 133 / 255, 0.42)
    cairo_set_source(cr, rim)
    cairo_set_line_width(cr, 1.3)
    cairo_stroke(cr)
    cairo_pattern_destroy(rim)

    -- 4. Glowing cyan -> violet light-pipe along the concave Spaceship Earth arc
    draw_concave_halo(cr, y_arc0, y_arc1, cx, cy, side)

    cairo_destroy(cr)
    cairo_surface_destroy(cs)
end

function conky_draw_glass_left()
    draw_panel('left')
end

function conky_draw_glass_right()
    draw_panel('right')
end

-- Center illuminated clock crown floating directly above Spaceship Earth
function conky_draw_glass_center()
    if conky_window == nil then return end
    if type(cairo_xlib_surface_create) ~= 'function' then return end

    local w = conky_window.width
    local h = conky_window.height
    if not w or not h or w <= 10 or h <= 10 then return end

    local cs = cairo_xlib_surface_create(
        conky_window.display,
        conky_window.drawable,
        conky_window.visual,
        w,
        h
    )
    local cr = cairo_create(cs)

    -- Center window spans x = (SCREEN_W - w)/2 .. (SCREEN_W + w)/2, y = GAP_Y .. GAP_Y + h
    local win_screen_x = (SCREEN_W - w) * 0.5
    local cx = SPHERE_CX - win_screen_x
    local cy = SPHERE_CY - GAP_Y

    -- 1. Whisper-soft ambient backlight glow behind the floating EPCOT clock
    local glow = cairo_pattern_create_radial(w * 0.5, 62, 12, w * 0.5, 70, 210)
    cairo_pattern_add_color_stop_rgba(glow, 0.0, 244 / 255, 114 / 255, 182 / 255, 0.10)
    cairo_pattern_add_color_stop_rgba(glow, 0.45, 192 / 255, 132 / 255, 252 / 255, 0.07)
    cairo_pattern_add_color_stop_rgba(glow, 1.0, 9 / 255, 9 / 255, 15 / 255, 0.0)
    cairo_set_source(cr, glow)
    cairo_rectangle(cr, 0, 0, w, h)
    cairo_fill(cr)
    cairo_pattern_destroy(glow)

    -- 2. Luminous Spaceship Earth crown arc directly beneath the date (exact R = 738 circle)
    local x_left = cx - 220.0
    local x_right = cx + 220.0
    local function trace_crown()
        cairo_new_sub_path(cr)
        local steps = 56
        for i = 0, steps do
            local t = i / steps
            local xx = x_left + (x_right - x_left) * t
            local yy = arc_y_top(xx, cx, cy, ARC_R)
            if i == 0 then
                cairo_move_to(cr, xx, yy)
            else
                cairo_line_to(cr, xx, yy)
            end
        end
    end

    cairo_save(cr)
    cairo_set_line_cap(cr, CAIRO_LINE_CAP_ROUND)

    -- Outer soft crown bloom (Cyan -> Violet -> Warm Beacon Pink zenith -> Violet -> Cyan)
    local bloom = cairo_pattern_create_linear(x_left, 0, x_right, 0)
    cairo_pattern_add_color_stop_rgba(bloom, 0.00, 125 / 255, 211 / 255, 252 / 255, 0.0)
    cairo_pattern_add_color_stop_rgba(bloom, 0.24, 125 / 255, 211 / 255, 252 / 255, 0.22)
    cairo_pattern_add_color_stop_rgba(bloom, 0.50, 236 / 255, 72 / 255, 153 / 255, 0.30)
    cairo_pattern_add_color_stop_rgba(bloom, 0.76, 125 / 255, 211 / 255, 252 / 255, 0.22)
    cairo_pattern_add_color_stop_rgba(bloom, 1.00, 125 / 255, 211 / 255, 252 / 255, 0.0)
    trace_crown()
    cairo_set_source(cr, bloom)
    cairo_set_line_width(cr, 8.0)
    cairo_stroke(cr)
    cairo_pattern_destroy(bloom)

    -- Main cyan -> violet -> warm Beacon pink -> violet -> cyan illuminated arc
    local main_grad = cairo_pattern_create_linear(x_left, 0, x_right, 0)
    cairo_pattern_add_color_stop_rgba(main_grad, 0.00, 125 / 255, 211 / 255, 252 / 255, 0.0)
    cairo_pattern_add_color_stop_rgba(main_grad, 0.20, 125 / 255, 211 / 255, 252 / 255, 0.86)
    cairo_pattern_add_color_stop_rgba(main_grad, 0.38, 192 / 255, 132 / 255, 252 / 255, 0.92)
    cairo_pattern_add_color_stop_rgba(main_grad, 0.50, 244 / 255, 114 / 255, 182 / 255, 0.96)
    cairo_pattern_add_color_stop_rgba(main_grad, 0.62, 192 / 255, 132 / 255, 252 / 255, 0.92)
    cairo_pattern_add_color_stop_rgba(main_grad, 0.80, 125 / 255, 211 / 255, 252 / 255, 0.86)
    cairo_pattern_add_color_stop_rgba(main_grad, 1.00, 125 / 255, 211 / 255, 252 / 255, 0.0)
    trace_crown()
    cairo_set_source(cr, main_grad)
    cairo_set_line_width(cr, 2.3)
    cairo_stroke(cr)
    cairo_pattern_destroy(main_grad)

    -- Crisp frosted core highlight along the center peak
    local core_grad = cairo_pattern_create_linear(cx - 120, 0, cx + 120, 0)
    cairo_pattern_add_color_stop_rgba(core_grad, 0.0, 255 / 255, 228 / 255, 238 / 255, 0.0)
    cairo_pattern_add_color_stop_rgba(core_grad, 0.5, 255 / 255, 241 / 255, 247 / 255, 0.78)
    cairo_pattern_add_color_stop_rgba(core_grad, 1.0, 255 / 255, 228 / 255, 238 / 255, 0.0)
    trace_crown()
    cairo_set_source(cr, core_grad)
    cairo_set_line_width(cr, 0.9)
    cairo_stroke(cr)
    cairo_pattern_destroy(core_grad)

    -- Delicate pinpoint starlight glint right at the zenith of the Spaceship Earth crown
    local zenith_y = arc_y_top(cx, cx, cy, ARC_R)
    draw_starlight(cr, cx, zenith_y, 9.5, 244 / 255, 114 / 255, 182 / 255)

    cairo_restore(cr)

    cairo_destroy(cr)
    cairo_surface_destroy(cs)
end

function conky_draw_glass()
    draw_panel('left')
end
