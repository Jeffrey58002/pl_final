# 第一波實作與資料流

本實作先核對兩份 README 指定 commit，採獨立撰寫的小型程式；未搬入整份作者程式。來源與授權調查見 evidence/SOURCES.md。

- A：32-bit `st.global.cg; membar.gl; membar.gl; ld.global.cg`。
- B：A 的兩個 membar 中插入 `discard.global.L2 [target],128`。
- C：default 64-bit `st.u64`，以指標閉合迴圈完成四次相依 `st.u64 [current+8],current; ld.u64 current,[current]`，最後 `ld.global.cg.u64`。
- D：C 的最後讀取前直接插入 discard；無額外 fence。
- 四個 kernel 各以一 block、一 thread 啟動，條件在 host 分派，不在核心依標籤分支。鏈以依 next pointer 是否等於 base 的迴圈走完一圈（預先驗證恰四節點）；相依地址不可被最佳化消除。
- 每個 trial 先把獨立 512-byte 鏈整區歸零，offset 0/128/256/384 的 next pointer 指向下一節點。主機驗證界限與閉合，再 copy 到 GPU，A/B 也執行此準備。
- 接著共同初始化 target 全部 32 個 u32：st.global.wt 寫 O32、membar.sys、逐字 .cg 讀回至獨立 readback allocation，host 全部核對。這只證明功能值，不證明 DRAM residency。
- target 128 bytes、chain 512、readback 128、result 8，總顯式配置 776 bytes，要求 <=256 MiB 且 <=free VRAM/4。檢查對齊、不重疊及固定地址；所有核心 output stores 均在最後 target read 後。
- A/B 的 O/N = 13579bdf/deadbeef；C/D = 13579bdf13579bdf/00000000deadbeef。CSV 固定寬度十六進位，保留完整 raw bits、初始化值、trial/block/order/time/status；失敗時保留空 raw 與已觀察值。
- seeds 4201/4202，各 64 個 ABCD 隨機排列 blocks，硬體前一次凍結全部 512 筆與程式來源。256*50ms = 12.8s 固定 pause，每程序剩 77.2s 可供 context/allocation/768 kernel launches/copy/IO；沒有 pilot，估算不是性能保證。host watchdog 包含程序建立、配置、最後 pause、釋放。
- 原批次曾使用100ms週期、200ms query timeout與相鄰讀值250ms限制；此規則只描述2026-10-31失敗批次。固定replacement batch改用`docs/WAVE1_MONITORING_REVISION.md`：250ms目標間隔、500ms query timeout、從成功query開始計算1秒freshness、5筆連續readiness及獨立非阻塞supervisor。75°C門檻不變。
- launch ledger 以 exclusive create 保留整波 reservation，首次 launch 前 fsync 寫入開始事件；一旦保留則不自動重試。任何工程故障停止整波，科學結果不影響程序2。沒有 GPU 的 preflight 不消耗 launch。

## 與原版差異與未知

A/B 保留舊 fused 核心。作者 finder 使用 default/generic st.u64、依指標閉合的迴圈、discard 後 .cg 64-bit read，再寫二分類標記；本版固定四節點、依指標閉合走一次整圈、保存完整 raw。作者使用 296 MiB pad、64 MiB chunk、實體地址操作提示、動態 candidate 集合及 host 大塊 copy，且 val 遞增、至少 1 秒延遲。本版獨立小配置、固定值、共同 wt 初始化、50ms pause，沒有 address search 或實體配置認證。

這些是整體協定差異，無法隔離 fence 因果。四節點未認證不競爭或不淘汰。SASS 只能驗證 emitted instructions；跨記憶體操作完成、discard 排程與真實 cache 狀態仍未定。

## 離線建置修正

首個建置（wave1_20261031_build）未通過 SASS 審查：C 的最後 chain LD 在 target LD 之後；編譯器也把前三個節點的 LD 排到各自 payload ST 之前。v2 採原作者式指標閉合迴圈，讓 final read 位於閉合分支之後；不加入 fence、不改條件或樣本預算。兩份來源／binary 證據均保留。
