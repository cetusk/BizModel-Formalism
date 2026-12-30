# BizModel-Formalism

**Business Models as Cash-Flow Structure** — formalization, a catalogue of types, and survey design

🌐 **English** ・ [日本語](README.md)

> **v0.29.19** (31 December 2026) — **This text is under construction.**
> The structure of the theory, the propositions, and the empirical conclusions may all change.
> Please cite the version.

A business model is formalized as a map Φ from a schedule of deliveries to a schedule of
settlements, from which the credit position κ, the self-financeable growth rate g\*, and a
three-way decomposition of surplus are derived.

📖 **[Read in HTML](https://cetusk.github.io/BizModel-Formalism/book-en/book-en.html)** ・
📄 **[PDF](https://cetusk.github.io/BizModel-Formalism/book-en.pdf)** (352 pages) ・
📊 **[Empirical Dashboard](https://cetusk.github.io/BizModel-Formalism/dashboard.html)** ・
🔬 **[Diagnostic, Evolution & 38-Firm Network Clearing App](https://cetusk.github.io/BizModel-Formalism/simulator.html)** ・
🗺️ **[Roadmap](ROADMAP.md)**

> The English edition is a complete translation of the Japanese one and is kept in step with
> it. The Japanese edition:
> [HTML](https://cetusk.github.io/BizModel-Formalism/book/book.html) ・
> [PDF](https://cetusk.github.io/BizModel-Formalism/book.pdf) (295 pages).

## Structure

| | |
|---|---|
| Part I | Theory — definitions, propositions, proofs |
| Part II | The space of maps — 28 types, subspaces under constraints, unmanned operation, protocol settlement, AI and contemporary use cases |
| Part III | Method — survey design, selection bias, taxonomy of verification obstacles |
| Part IV | Empirics — measuring theoretical quantities; families 2 and 5, corporate statistics, platform fees, protocol records, extension / AI / network / phase-transition tests (E1–E10), evolutionary simulations |
| Part V | Conclusion — what was established and what remains open |
| Appendices | Supplementary proofs, notation, correspondences with existing theory, pre-registered implications, revision history, data sources |

## What this text does not claim

**It is not an unconditional point-prediction theory.** Most pre-registered macro-aggregate and
pricing-pass-through predictions were rejected. By contrast, conditional firm-level liquidity
boundaries ($g \le g^\star$, leverage reversal, pre-petition headroom), inter-firm credit
conservation laws, and directed trade-credit clearing bounds are strongly established once
exogenous control trajectories are specified.

**Most of the individual components have counterparts in existing theory.** The contribution
lies in showing that trade credit, the bonding argument, signalling, and work on prepaid
contracts appear as terms of one and the same sum.

Claims withdrawn during the work are recorded in Appendix E. The body keeps only the
corrected content.

## Build

```bash
cd src
lualatex book.tex && lualatex book.tex && lualatex book.tex        # Japanese PDF
lualatex book-en.tex && lualatex book-en.tex && lualatex book-en.tex  # English PDF
./build-figures.sh                                                 # figures to SVG
make4ht -l -f html5+dvisvgm_hashes -d ../docs/book book.tex "mathml,2"
python3 inject-sidebar.py ../docs/book v0.29.19 ja
make4ht -l -f html5+dvisvgm_hashes -d ../docs/book-en book-en.tex "mathml,2"
python3 inject-sidebar.py ../docs/book-en v0.29.19 en
```

Requirements: TeX Live (luatexja, unicode-math), Noto CJK, Latin Modern, make4ht, dvisvgm,
mutool.

A push to `main` triggers a GitHub Actions build that publishes to Pages.
Locally, the same TeX Live + Noto CJK container can be built and run with Docker:

```powershell
.\scripts\build-docker.ps1              # build JP & EN PDFs + run full scripts/check.py
.\scripts\build-docker.ps1 -Mode all-en # full build including figures and JP/EN HTML
```

Because tex4ht goes through a DVI route it cannot resolve CJK OpenType fonts, so Japanese
inside TikZ is dropped. Figures are therefore kept in `src/figures/` (and `src/figures-en/`
for the English edition), typeset individually with LuaLaTeX and converted to SVG.

## Development

`CLAUDE.md` records the conventions and the past mistakes. Permissions are in
`.claude/settings.json`.

```bash
bash scripts/setup-dev.sh      # check the environment and install make4ht
bash scripts/build.sh all      # build PDF and HTML, then run the checks
python3 scripts/check.py       # consistency checks (run after every change)
```

`scripts/check.py` mechanically checks reference types, past-tense forward references,
unreferenced propositions, uncited works, process narrative leaking into the body, blank
pages, and over-long tables. Every one of these was missed at some point.

## Formal Verification (Lean 4)

The principal propositions and corollaries of Part I (Chapters 2–6) and Part II (Chapters 8–12) are machine-checked in Lean 4 (`v4.18.0`) + Mathlib under `lean/` (11 modules, 114 theorems, 0 `sorry`, standard axioms only; verified automatically in GitHub Actions).

```bash
cd lean
lake exe cache get && lake build && lake env lean BizModelFormalism/AxiomCheck.lean
```

## Data

The inputs and processing for the empirical work are in `data/`; see `data/README.md`.

```bash
cd data/scripts
python3 parse.py      # generate derived/*.json (not in git; needed on first run)
python3 gstar4.py     # compute g*
```

The inputs are the following public statistics.

- Ministry of Finance, Financial Statements Statistics of Corporations by Industry (e-Stat table 0003060791)
- SME Agency, Basic Survey on Small and Medium Enterprises
- Ministry of Health, Labour and Welfare, Employment Service Information Site; Reports of Employment Placement Businesses
- Japan Payment Service Association, Survey of Issuers of Prepaid Payment Instruments
- Ethereum public JSON-RPC, DefiLlama (TVL, fees, Hacks DB), Blockscout, and Sourcify
- Public pricing schedules of 30 commercial AI services (`data/raw/ai_pricing/ai_pricing_panel.tsv`)
- Audited filings and reported financials of ten well-known Japanese and US firms (`data/raw/famous_cases/famous_cases_panel.tsv`)
- US SEC EDGAR XBRL individual-firm panels (baseline 66 firms `sec_firm_panel.tsv`, expanded 423 firms / 4,414 firm-years `sec_large_panel.tsv`, and quarterly 10-Q pre-Ch. 11 panel of 24 firms / 191 firm-quarters `sec_quarterly_ch11.tsv`)

## Versions

Version numbers correspond to the stages in Appendix E.

| | Raised when |
|---|---|
| Second digit | structural change, a proposition added or withdrawn, new empirical work |
| Third digit | typographical corrections, formatting, consistency of references |

Currently v0.29.18 (stage 47 of Appendix E).

## Licence

Text CC BY 4.0 / code MIT

## Handling of data

All the statistics used are public. The Employment Service Information Site of the Ministry
of Health, Labour and Welfare, however, publishes the filings of individual establishments
rather than aggregates. This text **uses them as input to statistical analysis and reports
only the results**. The collected corpus of per-firm data is not reproduced or
redistributed. The acquisition procedure is described in `data/README.md`.
