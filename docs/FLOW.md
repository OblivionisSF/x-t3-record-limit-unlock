# 操作流程与故障排查

[English](FLOW.en.md) | **中文**

> ⚠️ 本项目由 AI 辅助生成。修改 cfgdata 有风险，务必先做全量备份，并阅读 README 的
> 「安全说明与风险提示」。

---

## 1. 端到端流程

```mermaid
flowchart TD
    A[相机关机 + USB-A 数据线] --> B[按住 快门+上方向键，再开机]
    B --> C{黑屏 + 橙色指示灯?}
    C -- 否 --> C1[换 USB-A 口 / 数据线<br/>按住更久 / 关机重试]
    C1 --> B
    C -- 是 --> D[Zadig: 给 04CB:FF80 装 WinUSB]
    D --> E["python xt3_cfg.py info"]
    E --> F{product = X-T3?}
    F -- 否 --> F1[检查线材/驱动<br/>关掉 Tether App 等占用程序]
    F1 --> E
    F -- 是 --> G["python xt3_cfg.py dump cfg.bin<br/>（4.7 MB 全量备份）"]
    G --> H["python xt3_cfg.py peek 0x8E4D"]
    H --> I{是 1198 / 1200 / 1797 / 1799?}
    I -- 否 --> I1[可能已改过或布局不同<br/>先停下检查，不要写]
    I -- 是 --> J["python xt3_cfg.py patch 0x8E4D 7200 --wait 90"]
    J --> K[等待 90 秒，不要断电]
    K --> L[关机，拔电池 10 秒]
    L --> M[正常开机]
    M --> N{4K60p 倒计时 ≈ 2:00:00?}
    N -- 否 --> N1[重进服务模式 peek 0x8E4D<br/>值回退 → 延长等待重试]
    N1 --> H
    N -- 是 --> O[实拍 > 20/30 分钟确认]
```

**要点：**

1. 服务模式 = 关机、插线、按住快门+上方向键、开机、保持 2–5 秒；
2. 先 `dump` 做全量备份，再 `peek` 确认原厂值；
3. `patch` 后必须等 **90 秒**，然后**拔电池冷启动**；
4. 最后看 4K60p 倒计时并实拍验证。

---

## 2. 为什么有效 —— 开机数据流

```mermaid
flowchart LR
    EEP[("EEPROM<br/>cfgdata 4,718,592 B")] -->|开机 memcpy| RAM["RAM<br/>0x3E68000"]
    RAM --> GET["配置读取<br/>get_config_byte(id) / get_config_word(id)"]
    GET --> MOV["电影模块<br/>上限表 id = 0x8E4D"]
    MOV --> UI["倒计时 / 停止计时器"]
    subgraph 未改动
        THERM["热管理<br/>CPUTEMP / EXTETEMP / PWBTEMP / BATTTEMP 上限"]
    end
```

相机启动时把 cfgdata 从 EEPROM 拷到 RAM（`0x3E68000`），各模块用“偏移”当 ID 去读。
录制上限就是 `0x8E4D` 处的 24 个 u16。热管理是另一套逻辑，本工具不碰。

---

## 3. 写入事务时序

```mermaid
sequenceDiagram
    participant PC as PC (xt3_cfg.py)
    participant FW as 相机固件
    participant RAM as cfgdata RAM 副本
    participant EEP as EEPROM
    PC->>FW: write_config_data(0, 0x8E4D, 7200×24)
    FW->>RAM: 修改 48 字节
    PC->>FW: read_config_data(0, 0x8E4D, 48)
    FW-->>PC: 7200 ...（回读校验）
    PC->>FW: app80 命令 0x22（保存）
    FW-->>PC: 0x22 0x00 受理
    Note over FW,EEP: EEPROM 实际写入约需 90 秒
    PC->>PC: 等待 90 秒
    Note over PC: 关机，拔电池 10 秒
    EEP->>RAM: 冷启动重新加载配置
```

**关键点：**

- 写入只改 RAM，回读只能证明 RAM 改了；
- `save` 返回 OK 只代表“受理”，不代表已落盘；
- EEPROM 写入约 90 秒，中途断电会回退；
- 必须拔电池冷启动才会重新加载。

---

## 4. 故障排查

```mermaid
flowchart TD
    T1{xt3_cfg.py info<br/>找不到相机} --> T1a[确认服务模式：黑屏 + 橙灯]
    T1a --> T1b[Zadig 能看到 04CB:FF80 吗?]
    T1b -- 否 --> T1c[换 USB-A 口 / 数据线<br/>按住更久]
    T1b -- 是 --> T1d[安装 WinUSB 驱动]
    T1d --> T1e[关掉 Tether App / X Acquire / Capture One]
    T1e --> T1f[重试 info]

    T2{写入后倒计时没变} --> T2a[peek 0x8E4D]
    T2a --> T2b{值是 7200 吗?}
    T2b -- 否 --> T2c[保存被打断<br/>重试 patch，等 90 秒，再拔电池]
    T2b -- 是 --> T2d[拔电池了吗?<br/>必须冷启动]
    T2d --> T2e[确认看的是 4K 59.94P<br/>1080/4K30 本来就是 29:59]

    T3{录制中出现黄色温度计} --> T3a[热警告，正常现象<br/>录制继续]
    T3a --> T3b[到达热限时相机会存盘并停止<br/>这是设计行为]
```

### 常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| `camera not found` | 没进服务模式，或缺 WinUSB 驱动 | 重进服务模式，用 Zadig 装驱动 |
| 灯闪两下就灭、设备管理器无变化 | USB‑C to C 线或 hub | 换 USB‑A 口 + USB‑A→C 数据线 |
| `save: OK` 但重启后值回退 | 保存被打断（等待不足 90 秒） | 重试 `patch ... --wait 90`，再拔电池 |
| 倒计时没变但 `peek` 是 7200 | 没拔电池冷启动 | 拔电池 10 秒再开机 |
| 1080 还是 29:59 | 该模式原厂就是 30 分钟 | 看 `peek`；原来 19:59 的是 4K60p |
| 黄色温度计 | 热警告（正常） | 录制继续；到热限自动停止 |
| 插着 USB‑C 还在掉电 | USB‑C 是充电不是供电 | 长时间录制用假电池 + 直流电源 |

---

## 5. 上机检查清单

- [ ] 电池满电、USB‑A 数据线、直插主板（不用 hub）
- [ ] 服务模式已确认（黑屏 + 橙灯）
- [ ] `info` 显示 `X-T3`
- [ ] `dump cfg.bin` 已保存到安全位置（含序列号，**不要公开**）
- [ ] `peek 0x8E4D` 显示原厂值 1198/1200/1797/1799
- [ ] `patch 0x8E4D 7200 --wait 90` 完成，`save: OK`
- [ ] 关机、拔电池 10 秒、开机
- [ ] 4K60p 倒计时 ≈ 2:00:00
- [ ] 长时间实拍验证通过
- [ ] 已知恢复方式（`backups/` + `cfg.bin` + 原厂值表）
