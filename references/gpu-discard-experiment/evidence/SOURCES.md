# 固定來源核對（2026-10-31）

透過已連線 GitHub `fetch_file` 唯讀取得並逐條核對：

|來源|commit / path|Git blob SHA|
|---|---|---|
|既有 fused|[c4243d9](https://github.com/Jeffrey58002/Gpu-wm-stage1/blob/c4243d9c88e6f8f2d22478bb201b4cb5cb008411/gpu-wm-stage1/src/discard_fused.cuh)|a881f4ec16739b273f41bb1d4d07aeaf31ef9f96|
|作者 finder|[b09d62b](https://github.com/0x5ec1ab/invalidate-compare/blob/b09d62bbc1d6c700ed737dbce1c1c8850b6b3fba/eviction-set/finder.cu)|bee9426bc59feab1c7e49f74ee09f099b642bd65|

舊 fused 確有 32-bit cg store、兩次 membar.gl、有無 discard、cg read；初始化為全 32 words 的 wt store、membar.sys、cg readback。
作者核心確有 default st.u64、每節點 payload store 後 next pointer load、回到 base 才結束、discard 緊鄰 cg 64-bit read、再把比較結果寫到 chain[0]。本版未保留作者二分類常數或搜尋器。詳細協定差異見 docs/IMPLEMENTATION_PLAN.md。

兩個固定 commit 根目錄 `LICENSE` 查詢均回 404。這僅表示該檔案路徑未取得，不宣稱整個 repository 沒有任何授權文件。可用授權尚未確認，不大量重發外部程式；保留固定 URL、blob identity 與核對摘要。本 repo 的 CUDA 實作依協定獨立撰寫，沒有複製整份來源。GitHub metadata 顯示舊研究 repository 為 private，作者 repository 為 public；公開不等同再發布授權。

本輪沒有使用論文來主張額外機制，也沒有修改或在舊 repository 執行任何工作。
