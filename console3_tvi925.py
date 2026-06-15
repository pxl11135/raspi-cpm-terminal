#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import time
import tkinter as tk
import tkinter.font as tkfont

try:
    import RPi.GPIO as GPIO
    GPIO_AVAILABLE = True
except Exception:
    GPIO_AVAILABLE = False


# ============================================================
# 基本設定
# ============================================================

COLS = 80
ROWS = 24

TITLE_TEXT = "CP/M TVI-925 / VT100 TERMINAL"
HOST_TEXT  = "Z80-A SYSTEM"
MODE_TEXT  = "80x24 CRT"

BG     = "#000000"
FG     = "#33ff33"
DIM    = "#1a7a1a"
FRAME  = "#2aff2a"
SCAN   = "#071607"
CUR_BG = "#33ff33"
CUR_FG = "#000000"

# 反転表示色
REV_BG = "#e0e0e0"
REV_FG = "#000000"

FONT_FAMILY = "Courier"

OUTER_PAD = 8
HEADER_H  = 28
MARGIN_X  = 16
MARGIN_Y  = 42

MIN_FONT = 8

DEMO_MODE = False

REFRESH_INTERVAL_MS = 10
CURSOR_BLINK_MS     = 400
INPUT_POLL_MS       = 1


# ============================================================
# GPIO割り当て
# ============================================================

DATA_PINS      = [5, 6, 12, 13, 16, 19, 20, 21]
DATAREADY_PIN  = 24
RESET_PIN      = 23
BUSY_PIN       = None

DATAREADY_ACTIVE = GPIO.HIGH if GPIO_AVAILABLE else 1
RESET_ACTIVE     = GPIO.LOW  if GPIO_AVAILABLE else 0
BUSY_ACTIVE      = GPIO.HIGH if GPIO_AVAILABLE else 1

RESET_PULSE_SEC = 0.0001


# ============================================================
# GPIO受信
# ============================================================

class ParallelReceiver:
    def __init__(self):
        self.demo_data = []
        self.demo_pos = 0

        if GPIO_AVAILABLE and not DEMO_MODE:
            GPIO.setwarnings(False)
            GPIO.setmode(GPIO.BCM)

            for pin in DATA_PINS:
                GPIO.setup(pin, GPIO.IN)

            GPIO.setup(DATAREADY_PIN, GPIO.IN)

            GPIO.setup(
                RESET_PIN,
                GPIO.OUT,
                initial=self._inactive_level(RESET_ACTIVE)
            )

            if BUSY_PIN is not None:
                GPIO.setup(
                    BUSY_PIN,
                    GPIO.OUT,
                    initial=self._inactive_level(BUSY_ACTIVE)
                )
        else:
            self._prepare_demo()

    def _prepare_demo(self):
        demo_text = (
            "\x1b[2J"
            "\x1b[H"
            "CP/M VT100-LITE TERMINAL\r\n"
            "----------------------------------------\r\n"
            "GREEN CRT DEMO MODE\r\n"
            "\r\n"
            "Normal text output test.\r\n"
            "\x1b[7mREVERSE VIDEO TEST\x1b[0m\r\n"
            "1234567890 ABCDEFGHIJKLMNOPQRSTUVWXYZ\r\n"
            "\r\n"
            "Cursor move test...\r\n"
            "\x1b[10;10HHELLO VT100"
            "\x1b[12;1HLine clear test..."
            "\x1b[13;1H1234567890ABCDEFGHIJ"
            "\x1b[13;1H\x1b[K"
            "\x1b[15;1HBackspace test: ABC\x08\x08XY"
            "\x1b[17;1HUp/Down/Right/Left test"
            "\x1b[18;1H12345"
            "\x1b[A\x1b[20C***"
            "\x1b[20;1H\x1b[7mDone.\x1b[0m\r\n"
        )
        self.demo_data = [ord(ch) for ch in demo_text]

    def _inactive_level(self, active_level):
        return GPIO.LOW if active_level == GPIO.HIGH else GPIO.HIGH

    def set_busy(self, active: bool):
        if not GPIO_AVAILABLE or DEMO_MODE or BUSY_PIN is None:
            return

        GPIO.output(
            BUSY_PIN,
            BUSY_ACTIVE if active else self._inactive_level(BUSY_ACTIVE)
        )

    def pulse_reset(self):
        # RESET: H -> L -> H
        if not GPIO_AVAILABLE or DEMO_MODE:
            return

        GPIO.output(RESET_PIN, RESET_ACTIVE)
        time.sleep(RESET_PULSE_SEC)
        GPIO.output(RESET_PIN, self._inactive_level(RESET_ACTIVE))

    def read_bus(self) -> int:
        value = 0
        for bit, pin in enumerate(DATA_PINS):
            if GPIO.input(pin):
                value |= (1 << bit)
        return value

    def poll_byte(self):
        """
        DATAREADY が High なら即読む。
        読んだら RESET パルスを返してすぐ戻る。
        DATAREADY が Low になるのは待たない。
        """
        if not GPIO_AVAILABLE or DEMO_MODE:
            if self.demo_pos < len(self.demo_data):
                time.sleep(0.001)
                b = self.demo_data[self.demo_pos]
                self.demo_pos += 1
                return b
            return None

        if GPIO.input(DATAREADY_PIN) == DATAREADY_ACTIVE:
            self.set_busy(True)
            data = self.read_bus()
            self.pulse_reset()
            self.set_busy(False)
            return data

        return None

    def cleanup(self):
        if GPIO_AVAILABLE and not DEMO_MODE:
            GPIO.cleanup()


# ============================================================
# 高速行描画ターミナル
# ============================================================

class CRTTerminalFast:
    def __init__(self, root, receiver: ParallelReceiver):
        self.root = root
        self.receiver = receiver

        self.root.title(TITLE_TEXT)
        self.root.configure(bg=BG)
        self.root.attributes("-fullscreen", True)

        self.root.update_idletasks()
        self.screen_w = self.root.winfo_screenwidth()
        self.screen_h = self.root.winfo_screenheight()

        usable_w = self.screen_w - OUTER_PAD * 2 - MARGIN_X * 2 - 12
        usable_h = self.screen_h - OUTER_PAD * 2 - MARGIN_Y * 2 - HEADER_H - 12

        self.font_size = max(MIN_FONT, int((usable_h / ROWS) * 0.72))
        self.font = tkfont.Font(family=FONT_FAMILY, size=self.font_size)

        self.char_w = max(1, self.font.measure("M"))
        self.line_h = max(1, self.font.metrics("linespace"))

        while self.char_w * COLS > usable_w and self.font_size > MIN_FONT:
            self.font_size -= 1
            self.font = tkfont.Font(family=FONT_FAMILY, size=self.font_size)
            self.char_w = max(1, self.font.measure("M"))
            self.line_h = max(1, self.font.metrics("linespace"))

        self.crt_text_w = self.char_w * COLS
        self.crt_text_h = self.line_h * ROWS

        self.text_x = OUTER_PAD + MARGIN_X
        self.text_y = OUTER_PAD + MARGIN_Y

        self.canvas = tk.Canvas(
            root,
            width=self.screen_w,
            height=self.screen_h,
            bg=BG,
            highlightthickness=0,
            bd=0
        )
        self.canvas.pack(fill="both", expand=True)

        # 各セルは {"ch": "A", "rev": False}
        self.buffer = [[self._blank_cell() for _ in range(COLS)] for _ in range(ROWS)]
        self.line_cache = [None for _ in range(ROWS)]
        self.line_items = [[] for _ in range(ROWS)]

        self.cursor_x = 0
        self.cursor_y = 0
        self.cursor_visible = True
        self.blink_phase = True
        self.cursor_rect = None
        self.cursor_char = None

        self.state = "NORMAL"
        self.csi_buf = ""
        self.tvi_row = 0

        # 現在の文字属性
        self.attr_reverse = False

        self.dirty_lines = set(range(ROWS))
        self.cursor_dirty = True

        self._draw_static()
        self.refresh_lines(force_all=True)

        self.root.bind("<Escape>", self._on_escape)
        self.root.bind("<F11>", self._toggle_fullscreen)

        self.root.after(INPUT_POLL_MS, self.poll_input)
        self.root.after(REFRESH_INTERVAL_MS, self.refresh_task)
        self.root.after(CURSOR_BLINK_MS, self.blink_cursor)

    # --------------------------------------------------------
    # セル
    # --------------------------------------------------------

    def _blank_cell(self):
        return {"ch": " ", "rev": False}

    def _make_cell(self, ch=" ", rev=False):
        return {"ch": ch, "rev": rev}

    def _copy_cell(self, cell):
        return {"ch": cell["ch"], "rev": cell["rev"]}

    # --------------------------------------------------------
    # 画面まわり
    # --------------------------------------------------------

    def _on_escape(self, event=None):
        self.root.destroy()

    def _toggle_fullscreen(self, event=None):
        current = bool(self.root.attributes("-fullscreen"))
        self.root.attributes("-fullscreen", not current)

    def _draw_static(self):
        self.canvas.create_rectangle(
            OUTER_PAD, OUTER_PAD,
            self.screen_w - OUTER_PAD, self.screen_h - OUTER_PAD,
            outline=FRAME, width=2
        )

        self.canvas.create_text(
            OUTER_PAD + 12, OUTER_PAD + 10,
            anchor="w", fill=FRAME,
            font=(FONT_FAMILY, max(9, self.font_size // 2), "bold"),
            text=TITLE_TEXT
        )

        self.canvas.create_text(
            self.screen_w // 2, OUTER_PAD + 10,
            anchor="center", fill=DIM,
            font=(FONT_FAMILY, max(8, self.font_size // 2)),
            text=HOST_TEXT
        )

        self.canvas.create_text(
            self.screen_w - OUTER_PAD - 12, OUTER_PAD + 10,
            anchor="e", fill=DIM,
            font=(FONT_FAMILY, max(8, self.font_size // 2)),
            text=MODE_TEXT
        )

        crt_x0 = self.text_x - 6
        crt_y0 = self.text_y - 8
        crt_x1 = self.text_x + self.crt_text_w + 6
        crt_y1 = self.text_y + self.crt_text_h + 8

        self.canvas.create_rectangle(
            crt_x0, crt_y0, crt_x1, crt_y1,
            outline=DIM, width=1
        )

        y = crt_y0 + 1
        while y < crt_y1:
            self.canvas.create_line(
                crt_x0 + 1, y, crt_x1 - 1, y,
                fill=SCAN
            )
            y += 4

    # --------------------------------------------------------
    # バッファ管理
    # --------------------------------------------------------

    def _row_signature(self, row):
        return tuple((cell["ch"], cell["rev"]) for cell in self.buffer[row])

    def mark_line_dirty(self, row):
        if 0 <= row < ROWS:
            self.dirty_lines.add(row)

    def mark_all_dirty(self):
        self.dirty_lines = set(range(ROWS))
        self.cursor_dirty = True

    def _clear_row_items(self, row):
        for item in self.line_items[row]:
            self.canvas.delete(item)
        self.line_items[row] = []

    def _draw_row(self, row):
        self._clear_row_items(row)

        y = self.text_y + row * self.line_h
        x_base = self.text_x

        col = 0
        while col < COLS:
            rev = self.buffer[row][col]["rev"]
            start = col
            chars = []

            while col < COLS and self.buffer[row][col]["rev"] == rev:
                chars.append(self.buffer[row][col]["ch"])
                col += 1

            text = "".join(chars)
            x = x_base + start * self.char_w
            width = len(chars) * self.char_w

            if rev:
                rect = self.canvas.create_rectangle(
                    x, y, x + width, y + self.line_h,
                    fill=REV_BG, outline=""
                )
                txt = self.canvas.create_text(
                    x, y,
                    anchor="nw",
                    text=text,
                    fill=REV_FG,
                    font=self.font
                )
                self.line_items[row].extend([rect, txt])
            else:
                txt = self.canvas.create_text(
                    x, y,
                    anchor="nw",
                    text=text,
                    fill=FG,
                    font=self.font
                )
                self.line_items[row].append(txt)

    # --------------------------------------------------------
    # カーソル描画
    # --------------------------------------------------------

    def erase_cursor(self):
        if self.cursor_rect is not None:
            self.canvas.delete(self.cursor_rect)
            self.cursor_rect = None

        if self.cursor_char is not None:
            self.canvas.delete(self.cursor_char)
            self.cursor_char = None

    def draw_cursor(self):
        self.erase_cursor()

        if not self.cursor_visible or not self.blink_phase:
            return

        x0 = self.text_x + self.cursor_x * self.char_w
        y0 = self.text_y + self.cursor_y * self.line_h
        x1 = x0 + self.char_w
        y1 = y0 + self.line_h

        cell = self.buffer[self.cursor_y][self.cursor_x]
        ch = cell["ch"]

        # もとの属性と反対色にして見やすくする
        if cell["rev"]:
            fill_bg = FG
            fill_fg = BG
        else:
            fill_bg = CUR_BG
            fill_fg = CUR_FG

        self.cursor_rect = self.canvas.create_rectangle(
            x0, y0, x1, y1,
            fill=fill_bg,
            outline=""
        )

        self.cursor_char = self.canvas.create_text(
            x0, y0,
            anchor="nw",
            text=ch if ch != " " else " ",
            fill=fill_fg,
            font=self.font
        )

    def blink_cursor(self):
        self.blink_phase = not self.blink_phase
        self.cursor_dirty = True
        self.root.after(CURSOR_BLINK_MS, self.blink_cursor)

    # --------------------------------------------------------
    # 画面更新
    # --------------------------------------------------------

    def refresh_lines(self, force_all=False):
        rows = range(ROWS) if force_all else sorted(self.dirty_lines)

        for row in rows:
            sig = self._row_signature(row)
            if force_all or self.line_cache[row] != sig:
                self._draw_row(row)
                self.line_cache[row] = sig

        self.dirty_lines.clear()

        if self.cursor_dirty:
            self.draw_cursor()
            self.cursor_dirty = False

    def refresh_task(self):
        if self.dirty_lines or self.cursor_dirty:
            self.refresh_lines(force_all=False)

        self.root.after(REFRESH_INTERVAL_MS, self.refresh_task)

    # --------------------------------------------------------
    # 端末基本操作
    # --------------------------------------------------------

    def move_cursor(self, row, col):
        self.cursor_y = max(0, min(ROWS - 1, row))
        self.cursor_x = max(0, min(COLS - 1, col))
        self.cursor_dirty = True

    def clear_screen(self):
        for row in range(ROWS):
            for col in range(COLS):
                self.buffer[row][col] = self._blank_cell()

        self.move_cursor(0, 0)
        self.mark_all_dirty()

    def clear_line_from_cursor(self):
        row = self.cursor_y
        for col in range(self.cursor_x, COLS):
            self.buffer[row][col] = self._blank_cell()

        self.mark_line_dirty(row)
        self.cursor_dirty = True

    def clear_line_entire(self):
        row = self.cursor_y
        for col in range(COLS):
            self.buffer[row][col] = self._blank_cell()

        self.mark_line_dirty(row)
        self.cursor_dirty = True

    def scroll_up(self):
        self.buffer.pop(0)
        self.buffer.append([self._blank_cell() for _ in range(COLS)])
        self.mark_all_dirty()

    def carriage_return(self):
        self.cursor_x = 0
        self.cursor_dirty = True

    def line_feed(self):
        self.cursor_y += 1
        if self.cursor_y >= ROWS:
            self.scroll_up()
            self.cursor_y = ROWS - 1
        self.cursor_dirty = True

    def backspace(self):
        if self.cursor_x > 0:
            self.cursor_x -= 1
        self.cursor_dirty = True

    def tab(self):
        nxt = ((self.cursor_x // 8) + 1) * 8
        if nxt >= COLS:
            nxt = COLS - 1
        self.cursor_x = nxt
        self.cursor_dirty = True

    def put_char(self, ch):
        row = self.cursor_y
        col = self.cursor_x

        if 0 <= row < ROWS and 0 <= col < COLS:
            self.buffer[row][col] = self._make_cell(ch, self.attr_reverse)
            self.mark_line_dirty(row)

        self.cursor_x += 1
        if self.cursor_x >= COLS:
            self.cursor_x = 0
            self.cursor_y += 1
            if self.cursor_y >= ROWS:
                self.scroll_up()
                self.cursor_y = ROWS - 1

        self.cursor_dirty = True

    def clear_screen_keep_cursor(self):
        for row in range(ROWS):
            for col in range(COLS):
                self.buffer[row][col] = self._blank_cell()
        self.mark_all_dirty()
        self.cursor_dirty = True

    def clear_to_end_of_page(self):
        row = self.cursor_y
        for col in range(self.cursor_x, COLS):
            self.buffer[row][col] = self._blank_cell()
        self.mark_line_dirty(row)

        for r in range(row + 1, ROWS):
            for c in range(COLS):
                self.buffer[r][c] = self._blank_cell()
            self.mark_line_dirty(r)

        self.cursor_dirty = True

    def insert_line(self):
        row = self.cursor_y
        self.buffer.insert(row, [self._blank_cell() for _ in range(COLS)])
        del self.buffer[-1]
        self.cursor_x = 0
        self.mark_all_dirty()
        self.cursor_dirty = True

    def delete_line(self):
        row = self.cursor_y
        del self.buffer[row]
        self.buffer.append([self._blank_cell() for _ in range(COLS)])
        self.cursor_x = 0
        self.mark_all_dirty()
        self.cursor_dirty = True

    def _tvi_decode_pos(self, b):
        v = b & 0x7F
        if v < 32:
            return 0
        return v - 32

    # --------------------------------------------------------
    # VT100 CSI解析
    # --------------------------------------------------------

    def _parse_csi_params(self, s):
        if not s:
            return []

        out = []
        for part in s.split(";"):
            if part == "":
                out.append(None)
            else:
                try:
                    out.append(int(part))
                except ValueError:
                    out.append(None)
        return out

    def _handle_sgr(self, params):
        if not params:
            params = [0]

        for p in params:
            if p is None:
                p = 0

            if p == 0:
                self.attr_reverse = False
            elif p == 7:
                self.attr_reverse = True
            elif p == 27:
                self.attr_reverse = False
            else:
                # 1(太字),4(下線) などは今は無視
                pass

        self.cursor_dirty = True

    def handle_csi(self, final_char, param_str):
        params = self._parse_csi_params(param_str)

        if final_char == "A":
            n = params[0] if params and params[0] is not None else 1
            self.move_cursor(self.cursor_y - n, self.cursor_x)

        elif final_char == "B":
            n = params[0] if params and params[0] is not None else 1
            self.move_cursor(self.cursor_y + n, self.cursor_x)

        elif final_char == "C":
            n = params[0] if params and params[0] is not None else 1
            self.move_cursor(self.cursor_y, self.cursor_x + n)

        elif final_char == "D":
            n = params[0] if params and params[0] is not None else 1
            self.move_cursor(self.cursor_y, self.cursor_x - n)

        elif final_char in ("H", "f"):
            row = params[0] if len(params) >= 1 and params[0] is not None else 1
            col = params[1] if len(params) >= 2 and params[1] is not None else 1
            self.move_cursor(row - 1, col - 1)

        elif final_char == "J":
            mode = params[0] if params and params[0] is not None else 0

            if mode == 2:
                self.clear_screen()

            elif mode == 0:
                row = self.cursor_y

                for col in range(self.cursor_x, COLS):
                    self.buffer[row][col] = self._blank_cell()
                self.mark_line_dirty(row)

                for r in range(row + 1, ROWS):
                    for c in range(COLS):
                        self.buffer[r][c] = self._blank_cell()
                    self.mark_line_dirty(r)

                self.cursor_dirty = True

        elif final_char == "K":
            mode = params[0] if params and params[0] is not None else 0

            if mode == 0:
                self.clear_line_from_cursor()
            elif mode == 2:
                self.clear_line_entire()

        elif final_char == "m":
            self._handle_sgr(params)

    # --------------------------------------------------------
    # 1バイト処理
    # --------------------------------------------------------

    def feed_byte(self, b: int):
        ch = chr(b & 0xFF)

        if self.state == "NORMAL":
            if b == 0x1B:
                self.state = "ESC"
                return

            if b == 0x0D:
                self.carriage_return()
            elif b == 0x0A:
                self.line_feed()
            elif b == 0x08:
                self.backspace()
            elif b == 0x09:
                self.tab()
            elif b == 0x0C:
                self.clear_screen()
            elif b == 0x1A:
                self.clear_screen()
            elif b == 0x1E:
                self.move_cursor(0, 0)
            elif 0x20 <= b <= 0x7E:
                self.put_char(ch)

        elif self.state == "ESC":
            if ch == "[":
                self.state = "CSI"
                self.csi_buf = ""
            elif ch == "=":
                self.state = "TVI_ROW"
            else:
                # TeleVideo / TVI-925 系の基本制御
                if ch == "H":
                    self.move_cursor(0, 0)
                elif ch in ("*", "+", ",", ";", ":", "'", "E"):
                    self.clear_screen()
                elif ch in ("Y", "y"):
                    self.clear_to_end_of_page()
                elif ch in ("T", "t"):
                    self.clear_line_from_cursor()
                elif ch == "L":
                    self.insert_line()
                elif ch == "R":
                    self.delete_line()
                elif ch == "K":
                    self.clear_line_entire()

                # TVI系の属性らしいものを最低限対応
                elif ch in ("j", "m", "G"):
                    self.attr_reverse = True
                    self.cursor_dirty = True
                elif ch in ("k", "l", "d", "w"):
                    self.attr_reverse = False
                    self.cursor_dirty = True

                # 未対応
                elif ch in ("b", "(", ")", "<", ">", "v"):
                    pass

                self.state = "NORMAL"

        elif self.state == "TVI_ROW":
            self.tvi_row = self._tvi_decode_pos(b)
            self.state = "TVI_COL"

        elif self.state == "TVI_COL":
            col = self._tvi_decode_pos(b)
            self.move_cursor(self.tvi_row, col)
            self.state = "NORMAL"

        elif self.state == "CSI":
            if ch.isdigit() or ch == ";" or ch == "?":
                self.csi_buf += ch
            else:
                param_str = self.csi_buf.replace("?", "")
                self.handle_csi(ch, param_str)
                self.state = "NORMAL"

    # --------------------------------------------------------
    # 受信ポーリング
    # --------------------------------------------------------

    def poll_input(self):
        try:
            count = 0
            while count < 2048:
                b = self.receiver.poll_byte()
                if b is None:
                    break
                self.feed_byte(b)
                count += 1
        finally:
            self.root.after(INPUT_POLL_MS, self.poll_input)


# ============================================================
# メイン
# ============================================================

def main():
    root = tk.Tk()
    root.config(cursor="none")
    receiver = ParallelReceiver()
    _term = CRTTerminalFast(root, receiver)

    def on_close():
        receiver.cleanup()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()


if __name__ == "__main__":
    main()