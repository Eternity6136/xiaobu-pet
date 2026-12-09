# 小布猫 · xiaobu-pet

[![CI](https://github.com/Eternity6136/xiaobu-pet/actions/workflows/ci.yml/badge.svg)](https://github.com/Eternity6136/xiaobu-pet/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)

> 一只住在 Windows 桌面上的透明小猫。纯 Python + Pillow 手绘，没有一张精灵图，装完就能跑。

A tiny transparent desktop cat for Windows. The cat, the bubbles, the hearts and even the tray icon are
drawn procedurally with Pillow — no sprite sheets, just over 2k lines of Python.

![screenshot](docs/screenshot.png)

## 它能干什么

- **透明置顶**：逐像素 alpha 的分层窗口，边缘柔和，透明处**不挡鼠标点击**
- **会看你**：眼珠跟着鼠标转，鼠标靠近就盯着你
- **能摸**：单击摸头冒爱心；鼠标在头顶停 1 秒也会自动呼噜
- **能拎**：按住拖动，它会歪着被拎走，松手落地
- **会偷懒**：闲置 2.5 分钟自己打盹冒 `z`，动一下鼠标就醒
- **会管你**：每 45 分钟提醒喝水、深夜劝你睡觉（都可以关）
- **能陪你专注**：右键「开始专注」，番茄钟跑起来脚下有个进度环，到点冒爱心喊你休息
- **不挡路**：托盘菜单里一键「鼠标穿透」，它就变成纯装饰
- **能换装**：奶油橘 / 深橘 / 黑猫 / 灰猫四套毛色，滚轮或菜单缩放 0.6~1.6 倍

## 快速开始

需要 Windows 10/11 + Python 3.9+。

```bash
pip install pillow
git clone https://github.com/Eternity6136/xiaobu-pet.git
cd xiaobu-pet
pip install -e .          # 可选但推荐：装完在任何目录都能 python -m xiaobu_pet
python -m xiaobu_pet
```

也可以双击 `start_pet.bat`（无控制台窗口，开机自启也用它），或者装成命令：

```bash
pip install .
xiaobu-pet
```

**想随手开关？** 把仓库里的 `开关小猫.bat` 复制到桌面（或右键固定到任务栏）：
没启动时双击它就启动，已经在跑就隐藏/显示。脚本会先自检包有没有装好，没装会直接告诉你命令。
建议先 `pip install -e .`，这样开关脚本放在桌面也能找到程序。命令行同样有：

```bash
python -m xiaobu_pet --toggle    # 开/关（没在跑就启动）
python -m xiaobu_pet --status    # 看看它在不在
python -m xiaobu_pet --pomodoro  # 起来就开始一个番茄钟
```

第一次运行会在根目录生成 `config.json`，之后所有改动都会记在里面。

## 操作

| 操作 | 效果 |
| --- | --- |
| 左键单击 | 摸头（冒爱心 + 说一句话） |
| 左键双击 | 原地跳一下 |
| 按住拖动 | 把猫拎走，松手落地 |
| 鼠标停在头顶 1 秒 | 自动呼噜（25 秒冷却） |
| 右键点猫 | 猫的菜单（番茄钟、喝水提醒、换形象、换毛色、穿透…） |
| **`Ctrl+Alt+P`** | **一键开关（显示 / 隐藏）**，全局生效，不用切窗口 |
| **`Ctrl+Alt+O`** | **鼠标穿透开关**（开了之后点不到猫，用这个或托盘图标关掉） |
| **`Ctrl+Alt+Q`** | **一键退出** |
| 双击 `开关小猫.bat` / 桌面开关 | 没开就启动，开着就显示/隐藏（最省事的那个“按钮”） |
| 左键点托盘图标 | 同样是开关（点一下藏起来，再点一下回来） |
| 右键点托盘图标 | 托盘菜单（穿透、开机自启、退出…） |
| 滚轮 | 缩放（部分输入法/窗口抢焦点时可能不灵，用菜单也一样） |

> 开了「鼠标穿透」之后就点不到猫了 —— 这是有意的（让它变成纯装饰）。要恢复按 `Ctrl+Alt+O`，
> 或右键托盘图标点一次「鼠标穿透」。穿透状态不会写进配置文件，重启就自动恢复。
> 快捷键在 `config.json` 里可改，留空就不注册（例如 `"toggle": ""`）。

## 配置

`config.json` 里常用的几项：

| 键 | 默认 | 说明 |
| --- | --- | --- |
| `theme` | `"cream"` | 毛色：`cream` / `orange` / `black` / `gray` |
| `scale` | `0` | 缩放，0 = 按屏幕自动（2K 以上自动放大） |
| `click_through` | `false` | 启动就完全穿透 |
| `sleep_after_seconds` | `150` | 鼠标静止多久开始打盹 |
| `chat_interval_minutes` | `[7, 13]` | 随机搭话的间隔区间 |
| `water_reminder_minutes` | `45` | 喝水提醒间隔，`0` 关闭 |
| `night` | `{"start": 23, "end": 5}` | 夜间时段只说“早点睡” |
| `pomodoro` | `{"focus_minutes": 25, "break_minutes": 5, "auto_break": true}` | 番茄钟时长与是否自动进休息 |
| `skin` | `""` | 自定义形象名（`skins/` 里的），空 = 手绘版 |
| `hotkeys` | `{"toggle": "Ctrl+Alt+P", "quit": "Ctrl+Alt+Q", "through": "Ctrl+Alt+O"}` | 全局快捷键，必须带修饰键；留空则关闭 |
| `lines` | 见文件 | 所有台词，按场景分组，随便改 |

台词是纯文本数组，加一句就行：

```json
{
  "lines": {
    "idle": ["喵～", "写代码记得存盘。", "这段真的不需要注释吗？"]
  }
}
```

配置坏了也不会崩：解析失败自动回落到默认值，缺的键用默认值补全（所以升级版本不会写坏你的配置）。

## 换形象

**换成自己的图**：把 PNG 丢进 `skins/`，然后右键 →「换个形象」里选它。

| 单图 | 分状态 |
| --- | --- |
| `skins/我的猫.png` | `skins/我的猫/idle.png`、`happy.png`、`sleep.png`、`drag.png` |

- 自动裁透明边、等比缩放到 200×205 以内、脚底对齐、水平居中，所以什么样比例的图都能用
- 分状态时缺哪张就拿 `idle.png` 顶替；只有一张图也能玩（会借用通用的挤压/摆动/倾斜动画）
- 仓库里带了个示例 `skins/示例兔子.png`（就是上图那只），可以直接试

![sample skin](docs/sample_skin.png)

**改手绘猫的配色**：猫的每一根线都是代码画的，动 `xiaobu_pet/art.py` 顶部的 `THEMES`：

```python
"black": dict(fur=(98, 94, 104), fur_dk=(76, 72, 82), cream=(232, 228, 236),
              pink=(232, 140, 158), eye=(240, 206, 96), outline=(32, 30, 38))
```

想加一套自己的毛色，往 `THEMES` 里塞一条，再把 `THEME_ORDER` 补上即可。

| 奶油橘（默认） | 黑猫 |
| --- | --- |
| ![cream](docs/preview.png) | ![black](docs/preview_black.png) |

## 常见问题

**托盘图标找不到？**
Windows 11 默认把新图标折叠进任务栏的 `︿` 里。去 *设置 → 个性化 → 任务栏 → 其他系统托盘图标*，
把「小布猫」打开即可；打开之后可以直接拖到任务栏常驻区。图标不在也不影响用——`Ctrl+Alt+P`
照样能开关，桌面上的 `开关小猫.bat` 也是。

**快捷键按了没反应？**
三种可能，按顺序排查：

1. **程序没在跑**。用 `python -m xiaobu_pet --status` 看，或双击桌面开关。
2. **组合键被别的软件占了**（输入法、显卡驱动、截图工具都爱抢 `Ctrl+Alt+字母`）。
   程序会自己换备用键：`P → F9`、`O → F8`、`Q → F10`，右键菜单里显示的就是**当前实际生效**的键。
3. **想换回顺手的组合**：改 `config.json` 里的 `hotkeys`，必须带至少一个修饰键，留空则不注册。

**不小心开了「鼠标穿透」，点不到猫了？**
按 `Ctrl+Alt+O`（被占用时是备用键，看菜单），或右键托盘图标点一次「鼠标穿透」。
穿透状态**不会**写进配置，重启也会自动恢复。

**双击桌面开关闪一下就没了 / 提示 `cannot import xiaobu_pet`？**
说明这个 Python 里没装包。进到项目目录，装一次：

```bash
cd <你的项目目录>
python -m pip install -e .
```

装完在任何目录都能用 `python -m xiaobu_pet`，桌面开关也就找到了。

**换了形象却显示成一个方块？**
这张图没有透明背景。桌面挂件是逐像素透明的，不透明的地方就是实心方块。
用图片工具把背景抠掉、存成 PNG 再丢进 `skins/` 即可。

**改了 `config.json` 没生效？**
配置只在启动时读一次，改完重启小猫。反过来不用担心：程序退出时只回写
`scale` / `theme` / `skin` 三项，你手改的台词、间隔不会被覆盖。

**怎么让它安静待着、别到处走？**
把 `sleep_after_seconds` 调小（比如 `30`），鼠标一停它就打盹，不再溜达。
不想被打扰还可以把 `water_reminder_minutes` 设成 `0` 关掉喝水提醒。

**能不能别乱说话？**
把 `chat_interval_minutes` 调大，比如 `[600, 600]` 就是十小时才自言自语一句；
你点它、摸它时的回应不受影响。

**能开两只吗？**
不能，单实例。第二只会直接退出（控制台里提示「小布猫已经在跑了」）。

**它会不会偷看屏幕 / 联网？**
代码里没有任何网络请求，只读鼠标坐标（`GetCursorPos`）判断你动没动。
唯一一次截图是 `--selftest` 自检模式，存到本地 `selftest_screen.png`，日常运行不截屏。

**出问题了看哪里？**
同目录的 `pet.log`（启动/退出/托盘/热键结果）和 `pet-crash.log`（崩溃栈）。

**怎么彻底卸载？**

1. 右键 → 退出（先关掉菜单里的「开机自启」）
2. `python -m pip uninstall xiaobu-pet`
3. 删掉项目目录

## 开发

```
xiaobu_pet/
├── art.py      画画：猫、气泡、爱心、托盘图标（3 倍超采样 + LRU 缓存）
├── skin.py     自定义形象：归一化 PNG、按状态取图、算屏幕留白
├── brain.py    行为：纯逻辑状态机，不碰窗口，可直接单测
├── win32.py    Win32 封装：分层窗口、原生菜单、托盘、开机自启
├── app.py      粘合：窗口 + 渲染 + 鼠标交互
├── config.py   配置合并/读写
└── cli.py      命令行入口
```

```bash
pip install -e ".[dev]"
python -m unittest discover -s tests -v     # 40 个用例，全部离屏运行
python tools/preview.py                     # 重新生成 docs/preview.png
python tools/bench.py                       # 跑分：每帧耗时 + 内存
```

当前实测（2880×1800，缩放 1.25x）：静止 1.3 ms/帧、行走 1.3 ms/帧；内存空闲约 35 MB，缓存热起来约 55 MB。
静止时帧率降到 25 fps，动起来才 40 fps —— 桌面挂件不该抢 CPU。

### 打一个 exe

```bash
pip install pyinstaller
pyinstaller -F -w -n xiaobu-pet --icon xiaobu_pet/assets/icon.ico -m xiaobu_pet
```

## 一些实现上的选择

- **不用 Electron**：一个桌面挂件不值得吃掉 200 MB 内存。
- **没有精灵图**：整只猫是 Pillow 画出来的，换毛色只是换一组 RGB；
  仓库里的 PNG 只有文档截图和那张示例形象，没有一帧动画贴图。
- **分层窗口而不是 `-transparentcolor`**：颜色键透明会在边缘留一圈彩边，逐像素 alpha 才干净。
- **半透明细节走独立图层**：直接往 RGBA 上画半透明颜色是“替换”而不是“混合”，深色壁纸上会变成洞。
- **bob 用贴图位移**：上下浮动不进精灵缓存键，缓存命中率才撑得住。
- **自定义形象走同一套锚点**：不管图多大，都归一化到「脚底对齐、水平居中」的 240×220 画布，
  气泡、留白、拖动这些逻辑一行都不用改。

## 平台

只支持 Windows（用到了 `UpdateLayeredWindow`、托盘、注册表自启）。macOS / Linux 的窗口透明机制完全不同，没做适配。

## License

[MIT](LICENSE)
