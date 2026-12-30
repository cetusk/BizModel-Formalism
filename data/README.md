# データ一式

本稿の実証に用いたデータと処理。すべて公開統計から取得したもの。

**取り扱い。** 人材サービス総合サイトだけは、集計値ではなく事業所ごとの
届出内容を個別に掲載している。本稿はこれを**統計解析の入力として用い、
得られた結果のみを文書に載せる**。収集した個社データの集合を複製して
公開・再配布することはしない。同サイトから取得したものは git に入れていない。

| 入っていないもの | 取り直し方 |
|---|---|
| `raw/jinzai/search/*.txt` 検索結果一覧 | 手作業。`raw/jinzai/search/README.md` の手順 |
| `raw/jinzai/search/html/` 一覧の保存 HTML | 同上 |
| `raw/jinzai/*.py` 東京都分（予測X） | 同上 |
| `raw/jinzai/detail/` 事業所詳細 | `scripts/fetch_jinzai_detail.py` |
| `raw/jinzai/henreikin/` 返戻金の届出書類 | `scripts/fetch_henreikin.py` |
| `raw/jinzai/henreikin_web/` 自社サイトの取得結果 | `scripts/fetch_henreikin_web.py` |
| `derived/henreikin_ocr/` OCR したテキスト | `scripts/ocr_henreikin.py` |

**種だけは残してある。** `raw/jinzai/permits.tsv` に許可番号と職種の対応が入っている。
届出の値は含まない。ここから `fetch_jinzai_detail.py` を回せば、
手数料実績率・離職率・就職者数は手作業を経ずに再現できる。

**取得の作法。** 公式サイトへの直接アクセスである。1件あたり6秒の間隔を置き、
1回の実行を300件で打ち切り、日を分けて回す。取得済みは飛ばすので中断して構わない。

```
raw/        取得したままのデータ
derived/    パースして JSON 化した中間データ
scripts/    分析の処理
```

---

## raw/hojin — 財務省「法人企業統計調査」

e-Stat 統計表 ID `0003060791`。項目を選んで CSV でダウンロードしたもの。
文字コードは CP932。

| ファイル | 内容 | 用途 |
|---|---|---|
| `A_old_predE.csv` | 全62業種・全規模・2000〜2024年度。受取手形・売掛金・製品又は商品・支払手形・買掛金・売上高（`A.json` の元） | $\CCC$ の時系列、シフト・シェア分解 |
| `B_old_predF.csv` | 主要10業種・全規模階層・2015〜2024年度。同上（`B.json` の元） | 規模階層別の $\kappa$ |
| `A_gyoshu_jikeiretsu.csv` | 全62業種・全規模。売上高・売上原価・販管費・営業利益（`Am.json` の元） | $m/\CCC$ の推移 |
| `B_kibo_dammen.csv` | 主要10業種・規模階層別。同上（`Bm.json` の元） | 規模別 $m$・費用構造 |
| `C_jinkenhi.csv` | 役員給与、役員賞与、従業員給与、従業員賞与（`C.json` の元） | 第16章・役員報酬命題（`prop:officer`） |
| `E_genka_setsubi.csv` | 減価償却費、有形固定資産、無形固定資産、土地、建設仮勘定、資産合計、棚卸資産（`E.json` の元） | $g^\star$ の分子（$d$ と $I$） |
| `F_tanaoroshi.csv` | 全62業種・全規模。棚卸資産（当期末）（`F.json` の元） | 第18章（棚卸資産の範囲） |

**注意。** 業種分類は2008年度に改定されており、2000年度時点は33業種、
2024年度は45業種。時系列を扱うときは共通業種に限定すること
（`scripts/shift.py` を参照）。

---

## raw/chusho — 中小企業庁「中小企業実態基本調査」

標本約11万社。**法人企業と個人企業が同一の従業者規模区分に並ぶ**唯一の統計。

| ファイル | 内容 |
|---|---|
| `r07_02_shisan_fusai.xlsx` | 資産及び負債・純資産（**法人企業のみ**） |
| `r07_03_uriage_hiyo.xlsx` | 売上高及び営業費用（個人企業を含む） |
| `r07_06_setsubi_lease.xlsx` | 設備投資とリースの状況（個人企業を含む） |
| `timeseries_r02-r07.zip` | 上記3表の令和2〜7年確報（18ファイル） |

**個人事業主の資産・負債は集計されない。** 調査票甲には個人事業者用が
存在するが、公表される集計表は法人企業のみ。これが未解決問題(8)の障害である。

令和6年確報までは設備投資の表が `04_1`、令和7年から `06_1` に変わっている。

Excel の構造は年度で異なる。項目名列の位置が令和2・3年と令和4年以降でずれるため、
`scripts/panel2.py` は自動検出している。

---

## raw/jinzai — 厚生労働省「人材サービス総合サイト」

予測X（手数料実績率と離職率の相関）に用いた個社データ。
**Python のリストとして構造化済み**で、元の HTML は保存していない。

| ファイル | 職種 | 社数 |
|---|---|---|
| `nurse.py` | 看護師、准看護師 | 108 |
| `doctor.py` | 医師 | 119 |
| `care.py` | 施設介護の職業 | 103 |
| `hoiku.py` | 保育士 | 70 |

**これらは git に入れていない**（上表を参照）。

各行の形式。

```python
("許可番号", 無期就職者数, 手数料率, "p|y", 離職率, 認定, [優良])
#  p = パーセント表示、y = 金額表示
```

**取得条件。** 都道府県=東京、許可番号=13-ユ、離職率=0〜100%。
詳細検索で職種を指定すると、結果一覧に手数料実績率と離職率が同時に表示される。
指定できる職種は医療・介護・保育分野の9つに限られる。

**再取得する場合の注意。** 許可番号を含む URL を直接指定すると、
存在しない番号に対して直前の取得結果が返ることがある。

### search/ — 詳細検索の結果一覧（予測Y 用）

全国・四職種を2026年9月3日に取得した生のテキスト。**扱いの注意は同ディレクトリの README。**
上の `*.py` と違い整形していないため、次の二点に注意する。

- **行は事業所単位だが、値は企業単位**が全事業所に複製されている。名寄せが要る（なお抽出行数と検索結果件数は一致しており、複写による行脱落はない）

`scripts/parse_jinzai.py` が名寄せして `derived/jinzai_firms.json` を作る。

### html/ — 結果一覧をページごと保存したもの

同じ検索の1ページ目を4職種について保存したもの。テキストの複写では失われる
**詳細ページの鍵 `detkey_Detail`** を含む。詳細は同ディレクトリの README。

### detail/ — 事業所詳細ページ

`scripts/fetch_jinzai_detail.py` が許可番号から取得した HTML。
一覧より情報が多く、次の三つが加わる。

- 就職者数・離職者数が令和02年度からの**年度別**。一覧は最新年度の断面のみ
- 事業所が届け出た**全職種**。一覧は検索で指定した職種の行だけ
- **返戻金制度**の有無と、内容を記した PDF へのリンク

**手数料実績率と離職率は年度が違う。** 前者は最新年度、後者はその前年度。
離職率は就職後6ヶ月を観測するため最新年度が確定しないためである。
同じ理由で最新年度の離職者数は `-` になる。0 と区別すること
（`parse_jinzai.py` は `missing_as_zero=True` でこれを 0 にしている）。

一覧との突合では、20社26行について手数料実績率と離職率が完全に一致した。
**複写に誤りはない。** 詳細ページの利点は精度ではなく被覆である。

### henreikin/ — 返戻金制度の届出書類

`scripts/fetch_henreikin.py` が詳細ページのリンクから落とした PDF。
自社サイトを指すものは落とせないので `external.tsv` に記録して人手に回す。
`scripts/parse_henreikin.py` が「何日以内の離職に何％返すか」の段階を読む。
**スキャン画像で文字を持たない PDF がある。**

---

## raw/ai\_pricing — 商用 AI 30 サービスの公開料金表

事前登録含意 E6（第21章 `sec:ext-emp-e6`）に用いた、2025--2026 年時点の主要商用 AI サービス 30 件（層B 18 件・層C 12 件）の構造化料金データ。

| ファイル | 内容 |
|---|---|
| `ai_pricing_panel.tsv` | サービス名・層・領域・料金類型（族2-1/2-2/2-4/5）・超過従量有無・料金移行履歴・一次情報 URL |

---

## raw/phi — 公開台帳プロトコル・攻撃記録

第20章（`ch_protocol_emp.tex`）および第21章 E3 の公開台帳データ。`llama_protocols.json` や `llama_hacks.json`（DefiLlama Hacks API `api.llama.fi/hacks`）等の大容量生ファイルは git 管理外とし、集計結果（`derived/lambda_decomp_summary.json` 等）と取得・解析スクリプトを収録している。

---

## derived/ — 中間データ

`raw/hojin` の CSV をパースして JSON 化したもの。
`scripts/parse.py` が生成する。

| ファイル | 対応 |
|---|---|
| `A.json` | `A_old_predE.csv`（62業種×全規模、売掛・買掛・製品・売上高） |
| `B.json` | `B_old_predF.csv`（10業種×規模、同上） |
| `Am.json` | `A_gyoshu_jikeiretsu.csv`（62業種×全規模、売上高・原価・販管費・営業利益） |
| `Bm.json` | `B_kibo_dammen.csv`（10業種×規模、同上） |
| `C.json` | `C_jinkenhi.csv`（人件費内訳） |
| `E.json` | `E_genka_setsubi.csv`（減価償却・固定資産・棚卸資産） |
| `F.json` | `F_tanaoroshi.csv`（62業種×全規模、棚卸資産当期末） |

各要素は `{"ind": 業種名, "size": 規模, "year": 年度, ...}` の辞書。

---

## scripts/ — 分析の処理

| スクリプト | 内容 | 対応する箇所 |
|---|---|---|
| `parse.py` | raw/hojin の CSV → derived/*.json（A・B・Am・Bm・C・E・F） | ― |
| `ccc.py` | $\CCC$ の算出 | 第18章 |
| `e1.py` | $\CCC$ と売上高のラグ相関 | 予測E（第18章） |
| `f2.py` | 規模別 $\mathrm{DSO}-\mathrm{DPO}$ | 予測F（第18章） |
| `gstar.py`〜`gstar4.py` | $g^\star$ の算出（段階的に精密化） | 第4章・第16章 |
| `decomp.py`, `decomp2.py` | 粗利率と販管費率の分解 | 第16章 |
| `adj.py` | 人件費を原価に振り替えた上限感度比較 | 同上 |
| `shift.py` | シフト・シェア分解 | 予測M（第18章） |
| `comp.py` | DSO/DIO/DPO の成分分解 | 第18章 |
| `dso.py` | DSO の業種別分解 | 同上 |
| `elast.py` | 運転資本の売上弾力性（OLS・クラスタ標準誤差付き） | 予測N（第18章） |
| `lag.py` | 分布ラグ推定 | 予測O、P（第18章） |
| `migration.py`, `ind_stab.py` | 推定の安定性 | 第16章 |
| `sme.py`, `sme2.py`, `panel2.py` | 中小企業実態基本調査 | 予測U（第16章） |
| `jinzai_test.py` | 手数料率と離職率の相関（看護師単体） | 予測X（第17章） |
| `inv.py` | 棚卸資産の範囲が $\CCC$ と $\beta$ に与える影響 | 第18章 |
| `parse_jinzai.py` | 詳細検索の結果一覧を名寄せして読む | 第17章 |
| `predY.py` | 予測Y の検定 | 同上 |
| `fetch_jinzai_detail.py` | 事業所詳細ページを許可番号から取得 | 同上 |
| `parse_jinzai_detail.py` | 詳細ページ → `derived/jinzai_detail.json` | 同上 |
| `firms_from_detail.py` | 詳細ページ → 一覧と同じ形の企業単位データ | 同上 |
| `fetch_henreikin.py` | 返戻金制度の PDF を取得 | 予測Z |
| `parse_henreikin.py` | PDF から段階を機械的に抽出（**精度が足りず不採用**） | 同上 |
| `ocr_henreikin.py` | 文字を持たない PDF を OCR する | 同上 |
| `henreikin_windows.py` | 判読すべき箇所を切り出す | 同上 |
| `henreikin_strength.py` | 判読結果 → 強度（6ヶ月窓の積分） | 同上 |
| `predZ.py` | 予測Z の検定 | 第17章 |
| `phi/*.py` | 公開台帳（Ethereum / DefiLlama）の取得・検定 | 予測$\Phi$1--$\Phi$4（第20章） |
| `phi/lambda_decomp.py` | 観測窓内での攻撃（233件）・非攻撃停止（125件）の成分分解 | 第20章（`sec:lambda-decomp`） |
| `ext_tests.py` | 拡張命題（第6章）に対する事前登録検定 E1--E5 | 第21章（`ch_ext_emp.tex`） |
| `ai_pricing_test.py` | 商用 AI 30 サービス料金表に対する事前登録検定 E6 | 第21章（`sec:ext-emp-e6`） |
| `w_decomp.py` | $\Delta\ln W$ の低 $R^2$（0.076）の粗項目・分散分解 | 第18章（`sec:w-variance-decomp`） |
| `famous_cases.py` | 有名企業 10 社の監査済決算（`raw/famous_cases/famous_cases_panel.tsv`）による FCF 再現精度・第11/12章境界点検 | 第21章（`sec:ext-emp-famous`） |
| `fetch_sec_panel.py` / `analyze_firm_panel.py` | SEC EDGAR XBRL 66社・682社年パネル（`raw/firm_panel/sec_firm_panel.tsv`）の取得と FCF 5補正・E1/E2/E4個社再検証・境界イベント検定 | 第17章（`sec:ext-emp-panel`） |
| `fetch_sec_large_panel.py` / `analyze_horizons_123.py` | SEC EDGAR 大規模パネル 423社・4,414社年（`raw/firm_panel/sec_large_panel.tsv`、標本外357社・Ch.11 24社含む）の取得と E7–E10 検定 | 第17章（`sec:ext-emp-large`・`sec:ext-emp-network`） |
| `fetch_sec_quarterly_ch11.py` | Chapter 11 24社の申立直前 8 四半期 10-Q パネル（`raw/firm_panel/sec_quarterly_ch11.tsv`、191社四半期）取得と E8-Q 四半期追試 | 第17章（`sec:ext-emp-large`） |
| `build_sec_presets.py` | 存続 399社 11 区分信用保存則監査（AP/AR=101.5%）および `simulator.html` 用 SEC 421社実決算プリセット（`.github/assets/sec_presets.json`）生成 | 第17章・Web アプリ |
| `fetch_sec_10k_customers.py` / `fetch_ecosystem_xbrl_latest.py` / `analyze_network_kij.py` | AI サプライチェーン 5層・38社の最新 SEC Form 10-K/20-F（FY2025–2026）主要顧客開示抽出（`raw/firm_panel/sec_10k_customer_concentration.tsv`, `sec_ecosystem_latest_financials.tsv`）、67有向辺グラフ $K_{ij}$ 再構成、Eisenberg–Noe 清算ストレス（N0–N4）、および `.github/assets/ai_network_graph.json` 生成 | 第17章（`sec:ext-emp-kij`）・Web アプリ |
| `fetch_market_panel.py` / `analyze_market_theory.py` / `analyze_market_advanced.py` | 423社パネルの SEC XBRL 株式数＋Yahoo Finance 月次分割・配当調整済株価履歴（`raw/firm_panel/sec_market_panel.tsv`）取得とキャッシュフロー市場物理壁（M1–M4）・生存バイアス補正9年運用・バリュートラップ・実測ケリー/MoS（M5–M7）・内生相関床/CapEx弾力性（U1・U3）検証 | 第17章（`sec:ext-emp-market`・`sec:ext-emp-h3u`） |
| `fetch_japan_panel.py` / `analyze_japan_panel.py` | 東証プライム非金融124社（483社年、`raw/firm_panel/jp_tse_panel.tsv`）の監査済財務・11年月次株価取得、日米構造比較・$g>g^\star$/吸収床日本再現（J1–J2）および2023年東証PBR1倍割れ改革準実験（J3） | 第17章（`sec:ext-emp-japan`） |
| `analyze_horizon3_stranding.py` / `analyze_jepx_capacity.py` | Big-5 CapEx推移・AWS/ネオクラウドGPU価格減衰（`raw/horizon3/infra_gpu_decay.tsv`）による連立座礁時間 $t^\star_{\mathrm{strand}}$・$\theta^\star$ 較正（H3）、および JEPX 公式 FY2025 30分コマ全17,520コマ（`raw/horizon3/jepx_fy2025_slots.tsv`）による時間依存実効容量検証（U2） | 第17章（`sec:ext-emp-h3u`） |
| `evolve_phi_sim.py` | $\Phi$ 空間進化・信用ネットワーク淘汰シミュレータ（120社・6類型・40四半期・4外生ショック） | 第17章（`sec:ext-emp-sim`） |

実行例。

**必要なもの。** Python 3 の標準ライブラリのみで動く。
ただし中小企業実態基本調査の Excel を読む 4 本
（`sme.py`、`sme2.py`、`panel.py`、`panel2.py`）は `openpyxl` を要する。
同調査の時系列を使う場合は、先に zip を展開しておく。

```bash
pip install openpyxl
cd raw/chusho/extracted && unzip ../timeseries_r02-r07.zip
```

```bash
cd scripts
python3 parse.py       # raw/hojin から derived/*.json を作る（最初に必ず実行）
python3 gstar4.py      # g* を算出
python3 jinzai_test.py # 予測X の検定
```

各スクリプトは `os.path.dirname(os.path.abspath(__file__))` から相対的に `../derived/` を参照するため、どのディレクトリから実行しても動作する。

---

## 再取得の手順

いずれも公開されており、同じ条件で再取得できる。

**法人企業統計。** e-Stat の統計表 ID `0003060791` から、
調査項目・業種・規模・年を選んでダウンロード。上限は10万セル。

**中小企業実態基本調査。** e-Stat の `toukei=00553010`、
`tstat=000001019842`。年次ごとの確報の下に統計表が78件前後ある。

**人材サービス総合サイト。** `jinzai.hellowork.mhlw.go.jp` の
職業紹介事業所検索。詳細条件で職種と離職率を指定する。

**日本資金決済業協会「発行事業実態調査統計」。**
族2の $\kappa$ に用いたが、本一式には含めていない（PDF から手で転記した）。

---

## 返戻金の判読について

**正規表現による抽出は採用していない。** 書式が事業者ごとに自由で、
表・散文・日割り・分数が混在する。8件を検めて3件で誤りが出ており、
しかも誤りは**余分な広い区間に高い率を与える向きに偏る**。
無作為な誤差ではないので平均を取っても消えない。

907件すべてを人が読み、`derived/henreikin_read.json` に記録した。
判読の規則は `raw/jinzai/henreikin/README.md` にあり、**読む前に固定した**。

```
ok        839  段階を読み取れた
undisc     46  契約書で定めるとして開示せず（欠測）
none       11  制度なしと明記（強度 0）
misfiled    7  リンク先が返戻金に触れていない（欠測）
zero        4  制度ありと申告、率は 0%（強度 0）
unread      0
```

`henreikin_strength.py` が第17章の返戻金強度式（`eq:henreikin-strength`）を算出し、
`predZ.py` が予測Zを検定する。欠測を除外した場合と 0 と置いた場合の
両方を出力する（判定は変わらない）。
