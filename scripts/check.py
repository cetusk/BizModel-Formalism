#!/usr/bin/env python3
"""文書の整合性を機械的に検査する。

これまで手作業で見落としてきた項目をまとめてある。
内容を変更したら必ず実行すること。

    python3 scripts/check.py           # PDF ログ・体裁を含む全検査（lualatex 3 回後）
    python3 scripts/check.py --static  # .tex の静的検査・日英パリティ検査のみ
"""
import argparse
import glob
import os
import re
import subprocess
import sys

SRC = "src"
EN_SRC = os.path.join("src", "en")

APPENDIX = {"appendix.tex", "app_revisions.tex"}

THEOREM_ENVS = ("proposition", "corollary", "remark", "example", "definition")
JP_ENV_WORDS = {
    "命題": "proposition",
    "系": "corollary",
    "注": "remark",
    "例": "example",
    "定義": "definition",
}
EN_ENV_WORDS = {
    "Proposition": "proposition",
    "Corollary": "corollary",
    "Remark": "remark",
    "Example": "example",
    "Definition": "definition",
}
JP_STRUCT_WORDS = {"部": "part", "章": "chapter", "節": "section"}
EN_STRUCT_WORDS = {
    "Part": "part",
    "Chapter": "chapter",
    "Section": "section",
    "Appendix": "appendix",
}

PAST = re.compile(
    r"(用いた|扱った|述べた|記録した|示した|導いた|確認した|得られた|判明した|であった|とした|できた)"
)

fail = 0


def err(msg):
    global fail
    print(f"  NG  {msg}")
    fail = 1


def ok(msg):
    print(f"  OK  {msg}")


def strip_comment(line):
    """LaTeX のコメント（非エスケープの % 以降）を取り除く。"""
    out = []
    i = 0
    while i < len(line):
        if line[i] == "%" and (i == 0 or line[i - 1] != "\\"):
            break
        out.append(line[i])
        i += 1
    return "".join(out)


def get_input_files(book_file):
    """book.tex / book-en.tex から \\input を再帰的にたどり全 .tex パスを返す。"""
    root_dir = os.path.dirname(book_file)
    files = []
    seen = set()

    def walk(path):
        norm = os.path.normpath(path)
        if norm in seen or not os.path.exists(norm):
            return
        seen.add(norm)
        files.append(norm)
        txt = open(norm, encoding="utf-8").read()
        for line in txt.splitlines():
            clean = strip_comment(line)
            for m in re.finditer(r"\\input\{([^}]+)\}", clean):
                rel = m.group(1)
                if not rel.endswith(".tex"):
                    rel += ".tex"
                # LaTeX の \input はメインファイルのあるディレクトリ基準で解決される
                cand = os.path.join(root_dir, rel)
                if not os.path.exists(cand):
                    cand = os.path.join(os.path.dirname(norm), rel)
                walk(cand)

    walk(book_file)
    return files


def build_order():
    r"""book.tex の \input 順に (ファイル名, その章の先頭章番号) を返す"""
    bt = open(os.path.join(SRC, "book.tex"), encoding="utf-8").read()
    order, n = [], 0
    for line in bt.splitlines():
        clean = strip_comment(line)
        for m in re.finditer(r"\\input\{([^}]+)\}", clean):
            name = os.path.basename(m.group(1))
            if not name.endswith(".tex"):
                name += ".tex"
            if name in APPENDIX:
                return order
            f = os.path.join(SRC, name)
            if not os.path.exists(f):
                continue
            order.append((name, n + 1))
            txt = open(f, encoding="utf-8").read()
            n += len(re.findall(r"^\\chapter\{", txt, re.M))
    return order


def iter_pdf_lines(path):
    """PDF ビルド時に有効な行のみ (lineno, clean_line) で返す（\\ifdefined\\HCode の HTML 側分岐を飛ばす）。"""
    in_hcode = False
    for lineno, raw in enumerate(open(path, encoding="utf-8"), 1):
        line = strip_comment(raw)
        if re.search(r"\\ifdefined\\HCode\b", line):
            if r"\else" in line:
                # \ifdefined\HCode\else は PDF 側が直後に続く
                continue
            in_hcode = True
            continue
        if in_hcode:
            if re.search(r"\\else\b", line) or re.search(r"\\fi\b", line):
                in_hcode = False
            continue
        yield lineno, line


def parse_structure(book_file):
    """book_file 配下の全 .tex を走査し、ラベル・種別・章番号・環境カウントを集める。"""
    files = get_input_files(book_file)
    labels = {}       # label -> dict(kind, file, line, chap)
    dup_labels = []
    counts = {
        "part": 0,
        "chapter": 0,
        "appendix_chapter": 0,
        "section": 0,
        "subsection": 0,
        **{e: 0 for e in THEOREM_ENVS},
    }
    in_appendix = False
    chap_num = 0

    for f in files:
        bn = os.path.basename(f)
        # 現在のラベル対象（直近の見出し・環境・キャプション）
        cur_kind = None
        env_stack = []
        for lineno, line in iter_pdf_lines(f):
            if not line.strip():
                continue
            if re.search(r"\\appendix\b", line):
                in_appendix = True

            # 見出し・環境・キャプション・ラベルを出現順にトークン化
            token_re = re.compile(
                r"\\(?P<cmd>part|chapter|section|subsection|subsubsection|captionof|caption|begin|end|label)"
                r"(?:\*?)?(?:\[[^\]]*\])?\{(?P<arg>[^}]*)\}"
            )
            for m in token_re.finditer(line):
                cmd, arg = m.group("cmd"), m.group("arg")
                if cmd == "part":
                    counts["part"] += 1
                    cur_kind = "part"
                elif cmd == "chapter":
                    if in_appendix:
                        counts["appendix_chapter"] += 1
                        cur_kind = "appendix"
                    else:
                        chap_num += 1
                        counts["chapter"] += 1
                        cur_kind = "chapter"
                elif cmd == "section":
                    counts["section"] += 1
                    cur_kind = "section"
                elif cmd == "subsection":
                    counts["subsection"] += 1
                    cur_kind = "section"
                elif cmd == "subsubsection":
                    cur_kind = "section"
                elif cmd == "captionof":
                    cur_kind = "table" if arg == "table" else "figure"
                elif cmd == "caption":
                    if "table" in env_stack:
                        cur_kind = "table"
                    elif "figure" in env_stack:
                        cur_kind = "figure"
                elif cmd == "begin":
                    env_stack.append(arg)
                    if arg in THEOREM_ENVS:
                        counts[arg] += 1
                        cur_kind = arg
                    elif arg in ("equation", "align", "gather", "multline"):
                        cur_kind = "equation"
                elif cmd == "end":
                    if env_stack and env_stack[-1] == arg:
                        env_stack.pop()
                    if arg in THEOREM_ENVS or arg in ("equation", "align", "gather", "multline"):
                        cur_kind = "section"
                elif cmd == "label":
                    if arg in labels:
                        dup_labels.append((arg, bn, lineno, labels[arg]["file"], labels[arg]["line"]))
                    labels[arg] = {
                        "kind": cur_kind or "unknown",
                        "file": bn,
                        "line": lineno,
                        "chap": None if in_appendix or chap_num == 0 else chap_num,
                    }

    return files, labels, dup_labels, counts


def load_aux_labels():
    """.aux から label の種別（部・章・節）を得る"""
    path = os.path.join(SRC, "book.aux")
    if not os.path.exists(path):
        print("book.aux がない。先に lualatex を通すか --static を指定すること")
        sys.exit(2)
    aux = open(path, encoding="utf-8", errors="replace").read()
    typ, num = {}, {}
    for m in re.finditer(r"\\newlabel\{([^}]+)\}\{\{([^}]*)\}", aux):
        lab, v = m.group(1), m.group(2)
        if lab.endswith("@cref"):
            continue
        if re.fullmatch(r"[IVX]+", v):
            typ[lab] = "part"
        elif re.fullmatch(r"\d+", v):
            typ[lab] = "chapter"
            num[lab] = int(v)
        elif re.fullmatch(r"[A-Z]", v):
            typ[lab] = "appendix"
        elif re.fullmatch(r"\d+\.\d+(\.\d+)?", v):
            typ[lab] = "section"
            num[lab] = int(v.split(".")[0])
    return typ, num


def check_log(jp_files):
    print("\n[1] LaTeX のログ")
    path = os.path.join(SRC, "book.log")
    if not os.path.exists(path):
        err("book.log がない")
        return
    log = open(path, encoding="utf-8", errors="replace").read()
    if "Output written on book.pdf" not in log:
        if "tex4ht" in log or "4ht.sty" in log:
            err("book.log が make4ht のもの。PDF ビルドを最後に流すこと")
        else:
            err("book.log に PDF 出力の記録がない。lualatex を通すこと")
        return
    newer = [
        os.path.basename(f)
        for f in jp_files
        if os.path.getmtime(f) > os.path.getmtime(path)
    ]
    if newer:
        err("book.log より新しい .tex がある: " + ", ".join(sorted(newer)[:5]))
        return
    ok("book.log は PDF ビルドのもので、.tex より新しい")
    if re.search(r"^!", log, re.M):
        err("LaTeX エラーがある")
        for line in re.findall(r"^!.*", log, re.M)[:5]:
            print(f"      {line}")
    else:
        ok("LaTeX エラーなし")
    for pat, name in [
        (r"Reference.*undefined", "未定義参照"),
        (r"Citation.*undefined", "未定義引用"),
        (r"multiply defined", "重複ラベル"),
        (r"Overfull \\hbox", "オーバーフル(hbox)"),
        (r"Overfull \\vbox", "オーバーフル(vbox)"),
    ]:
        n = len(re.findall(pat, log))
        if n:
            err(f"{name}: {n} 件")
        else:
            ok(f"{name}: 0")


def check_refs_and_types(jp_files, jp_labels, jp_dups, en_files, en_labels, en_dups, aux_typ=None):
    print("\n[2] 参照・引用の解決と型（日英）")
    # 重複ラベル
    for tag, dups in [("JP", jp_dups), ("EN", en_dups)]:
        if dups:
            for lab, f1, l1, f0, l0 in dups:
                err(f"[{tag}] 重複ラベル {lab}: {f0}:{l0} と {f1}:{l1}")
        else:
            ok(f"[{tag}] 重複ラベルなし")

    # ラベル接頭辞と実体の重大な食い違い（sec:/ch:/part: が表・図に付いている等）
    bind_err = 0
    for tag, labels in [("JP", jp_labels), ("EN", en_labels)]:
        for lab, info in labels.items():
            if lab.startswith(("sec:", "ch:", "part:")) and info["kind"] in ("table", "figure", *THEOREM_ENVS):
                err(f"[{tag}] {info['file']}:{info['line']} ラベル {lab} が {info['kind']} に付いている")
                bind_err += 1
    if not bind_err:
        ok("ラベルの結合先異常なし")

    # 未定義参照・未定義引用
    for tag, files, labels, app_path in [
        ("JP", jp_files, jp_labels, os.path.join(SRC, "appendix.tex")),
        ("EN", en_files, en_labels, os.path.join(EN_SRC, "appendix.tex")),
    ]:
        bib = set(re.findall(r"\\bibitem\{([^}]+)\}", open(app_path, encoding="utf-8").read()))
        undef_ref, undef_cite = [], []
        for f in files:
            bn = os.path.basename(f)
            for i, raw in enumerate(open(f, encoding="utf-8"), 1):
                line = strip_comment(raw)
                for m in re.finditer(r"\\(?:eq)?ref\{([^}]+)\}", line):
                    if m.group(1) not in labels:
                        undef_ref.append(f"{bn}:{i} {m.group(1)}")
                for m in re.finditer(r"\\cite(?:\[[^\]]*\])?\{([^}]+)\}", line):
                    for key in m.group(1).split(","):
                        key = key.strip()
                        if key and key not in bib:
                            undef_cite.append(f"{bn}:{i} {key}")
        if undef_ref:
            err(f"[{tag}] 未定義参照 ({len(undef_ref)} 件): {undef_ref[:5]}")
        else:
            ok(f"[{tag}] 未定義参照: 0")
        if undef_cite:
            err(f"[{tag}] 未定義引用 ({len(undef_cite)} 件): {undef_cite[:5]}")
        else:
            ok(f"[{tag}] 未定義引用: 0")

    # JP 参照型（部・章・節 および 命題・系・注・例・定義）
    n = 0
    ref_re_jp = re.compile(
        r"第(?:\\ref\{([^}]+)\}|\\texorpdfstring\{\\ref\{([^}]+)\}\}\{[^}]*\})(部|章|節)"
    )
    thm_re_jp = re.compile(r"(命題|系|注|例|定義)\\ref\{([^}]+)\}")
    for f in jp_files:
        bn = os.path.basename(f)
        for i, raw in enumerate(open(f, encoding="utf-8"), 1):
            line = strip_comment(raw)
            for m in ref_re_jp.finditer(line):
                lab = m.group(1) or m.group(2)
                want = JP_STRUCT_WORDS[m.group(3)]
                actual = (aux_typ.get(lab) if aux_typ else None) or (
                    jp_labels[lab]["kind"] if lab in jp_labels else None
                )
                if actual and actual != want:
                    err(f"[JP] {bn}:{i} {lab} を「{m.group(3)}」→ 実際は {actual}")
                    n += 1
            for m in thm_re_jp.finditer(line):
                want = JP_ENV_WORDS[m.group(1)]
                lab = m.group(2)
                actual = jp_labels[lab]["kind"] if lab in jp_labels else None
                if actual in THEOREM_ENVS and actual != want:
                    err(f"[JP] {bn}:{i} {lab} を「{m.group(1)}」→ 実際は {actual}")
                    n += 1

    # EN 参照型（Part/Chapter/Section/Appendix および Proposition/Corollary/Remark/Example/Definition）
    ref_re_en = re.compile(
        r"\b(Part|Chapter|Section|Appendix)(?:\s+|~)(?:\\ref\{([^}]+)\}|\\texorpdfstring\{\\ref\{([^}]+)\}\}\{[^}]*\})"
    )
    thm_re_en = re.compile(
        r"\b(Proposition|Corollary|Remark|Example|Definition)(?:\s+|~)\\ref\{([^}]+)\}"
    )
    for f in en_files:
        bn = os.path.basename(f)
        for i, raw in enumerate(open(f, encoding="utf-8"), 1):
            line = strip_comment(raw)
            for m in ref_re_en.finditer(line):
                want = EN_STRUCT_WORDS[m.group(1)]
                lab = m.group(2) or m.group(3)
                actual = en_labels[lab]["kind"] if lab in en_labels else None
                if actual and actual != want:
                    err(f"[EN] {bn}:{i} {m.group(1)} {lab} → actual is {actual}")
                    n += 1
            for m in thm_re_en.finditer(line):
                want = EN_ENV_WORDS[m.group(1)]
                lab = m.group(2)
                actual = en_labels[lab]["kind"] if lab in en_labels else None
                if actual in THEOREM_ENVS and actual != want:
                    err(f"[EN] {bn}:{i} {m.group(1)} {lab} → actual is {actual}")
                    n += 1
    if not n:
        ok("日英とも参照型の不整合なし")


def check_forward(num):
    """第 n 章から第 m 章（m>n）を過去形で参照していないか。"""
    print("\n[3] 過去形の前方参照")
    n = 0
    for name, base in build_order():
        f = os.path.join(SRC, name)
        if not os.path.exists(f):
            continue
        lines = open(f, encoding="utf-8").readlines()
        cur = base
        for i, raw in enumerate(lines, 1):
            line = strip_comment(raw)
            if re.match(r"\\chapter\{", line):
                for j in range(i, min(i + 3, len(lines))):
                    m = re.search(r"\\label\{([^}]+)\}", lines[j - 1])
                    if m and m.group(1) in num:
                        cur = num[m.group(1)]
                        break
                else:
                    cur += 1
            for m in re.finditer(r"\\ref\{([^}]+)\}", line):
                t = num.get(m.group(1))
                if t and t > cur and PAST.search(line):
                    err(f"{name}:{i} 第{cur}章 → 第{t}章 を過去形で参照")
                    n += 1
    if not n:
        ok("前方参照なし")


def check_orphans(jp_files, jp_labels, en_files, en_labels):
    print("\n[4] 未参照・未引用（日英）")
    for tag, files, labels, app_path in [
        ("JP", jp_files, jp_labels, os.path.join(SRC, "appendix.tex")),
        ("EN", en_files, en_labels, os.path.join(EN_SRC, "appendix.tex")),
    ]:
        defs = {lab for lab, info in labels.items() if info["kind"] in THEOREM_ENVS}
        refs = set()
        for f in files:
            s = "\n".join(strip_comment(l) for l in open(f, encoding="utf-8"))
            for m in re.finditer(r"\\ref\{([^}]+)\}", s):
                refs.add(m.group(1))
        un = sorted(defs - refs)
        if un:
            err(f"[{tag}] 未参照の命題等: {un}")
        else:
            ok(f"[{tag}] 命題等 {len(defs)} 件すべて参照されている")

        bib = set(re.findall(r"\\bibitem\{([^}]+)\}", open(app_path, encoding="utf-8").read()))
        cited = set()
        for f in files:
            s = "\n".join(strip_comment(l) for l in open(f, encoding="utf-8"))
            for m in re.finditer(r"\\cite(?:\[[^\]]*\])?\{([^}]+)\}", s):
                cited |= {x.strip() for x in m.group(1).split(",") if x.strip()}
        unc = sorted(bib - cited)
        if unc:
            err(f"[{tag}] 未引用の文献: {unc}")
        else:
            ok(f"[{tag}] 文献 {len(bib)} 件すべて引用されている")


def check_narration(jp_files, en_files):
    print("\n[5] 本文に経緯が混入していないか")
    pat_jp = re.compile(r"(草稿段階|草案では|議論の途上|誤りであった|不正確であった)")
    pat_en = re.compile(
        r"(in an earlier draft|during the drafting|was mistaken|was inaccurate)", re.I
    )
    n = 0
    for f in jp_files:
        if os.path.basename(f) == "app_revisions.tex":
            continue
        for i, raw in enumerate(open(f, encoding="utf-8"), 1):
            line = strip_comment(raw)
            if pat_jp.search(line):
                err(f"[JP] {os.path.basename(f)}:{i} {line.strip()[:55]}")
                n += 1
    for f in en_files:
        if os.path.basename(f) == "app_revisions.tex":
            continue
        for i, raw in enumerate(open(f, encoding="utf-8"), 1):
            line = strip_comment(raw)
            if pat_en.search(line):
                err(f"[EN] {os.path.basename(f)}:{i} {line.strip()[:55]}")
                n += 1
    if not n:
        ok("経緯の混入なし")


def check_pdf(jp_files):
    print("\n[6] PDF の体裁")
    pdf = os.path.join(SRC, "book.pdf")
    if not os.path.exists(pdf):
        err("book.pdf がない")
        return
    try:
        out = subprocess.run(
            ["pdftotext", "-layout", pdf, "-"], capture_output=True
        ).stdout.decode("utf-8", "replace")
    except FileNotFoundError:
        print("      pdftotext がないため省略")
        return
    pages = out.split("\f")
    blank = [i + 1 for i, p in enumerate(pages) if len(p.strip()) < 6]
    blank = [p for p in blank if p < len(pages)]
    if blank:
        err(f"白紙ページ: {blank}")
    else:
        ok(f"白紙なし（全 {len(pages) - 1} ページ）")

    long_tables = []
    for f in jp_files:
        if os.path.basename(f) == "book.tex":
            continue
        s = open(f, encoding="utf-8").read()
        for env in ("tabularx", "tabular"):
            for m in re.finditer(
                r"\\begin\{" + env + r"\}(?:\{[^}]*\})?\{[^}]*\}(.*?)\\end\{" + env + r"\}",
                s,
                re.S,
            ):
                rows = [r for r in m.group(1).split(r"\\") if "&" in r]
                if len(rows) >= 18:
                    line = s[: m.start()].count("\n") + 1
                    long_tables.append(f"{os.path.basename(f)}:{line} ({len(rows)}行)")
    if long_tables:
        print(f"  --  長い表（要確認）: {long_tables}")
    else:
        ok("18行を超える表なし")


def check_nesting(jp_files, en_files):
    print("\n[7] 環境の入れ子と構造（日英）")
    no_heading_envs = set(THEOREM_ENVS) | {
        "proof", "tabular", "tabularx", "table", "figure", "center",
        "equation", "align", "gather", "itemize", "enumerate",
    }
    n = 0
    tok_re = re.compile(
        r"\\(?P<cmd>begin|end|part|chapter|section|subsection|subsubsection)\*?\{(?P<arg>[^}]*)\}"
    )
    for tag, files in [("JP", jp_files), ("EN", en_files)]:
        for f in files:
            bn = os.path.basename(f)
            stack = []
            for i, line in iter_pdf_lines(f):
                for m in tok_re.finditer(line):
                    cmd, arg = m.group("cmd"), m.group("arg")
                    if cmd == "begin":
                        stack.append((arg, i))
                    elif cmd == "end":
                        if not stack or stack[-1][0] != arg:
                            top = stack[-1] if stack else ("<empty>", 0)
                            err(f"[{tag}] {bn}:{i} \\end{{{arg}}} が直前の \\begin{{{top[0]}}} (L{top[1]}) と不一致")
                            n += 1
                        else:
                            stack.pop()
                    else:
                        bad = [e for e, _ in stack if e in no_heading_envs]
                        if bad:
                            err(f"[{tag}] {bn}:{i} \\{cmd}{{{arg[:25]}}} が環境 {bad} の内部にある")
                            n += 1
            if stack:
                # book.tex は \begin{document} を開いて末尾で閉じるので全環境が閉じるはず
                err(f"[{tag}] {bn} 未閉鎖の環境: {stack}")
                n += 1
    if not n:
        ok("日英とも環境の入れ子異常なし")


def check_parity(jp_labels, jp_counts, en_files, en_labels, en_counts):
    print("\n[8] 日英パリティ")
    only_jp = sorted(set(jp_labels) - set(en_labels))
    only_en = sorted(set(en_labels) - set(jp_labels))
    if only_jp:
        err(f"JP のみにあるラベル ({len(only_jp)} 件): {only_jp[:10]}")
    if only_en:
        err(f"EN のみにあるラベル ({len(only_en)} 件): {only_en[:10]}")
    if not only_jp and not only_en:
        ok(f"日英のラベル集合が完全一致（{len(jp_labels)} 件）")

    # 文献キーの一致
    bib_jp = set(re.findall(r"\\bibitem\{([^}]+)\}", open(os.path.join(SRC, "appendix.tex"), encoding="utf-8").read()))
    bib_en = set(re.findall(r"\\bibitem\{([^}]+)\}", open(os.path.join(EN_SRC, "appendix.tex"), encoding="utf-8").read()))
    if bib_jp != bib_en:
        err(f"日英の文献キー不一致: JPのみ={sorted(bib_jp - bib_en)}, ENのみ={sorted(bib_en - bib_jp)}")
    else:
        ok(f"日英の文献キーが完全一致（{len(bib_jp)} 件）")

    # 構造要素カウントの一致
    mism = []
    for k in jp_counts:
        if jp_counts[k] != en_counts[k]:
            mism.append(f"{k}: JP={jp_counts[k]} vs EN={en_counts[k]}")
    if mism:
        err("日英の構造件数が不一致: " + ", ".join(mism))
    else:
        ok("日英の部・章・節・命題等の件数が完全一致")

    # 英語版に日本語文字が残っていないか（コメント行は除外）
    jp_char = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
    leaks = []
    for f in en_files:
        bn = os.path.basename(f)
        for i, raw in enumerate(open(f, encoding="utf-8"), 1):
            line = strip_comment(raw)
            if jp_char.search(line):
                leaks.append(f"{bn}:{i}: {line.strip()[:45]}")
    if leaks:
        err(f"英語版に日本語文字が残存 ({len(leaks)} 行): {leaks[:5]}")
    else:
        ok("英語版に日本語文字の残存なし")


def check_regressions(jp_files, en_files):
    print("\n[9] 記号衝突・旧記法の回帰検査")
    checks = [
        (re.compile(r"1\s*\+\s*r\s*\\sigma"), "リスク回避度に旧記号 r を使用（\\gamma にすべき）"),
        (re.compile(r"\\tau\s*=\s*E\(0\)\s*/\s*c"), "倒産時刻に旧記号 \\tau を使用（\\Tins にすべき）"),
        (re.compile(r"(?:27類型|27\s+types)"), "旧件数 27 類型（28 にすべき）"),
    ]
    n = 0
    for tag, files in [("JP", jp_files), ("EN", en_files)]:
        for f in files:
            bn = os.path.basename(f)
            if bn == "app_revisions.tex":
                continue
            for i, raw in enumerate(open(f, encoding="utf-8"), 1):
                line = strip_comment(raw)
                for pat, desc in checks:
                    if pat.search(line):
                        err(f"[{tag}] {bn}:{i} {desc}: {line.strip()[:50]}")
                        n += 1
    if not n:
        ok("旧記法・記号衝突の回帰なし")


def main():
    ap = argparse.ArgumentParser(description="BizModel-Formalism 整合性検査")
    ap.add_argument("--static", action="store_true", help="LaTeX ログ・PDF 体裁検査を省き静的検査と日英パリティのみ実行")
    args = ap.parse_args()

    print("=" * 56)
    print("BizModel-Formalism 整合性検査" + ("（静的モード）" if args.static else ""))
    print("=" * 56)

    jp_files, jp_labels, jp_dups, jp_counts = parse_structure(os.path.join(SRC, "book.tex"))
    en_files, en_labels, en_dups, en_counts = parse_structure(os.path.join(SRC, "book-en.tex"))

    aux_typ = None
    if args.static:
        num = {lab: info["chap"] for lab, info in jp_labels.items() if info["chap"] is not None}
    else:
        aux_typ, num = load_aux_labels()
        check_log(jp_files)

    check_refs_and_types(jp_files, jp_labels, jp_dups, en_files, en_labels, en_dups, aux_typ)
    check_forward(num)
    check_orphans(jp_files, jp_labels, en_files, en_labels)
    check_narration(jp_files, en_files)
    if not args.static:
        check_pdf(jp_files)
    check_nesting(jp_files, en_files)
    check_parity(jp_labels, jp_counts, en_files, en_labels, en_counts)
    check_regressions(jp_files, en_files)

    print("\n" + "=" * 56)
    print("すべて通過" if not fail else "問題あり")
    sys.exit(fail)


if __name__ == "__main__":
    main()
