# 實際 sm_120 SASS 審查

審查對象：artifacts/wave1_20261031_v2_build/wave1。
SHA256：`45726c40c8337d6e930ea477a171c4eca31e19ad2d56ada5a6eb79fdf13916da`。
SASS SHA256：`391e848a6f06714508b4e8faec079ad3760ac4558f0f8774e01d84bf8856c1c3`。
以 `cuobjdump --dump-sass` 閱讀五個 kernel，並交叉檢查 ptxas 診斷與 resource usage。這是靜態審查通過，不表示 GPU 前置條件通過。

|函式|實際位址與指令|判定|
|---|---|---|
|A|0x40 STG.E.STRONG.GPU；0x50、0x90 MEMBAR.SC.GPU（各有 ERRBAR/CGAERRBAR/CCTL.IVALL）；0xd0 LDG.E.STRONG.GPU；0x100 STG.E.64 result|32-bit target store/load；兩個 fence；無 RML2；result 在 load 後|
|B|0x40 STG.E.STRONG.GPU；0x50 MEMBAR.SC.GPU；0x90 CCTL.E.RML2；0xa0 MEMBAR.SC.GPU；0xe0 LDG.E.STRONG.GPU；0x110 STG.E.64 result|有 discard、兩個 fence，結果晚於 target read|
|C|0x70 ST.E.64 target；0x80 ST.E.64 [current+8]；0x90 LD.E.64 current；0xa0 ISETP.NE.U64；0xb0 @P0 BRA 0x80；0xc0 LDG.E.64.STRONG.GPU target；0xe0 result store、0xf0 closure store|指標閉合迴圈保留；無 RML2 或 MEMBAR|
|D|0x70 target store；0x80～0xb0 同 C 迴圈；0xc0 CCTL.E.RML2；0xd0 LDG.E.64.STRONG.GPU；0xf0 result store、0x100 closure store|discard 與 target load 相鄰；沒有中間 output store|
|prepare|0x50～0x240 共32個 STG.E.STRONG.SYS，offset 0～0x7c；0x250 MEMBAR.SC.SYS；0x290 起32個 LDG.E.STRONG.GPU 與對應 readback stores|共同 wt 初始化與 sys barrier 保留；host 另外核對全部32值|

A/B 的常數載入以 HFMA2 immediate 編碼（half bits 分別為 dead/beef），不是額外 target read；C/D 是 MOV.64 0xdeadbeef，upper word=0。A/B result 零擴充成64-bit暫存，CSV仍按32-bit輸出。C/D closure store 是最終 read 後額外保存結束指標供 host 驗證，與作者 binary classification store 不同；位於核心觀察之後。

暫存器數 A=8、B=8、C=12、D=14、prepare=20；全部 stack=0、local=0、spill stores=0、spill loads=0。依指標載入與分支未被消除，沒有意外 local memory 指令。

## 被拒絕的首個建置

wave1_20261031_build 保留原 binary/hash/SASS。四次展開的 C：target LDG 位於0xf0，而最後 chain LD 位於0x100；前三個 chain LD 也被排到相應 payload ST 前。因不符合預期發射序列，review.approved=false。離線修正為原作者式閉合迴圈，沒有硬體試跑、改參數或依量測調整。

## 證明邊界

以上只證明此 binary 的 emitted 指令與靜態資料／控制依賴，不能證明每個 store 在下一條指令前完成、discard 的完整硬體排程語義或 cache 物理狀態。尤其 default store/chain 與 target load 的完成排序仍未由此建立；沒有以額外 fence 擅改 C/D。N 不證明淘汰，non-N 也不證明有效偵測器。
