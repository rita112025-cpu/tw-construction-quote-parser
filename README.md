# tw-construction-quote-parser

台灣機電工程報價單「可比較性判定」規則引擎。v0.4.1

## 解決的問題

品名相似 ≠ 規格等價 ≠ 價格可比較。

純模糊比對在真實工程材料資料上，38.7% 的高分候選實際不可直接比價
（Phase 3 實證，10 個品類 142 組候選）。問題不在模糊比對門檻，
而是名稱相似度和工程可比較性是兩件完全不同的問題。

> **資料可重現性說明：** Phase 3 結果來自未納入此 repository 的非公開工程報價資料。
> 因此 repository 可重現規則引擎與回歸 Gate，但無法獨立重算 38.7% 或 142 組候選的實證分布。

## 設計原則

把 false merge 風險轉成可見的排除，比維持漂亮的自動化比例更可靠。

系統採保守比價策略：只有能證明規格一致，或能明確識別為同系列規格軸的資料，
才納入價格參考。任何關鍵屬性缺漏、未建模規格差異或語意不明的候選，預設排除，
不要求人工逐筆覆核。

## 四級判定（業務語意）

| status | 系統行為 |
|---|---|
| `direct_price_reference` | 規格完全相同，可直接比較單價 |
| `series_reference_only` | 同系列不同尺寸，只顯示價格級距，不可直接比單價 |
| `excluded_uncertain` | 關鍵屬性缺漏、未建模差異或政策要求，不納入參考 |
| `excluded_conflict` | 材質/壓力/單位/性能等硬衝突確認，不納入參考 |

每個非 `direct_price_reference` 的判定都帶 reason code，不產生無法解釋的結論。

## 保守排除策略

```text
direct_price_reference  → 可直接比單價
series_reference_only   → 只看價格級距
excluded_uncertain      → 排除（系統無法確認）
excluded_conflict       → 排除（確認不可比）
```

## 架構

```
quote_parser/
├── attributes.py      規格字串 → 工程屬性抽取
│                      含 normalize_unit_dimension(單位欄位) 獨立函式
├── comparison.py      四級可比較性判定（judge_pair）
├── cli.py             console entry point，全部從 YAML 讀取，無硬編碼
├── rules_loader.py    載入 yaml
└── data/
    ├── entities.yaml
    ├── comparison_rules.yaml
    └── regression_tests.yaml   13 個回歸測試（v0.4 後舊版欄位統一）
```

## 安裝與使用

```bash
pip install tw-construction-quote-parser
quote-regression    # 13 個回歸測試，exit 0 = 全通過，改規則後必跑
```

## 規則擴充原則

`_series_axis()` 與 `_extract_perf()` 只根據實際查價中反覆出現的缺口擴充。
未建模的差異預設排除（`excluded_uncertain`），有足夠案例才升格為可識別規則。

## 版本紀錄

| 版本 | 主要變化 |
|---|---|
| 0.4.2 | Bug 修復：(1) `connection_type` 單邊缺值未加 `MISSING_CRITICAL_ATTRIBUTE` 防護，與 material/pressure_rating 不對稱，可能誤判為 `series_reference_only`（false merge 風險，高風險）；(2) threaded 關鍵字補「螺紋」同義詞；(3) AHU `capacity_kw` 正則未錨定「能量」欄位，會誤抓馬力乘數段落的數字（中風險，目前保守 fallback 尚未造成誤比價，但 reason code 失真）。新增 3 個回歸測試釘住上述案例，原有 13 個回歸測試維持全數通過。`pressure_rating` 全域規則（`category_scoped_rules.pressure_rating`）目前未被程式碼實際讀取、僅為文件宣告，列為後續工作，本次不處理。 |
| 0.1.0 | 初版，基本四級判定 |
| 0.2.0 | 業務語意狀態名稱，CLI 路徑修正 |
| 0.3.0 | AHU 改性能數值抽取、系列軸支援 1/2"/DN50 等格式、unit_dim 改獨立函式、regression runner 全從 YAML 讀取 |
| 0.4.1 | run_phase3.py 批次腳本健壯性：bc is None TypeError 守衛、counterexamples 空集合只寫 header（不寫空資料列）、write_csv 重構為顯式 fieldnames；新增邊界測試腳本 |
| 0.4.0 | Bug 1: requires-python 改 >=3.10；Bug 2: system_type fail-open 防護（全 10 個 entity 顯式宣告 policy，schema validation 共用函式）；Bug 3: comparison.py 移除 if eid==... 功能性分支，entity_specific 判定搬入 YAML driven dispatcher。CLI 與 run_phase3 強制呼叫 validate_rules()；library 層提供共用 validate_rules()，呼叫端需主動使用，不自動驗證 |

## 授權

Copyright (c) 2026. All rights reserved. 本 repository 未授予複製、修改、散布或商業使用權。詳見 `LICENSE`。
