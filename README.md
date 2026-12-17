# Raspberry Pi CP/M Terminal

**A retro green-screen terminal for a real Z80 CP/M computer.**

実機のZ80 CP/MコンピューターのためのグリーンCRT風端末。

![Python](https://img.shields.io/badge/Python-3-3776AB) ![Raspberry Pi](https://img.shields.io/badge/Raspberry%20Pi-Zero%202%20W-A22846) ![Display](https://img.shields.io/badge/Display-80x24-228B22) ![Interface](https://img.shields.io/badge/Interface-8--bit%20parallel-555555)

**Jun Watanabe / 渡辺 潤**

## Overview / 概要

Raspberry Pi Zero 2 Wを使用した自作CP/Mシステム用の出力コンソールです。Centronics方式の8ビットパラレルインターフェースとD-FFによるハンドシェイクを採用し、実機から受信した文字を80×24文字のグリーンCRT風画面に表示します。

A display terminal for a homebuilt Z80 CP/M system, implemented on a Raspberry Pi Zero 2 W. It receives characters through a Centronics-style 8-bit parallel interface with a D-type flip-flop handshake and renders them on an 80-column, 24-row green CRT-style display.

## System Architecture / システム構成

```text
+-------------------+       8-bit parallel bus
| Z80 CP/M Computer | ----------------------------+
+-------------------+                             |
          | STROBE                                v
          v                             +--------------------+
+-------------------+    DATA READY     | Raspberry Pi       |
| D-FF Handshake    | ----------------> | Zero 2 W           |
| 74HC74            | <---------------- | Python / Tkinter   |
+-------------------+       RESET       +--------------------+
                                                  |
                                                  v
                                        +--------------------+
                                        | 80 x 24 Display    |
                                        | Green CRT Style    |
                                        +--------------------+
```

Conceptual diagram; refer to the supplied schematic for electrical connections. / 概念図です。実際の配線は付属の回路図を参照してください。

## Features / 主な機能

- 80 × 24 character display / 80桁×24行の文字表示
- Green CRT-style rendering / グリーンCRT風表示
- Selected TVI-925 and VT100 escape sequences / 一部の端末制御シーケンスに対応
- Cursor positioning, blinking, scrolling and reverse video / カーソル移動・点滅・スクロール・反転表示
- Line insertion and deletion / 行の挿入・削除
- Full-screen mode (F11) / 全画面表示
- Built-in demonstration mode / 内蔵デモモード

This is a display-oriented terminal, not a complete TVI-925 or VT100 emulator. The supplied program does not transmit keyboard input to the host.

本プログラムは出力コンソールであり、TVI-925やVT100の完全互換を保証するものではありません。ホストへのキーボード入力送信機能は含まれていません。

## Tested CP/M Software / 動作実績

The following applications were listed as tested in the original project documentation. / オリジナルのプロジェクト資料に記載された動作実績です。

| Application | Category / 用途 |
|---|---|
| TE Editor | Text editor / テキストエディタ |
| MBASIC | BASIC interpreter / BASICインタプリタ |
| Zork | Text adventure / アドベンチャーゲーム |
| Rogue | Dungeon adventure / ダンジョン探索ゲーム |
| Multiplan 1.06 | Spreadsheet / 表計算 |

These applications are not distributed with this repository. / これらのアプリケーションは同梱していません。

## Hardware / ハードウェア

- Raspberry Pi Zero 2 W
- 74HC74 D-type flip-flop
- Parallel interface circuit / パラレルインターフェース回路
- Display connected to the Raspberry Pi / ラズパイに接続したディスプレイ

### GPIO Assignment / GPIO割り当て

BCM numbering is used throughout. / GPIO番号はBCM番号です。

| Signal | BCM GPIO | Physical pin | Direction (Pi) |
|---|---:|---:|---|
| D0 | 5 | 29 | Input |
| D1 | 6 | 31 | Input |
| D2 | 12 | 32 | Input |
| D3 | 13 | 33 | Input |
| D4 | 16 | 36 | Input |
| D5 | 19 | 35 | Input |
| D6 | 20 | 38 | Input |
| D7 | 21 | 40 | Input |
| DATA READY | 24 | 18 | Input, active HIGH |
| RESET | 23 | 16 | Output, active LOW |

The software reads the bus when DATA READY is high and returns an active-low RESET pulse (nominally 100 µs). The optional BUSY GPIO is disabled in the supplied configuration.

DATA READYがHighになるとデータを読み込み、LowアクティブのRESETパルス（設定値100 µs）を返します。BUSY用GPIOは標準設定では無効です。

**Electrical caution / 接続時の注意:** Raspberry Pi GPIO uses 3.3 V logic and is not 5 V tolerant. Use appropriate level conversion, verify the flip-flop supply voltage and logic thresholds, and connect a common ground before applying power. Do not connect 5 V signals directly to GPIO.

Raspberry PiのGPIOは3.3 Vロジックであり、5 V耐性はありません。適切なレベル変換を行い、D-FFの電源電圧と論理しきい値を確認し、GNDを共通にしてください。5 V信号をGPIOへ直接入力しないでください。

## Getting Started / 起動方法

On Raspberry Pi OS with a graphical desktop, install the dependencies if needed. / Raspberry Pi OSのデスクトップ環境で、必要に応じて依存パッケージを導入します。

```bash
sudo apt update
sudo apt install python3-tk python3-rpi.gpio
```

Download or clone the repository and start the terminal from a desktop session. / リポジトリを取得し、デスクトップ環境のターミナルから起動します。

```bash
git clone https://github.com/pxl11135/raspi-cpm-terminal.git
cd raspi-cpm-terminal
python3 console3_tvi925.py
```

### Demo Mode / デモモード

To try the display without a CP/M host, set the following constant in `console3_tvi925.py`:

CP/M実機なしで表示を試す場合は、ソース内の以下の設定を変更します。

```python
DEMO_MODE = True
```

The built-in demo also runs automatically when the RPi.GPIO import fails. A graphical environment and Tkinter are still required. Set `DEMO_MODE = False` for real hardware operation with a working GPIO library.

RPi.GPIOを読み込めない場合も自動的にデモモードになります。Tkinterとグラフィカル環境は必要です。実機接続時はGPIOライブラリを利用できる状態で `DEMO_MODE = False` に戻してください。

## Repository Contents / ファイル構成

| File | Description / 内容 |
|---|---|
| `console3_tvi925.py` | Terminal software / 端末ソフトウェア |
| `ラズパイインターフェース回路.pdf` | Interface schematic / インターフェース回路図 |
| `README.md` | Project documentation / プロジェクト説明 |
| `LICENSE` | MIT License / MITライセンス |

## Related Project / 関連プロジェクト

- [CP/M 2.2 Z80 FDD System](https://github.com/pxl11135/cpm22-z80-fdd) — BIOS, boot ROM and utilities for the homebuilt CP/M computer.

## License / ライセンス

Copyright (c) 2026 Jun Watanabe

著者オリジナルのソースコードはMITライセンスで公開します。
詳細は [LICENSE](LICENSE) を参照してください。

第三者のソフトウェアやライブラリは、それぞれのライセンス条件に従います。

The author's original source code is released under the MIT License.
See [LICENSE](LICENSE) for details.

Third-party software and libraries remain subject to their respective license terms.

## AI Assistance / AIの活用

本プロジェクトでは、ソフトウェア開発、コードの検討および技術資料の整理に生成AI（ChatGPT）を補助ツールとして活用しています。

Generative AI (ChatGPT) has been used as an assistance tool for software development, code review and technical documentation.
