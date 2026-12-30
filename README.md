# BizModel-Formalism

**キャッシュフロー構造としてのビジネスモデル** — 定式化・類型論・調査設計

🌐 **日本語** ・ [English](README.en.md)

> **v0.29.19**（2026年12月31日）— **本稿は建設中です。**
> 理論の構成、命題、実証の結論はいずれも変更されうるものです。
> 引用される場合は版を明記してください。

ビジネスモデルを「履行スケジュールから決済スケジュールへの写像 Φ」として定式化し、
信用ポジション κ、自己金融可能成長率 g*、余剰の三分解を導く。

📖 **[HTML で読む](https://cetusk.github.io/BizModel-Formalism/book/book.html)** ・
📄 **[PDF](https://cetusk.github.io/BizModel-Formalism/book.pdf)**（295ページ） ・
📊 **[実証ダッシュボード](https://cetusk.github.io/BizModel-Formalism/dashboard.html)** ・
🔬 **[構造診断＆進化・38社実測網清算シミュレータ](https://cetusk.github.io/BizModel-Formalism/simulator.html)** ・
🗺️ **[ロードマップ](ROADMAP.md)**

English edition（全訳）:
[HTML](https://cetusk.github.io/BizModel-Formalism/book-en/book-en.html) ・
[PDF](https://cetusk.github.io/BizModel-Formalism/book-en.pdf)（352 pages）

## 構成

| | |
|---|---|
| 第I部 | 理論 — 定義、命題、証明 |
| 第II部 | 写像の空間 — 28類型、制約下の部分空間、無人化、手続きによる決済、AI・現代的ユースケースの演繹 |
| 第III部 | 方法論 — 調査設計、選択バイアス、検証障害の分類 |
| 第IV部 | 実証 — 理論量の測定対応、族2・族5、法人企業統計、手数料、手続き記録、拡張命題・AI・ネットワーク・相転移検定（E1–E10）、進化数値実験 |
| 第V部 | 総括 — 到達点と未解決問題 |
| 付録 | 証明の補遺、記号一覧、既存理論との対応、事前登録一覧、改訂履歴、データ源 |

## この文書が主張しないこと

**無条件の一点予測理論ではない。** マクロ集計や慣行価格に関する事前登録予測の多くが棄却された。
一方、外生条件を固定したときの個別企業の流動性境界（$g \le g^\star$、レバレッジ反転、破綻前ヘッドルーム）、
企業間信用保存則、および実測取引網上の清算波及は禁止領域・条件付き境界として強く成立する。

**個々の構成要素の多くは既存理論に対応がある。** 取引信用、bonding argument、
シグナリング、前払い契約の研究などが、同一の和の項として現れることを示す点に寄与がある。

検討の過程で撤回した主張は付録Eに記録した。本文には訂正後の内容のみを残している。

## ビルド

```bash
bash scripts/build.sh all      # PDF・図・HTML をまとめて作り、検査まで通す
```

個別に叩く場合は次のとおり。

```bash
cd src
lualatex book.tex && lualatex book.tex && lualatex book.tex   # 日本語 PDF
lualatex book-en.tex && lualatex book-en.tex && lualatex book-en.tex  # 英語 PDF
./build-figures.sh                                            # 図を SVG 化
make4ht -l -f html5+dvisvgm_hashes -d ../docs/book book.tex "mathml,2"
python3 inject-sidebar.py ../docs/book v0.29.19 ja             # 目次サイドバー
make4ht -l -f html5+dvisvgm_hashes -d ../docs/book-en book-en.tex "mathml,2"
python3 inject-sidebar.py ../docs/book-en v0.29.19 en
```

必要なもの: TeX Live（luatexja, unicode-math）、Noto CJK、Latin Modern、
make4ht、dvisvgm、mutool。

`main` への push で GitHub Actions がビルドし Pages に反映する。
ワークフローは `texlive/texlive` コンテナ上で走るため、TeX Live の導入時間がかからない。
ローカルでも Docker Desktop があれば `Dockerfile` を使って同一環境でビルドできる：

```powershell
.\scripts\build-docker.ps1              # 日英 PDF 組版 + scripts/check.py 完全検査
.\scripts\build-docker.ps1 -Mode all-en # 図・HTML（日英）を含むフルビルド
```

tex4ht は DVI 経路を通るため和文 OpenType フォントを解決できず、
TikZ 内の日本語が脱落する。そのため図は `src/figures/` に切り出し、
LuaLaTeX で個別に組版してから SVG に変換している。

## 開発

Claude Code で作業する場合、`CLAUDE.md` に規約と過去の失敗を記録してある。
権限設定は `.claude/settings.json`。

```bash
bash scripts/setup-dev.sh      # 環境の確認と make4ht の導入
python3 scripts/check.py       # 整合性の検査（内容変更のたびに実行）
```

`scripts/check.py` は参照の型、過去形の前方参照、未参照の命題、
未引用の文献、経緯の混入、白紙ページ、長い表を機械的に調べる。
いずれも過去に見落とした項目である。

## 形式検証（Lean 4）

第I部（第2–6章）および第II部（第8–12章）の主要命題・系（11モジュール・114定理）を Lean 4（`v4.18.0`）＋ Mathlib で `sorry` なし・標準公理のみで機械検証済み（`lean/`、GitHub Actions 自動検証対応）。

```bash
cd lean
lake exe cache get && lake build && lake env lean BizModelFormalism/AxiomCheck.lean
```

## データ

`data/` に実証の入力と処理を置いた。詳細は `data/README.md`。

```bash
cd data/scripts
python3 parse.py      # derived/*.json を生成（git 管理外のため初回に必要）
python3 gstar4.py     # g* の算出
```

入力は以下の公開データ。

- 財務省「法人企業統計調査」（e-Stat 統計表ID 0003060791）
- 中小企業庁「中小企業実態基本調査」
- 厚生労働省「人材サービス総合サイト」「職業紹介事業報告書の集計結果」
- 日本資金決済業協会「発行事業実態調査統計」
- Ethereum 公開 JSON-RPC・DefiLlama（TVL・手数料・Hacks DB）・Blockscout・Sourcify
- 主要商用 AI 30 サービスの公開料金表（`data/raw/ai_pricing/ai_pricing_panel.tsv`）
- 日米有名企業 10 社の監査済決算・公開報道パネル（`data/raw/famous_cases/famous_cases_panel.tsv`）
- 米国 SEC EDGAR XBRL 個社財務パネル（基礎 66 社 `sec_firm_panel.tsv`、大規模 423 社・4,414 社年 `sec_large_panel.tsv`、Ch.11 破綻前四半期 10-Q 24 社・191 社四半期 `sec_quarterly_ch11.tsv`）

## 版

版番号は付録Eの「版の履歴」に対応する。

| | 上げる条件 |
|---|---|
| 第二桁 | 構成の変更、命題の追加・撤回、新たな実証 |
| 第三桁 | 誤記の修正、体裁の調整、参照の整合 |

現在は v0.29.18（付録Eの第47段階）。

## ライセンス

本文 CC BY 4.0 ／ コード MIT

## データの取り扱い

実証に用いたのはすべて公開統計である。ただし厚生労働省「人材サービス総合サイト」は
集計値ではなく事業所ごとの届出内容を個別に掲載しており、本稿はこれを
**統計解析の入力として用い、得られた結果のみを文書に載せている**。
収集した個社データの集合を複製して公開・再配布することはしない。
取得の手続きと作法は `data/README.md` に記した。
