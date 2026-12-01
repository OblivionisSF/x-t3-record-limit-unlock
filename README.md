# X-T3 录制时长限制破解

[English](README.en.md) | **中文**

通过相机**服务模式（jig）USB 接口**修改机身配置数据（`cfgdata`），解除富士 **X‑T3** 的
20 / 30 分钟电影录制上限。

**不刷固件。** 只改配置区里的 48 个字节，每次写入前自动备份。

**实测机型：** X‑T3，固件 5.11。倒计时从 `19:59 / 29:59` 变为 `2:00:00`，录制可超过原上限。

---

## 原理

录制上限**不在固件镜像里**，而在相机每台机器独立的配置数据中（4,718,592 字节，开机时映射到 RAM 的 `0x3E68000`）：

| 项目 | 值 |
|---|---|
| 偏移 | `0x8E4D` |
| 格式 | 24 × little‑endian **u16，单位秒**，每个电影模式一项 |
| 原厂值 | `1198 1200 1797 1799 1799 1797` × 4 组（19:58 / 20:00 / 29:57 / 29:59） |
| 修改值 | `7200` × 24（2 小时） |

相机开机时读取这张表，所以改表就等于改上限。**热保护是独立机制，完全没有改动**——相机仍然会在过热时警告并中止录制。

> X‑T4 上有同一张表、同一个偏移；本工具参考了 fujiflake 的 X‑T4 工具，并复用了 `fffw` 的 jig 库。

---

## 流程图

```mermaid
flowchart LR
    A[服务模式<br/>快门+上方向键] --> B[info]
    B --> C[dump<br/>全量备份]
    C --> D[peek 0x8E4D]
    D --> E[patch 7200<br/>--wait 90]
    E --> F[拔电池<br/>冷启动]
    F --> G[验证倒计时<br/>实拍 &gt; 20/30 分钟]
```

完整流程图、写入时序图、故障排查树和检查清单：
**[docs/FLOW.md](docs/FLOW.md)**（英文版：[docs/FLOW.en.md](docs/FLOW.en.md)）

---

## 环境要求

- Python 3.9+
- `pip install libusb1`
- **USB 数据线**（不是充电线），插电脑的 **USB‑A** 口
- Windows：需要给 `04CB:FF80` 装 WinUSB 驱动（用 [Zadig](https://zadig.akeo.ie/) 装一次）
- Linux：用 `fffw` 项目的 udev 规则，或以 root 运行

---

## 步骤 1 — 进入服务模式

1. 相机**关机**，插好 USB 线
2. **按住快门键 + 上方向键**
3. 保持按住，把相机**开机**
4. 继续按住约 2–5 秒

成功标志：**屏幕黑屏 + 橙色指示灯亮**。

> 如果灯闪两下就灭、或 Zadig 里看不到设备：换一个 USB‑A 口、换一根数据线，并延长按住时间。

## 步骤 2 — 装驱动（Windows，只需一次）

打开 Zadig → `Options → List All Devices` → 选中 **04CB / FF80** → 目标驱动选 **WinUSB** →
点 `Install Driver`。

## 步骤 3 — 检查连接

```bash
cd x-t3-record-limit-unlock
python xt3_cfg.py info
```

正常输出：

```
device: {'product': 'X-T3', 'fw': '2.58', 'vendor': 'FUJIFILM'}
cfg size: 4,718,592 bytes   max rw: 256
```

## 步骤 4 — 备份配置（只读）

```bash
python xt3_cfg.py dump cfg.bin
```

导出完整的 4.7 MB 配置区。**务必保留这个文件**——它是全量备份。

写入前可以先检查上限表：

```bash
python xt3_cfg.py find cfg.bin      # 在 dump 里扫描类似上限表的位置
python xt3_cfg.py peek 0x8E4D       # 直接读相机里的 24 个值
```

## 步骤 5 — 写入

```bash
python xt3_cfg.py patch 0x8E4D 7200 --wait 90
```

- 把 24 个值全部写成 `7200`；
- 回读并校验；
- 请求相机把配置保存到 EEPROM；
- **等待 90 秒**让 EEPROM 写完。

> **等待期间不要断电。** X‑T3 上 5 秒不够——写入会被打断，下次开机会恢复原值。

## 步骤 6 — 冷启动生效

1. 相机关机
2. **拔掉电池，等约 10 秒**
3. 装回电池，正常开机

配置只在冷启动时才会从 EEPROM 重新加载。

## 步骤 7 — 验证

- 电影模式，4K 59.94P：倒计时应显示约 `2:00:00`（或 `119:59`）
- `python xt3_cfg.py peek 0x8E4D` 应输出 `7200 7200 ...`
- 实拍超过 20 / 30 分钟——应该能一直录到相机的热保护为止

---

## 恢复原厂

原厂 24 个值：

```
1198 1200 1797 1799 1799 1797
1198 1200 1797 1799 1799 1797
1797 1799 1797 1799 1799 1797
1797 1799 1797 1799 1799 1797
```

把这张表写回 `0x8E4D` 即可（同样走 `patch` 流程）；也可以写回 `backups/` 里的 48 字节备份，
或者直接用 `cfg.bin` 恢复整个配置区。

**恢复出厂设置**会把配置重写为默认值，上限会回来。

---

## 注意事项

- **热保护没有被改动。** 长时间录制仍会出现黄色温度计警告，到达热限时相机会中止录制并回到待机——这是预期行为。
- **USB‑C 是充电口，不是供电口。** 录制时放电快于充电（电池发热还会让充电降流）。长时间录制建议用假电池 + 直流电源，或电池手柄。
- **固件升级**一般会保留 `cfgdata`，但升级后建议跑一次 `peek`；如果值回到原厂，重新应用补丁。
- 5.11 固件**不再按 4 GB 分割文件**，长录制是单个文件。

---

## 安全说明

- 只改 48 字节配置数据，不碰固件、不碰 bootloader、不碰 SD 卡；
- 写入走的是相机自己的服务模式命令（工厂校准用的同一套接口）；
- 写入前有全量配置备份和 48 字节小备份；
- 主要风险是 EEPROM 写入过程中断电——请用满电电池，并等满 90 秒。

**使用风险自负。** 本项目为非官方工具，与富士无关。

---

## 仓库结构

```
.
├─ xt3_cfg.py              工具：info / dump / find / peek / patch
├─ fffw/ff80/              jig 模式 USB 库（内置，MIT）
├─ docs/
│  ├─ FLOW.md              流程图、排查、清单（中文）
│  ├─ FLOW.en.md           同上，英文
│  ├─ TECHNICAL.md         逆向技术记录（中文）
│  └─ TECHNICAL.en.md      同上，英文
├─ LICENSE                 MIT
└─ NOTICE.md               第三方归属
```

## 致谢

- [Reddit 原帖：A tool to remove the 30 minute record limit (X‑T4)](https://www.reddit.com/r/FujifilmX/comments/1xdh3xu/a_tool_to_remove_the_30_minute_record_limit_xt4/)
  —— fujiflake 的 X‑T4 录制限制工具（以 zip 形式发布，没有 GitHub 仓库），最早指出 `cfgdata` 表和偏移；
- [`tiredboffin/fffw`](https://github.com/tiredboffin/fffw) —— `ff80` jig 模式库（MIT），内置在 `fffw/ff80`；
- `docs/TECHNICAL.md` 记录了走到这一步的固件逆向过程，包括走过的弯路。

## 许可证

MIT —— 见 [LICENSE](LICENSE)。第三方组件保留其原有许可证，见 [NOTICE.md](NOTICE.md)。
