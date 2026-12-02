#!/usr/bin/env python3
"""
AGI100 指数の計算スクリプト（円建て・価格指数・等ウェイト・四半期リバランス）

使い方（Macのターミナルで）:
    pip3 install yfinance pandas matplotlib plotly
    python3 agi100_index.py

オプション:
    --start 2026-11-19   基準日（この日の指数を1000とする）
    --end   2026-12-31   終了日（省略時は今日）
    --set   100 | 50     AGI100（全100社）か AGI50（コアの50社）か
    --outdir 出力フォルダ（省略時はこのスクリプトと同じフォルダ）

出力:
    agi100_index.csv        指数の日次の値（比較対象の指数も含む）
    agi100_chart.png        指数のグラフ
    agi100_members.csv      各銘柄の騰落率（円建て）と現在のウェイト
    agi100_heatmap.html     テーマ別ヒートマップ（ブラウザで開く）
    agi100_missing.csv      株価が取れなかった銘柄（あれば）

ルール:
    - 株価は配当を含まない終値（分割は調整済み）。
    - すべて円に換算（各日の為替レートを使用）。
    - 基準日と、各四半期の最初の取引日に全銘柄を等ウェイトに戻す。
    - 市場の休場日は直前の終値を使う。
    - 基準日に株価がない銘柄（基準日より後に上場など）は、上場後の最初のリバランス日から組み入れる。
"""

import argparse
import os
import sys
from datetime import date

import pandas as pd

# (No, 区分, 企業名, Yahoo Financeのティッカー)
MEMBERS = [
    (1, "コア", "NVIDIA", "NVDA"),
    (2, "コア", "マイクロソフト", "MSFT"),
    (3, "コア", "アルファベット", "GOOGL"),
    (4, "コア", "Amazon", "AMZN"),
    (5, "コア", "Meta", "META"),
    (6, "コア", "Anthropic", "ANT"),
    (7, "コア", "SpaceX", "SPCX"),
    (8, "コア", "ブロードコム", "AVGO"),
    (9, "コア", "AMD", "AMD"),
    (10, "コア", "TSMC", "2330.TW"),
    (11, "コア", "ASML", "ASML.AS"),
    (12, "コア", "SKハイニックス", "000660.KS"),
    (13, "コア", "サムスン電子", "005930.KS"),
    (14, "コア", "マイクロン", "MU"),
    (15, "コア", "Arm", "ARM"),
    (16, "コア", "アリスタ・ネットワークス", "ANET"),
    (17, "コア", "アプライド マテリアルズ", "AMAT"),
    (18, "コア", "ラムリサーチ", "LRCX"),
    (19, "コア", "KLA", "KLAC"),
    (20, "コア", "GE ベルノバ", "GEV"),
    (21, "コア", "コンステレーション・エナジー", "CEG"),
    (22, "コア", "ビストラ", "VST"),
    (23, "コア", "ネクステラ・エナジー", "NEE"),
    (24, "コア", "シーメンス・エナジー", "ENR.DE"),
    (25, "コア", "シュナイダーエレクトリック", "SU.PA"),
    (26, "コア", "イートン", "ETN"),
    (27, "コア", "バーティブ", "VRT"),
    (28, "コア", "クアンタ・サービシズ", "PWR"),
    (29, "コア", "カメコ", "CCJ"),
    (30, "コア", "プリズミアン", "PRY.MI"),
    (31, "コア", "エクイニクス", "EQIX"),
    (32, "コア", "デジタル・リアルティ", "DLR"),
    (33, "コア", "コアウィーブ", "CRWV"),
    (34, "コア", "鴻海精密工業", "2317.TW"),
    (35, "コア", "クアンタ・コンピュータ", "2382.TW"),
    (36, "コア", "デルタ電子", "2308.TW"),
    (37, "コア", "ASEテクノロジー", "3711.TW"),
    (38, "コア", "HD現代エレクトリック", "267260.KS"),
    (39, "コア", "斗山エナビリティ", "034020.KS"),
    (40, "コア", "アドバンテスト", "6857.T"),
    (41, "コア", "東京エレクトロン", "8035.T"),
    (42, "コア", "ディスコ", "6146.T"),
    (43, "コア", "味の素", "2802.T"),
    (44, "コア", "ソフトバンクグループ", "9984.T"),
    (45, "コア", "キオクシア", "285A.T"),
    (46, "コア", "ダイフク", "6383.T"),
    (47, "コア", "三菱重工業", "7011.T"),
    (48, "コア", "フジクラ", "5803.T"),
    (49, "コア", "イビデン", "4062.T"),
    (50, "コア", "イーライリリー", "LLY"),
    (51, "拡張", "村田製作所", "6981.T"),
    (52, "拡張", "信越化学工業", "4063.T"),
    (53, "拡張", "日立製作所", "6501.T"),
    (54, "拡張", "古河電気工業", "5801.T"),
    (55, "拡張", "住友電気工業", "5802.T"),
    (56, "拡張", "KOKUSAI ELECTRIC", "6525.T"),
    (57, "拡張", "三菱商事", "8058.T"),
    (58, "拡張", "任天堂", "7974.T"),
    (59, "拡張", "Apple", "AAPL"),
    (60, "拡張", "JX金属", "5016.T"),
    (61, "拡張", "レゾナック", "4004.T"),
    (62, "拡張", "セコム", "9735.T"),
    (63, "拡張", "荏原製作所", "6361.T"),
    (64, "拡張", "三井化学", "4183.T"),
    (65, "拡張", "関西電力", "9503.T"),
    (66, "拡張", "キューデンHD（九州電力）", "642A.T"),
    (67, "拡張", "産業ファンド投資法人", "3249.T"),
    (68, "拡張", "安川電機", "6506.T"),
    (69, "拡張", "ファナック", "6954.T"),
    (70, "拡張", "ソニーグループ", "6758.T"),
    (71, "拡張", "ケイデンス・デザイン・システムズ", "CDNS"),
    (72, "拡張", "シノプシス", "SNPS"),
    (73, "拡張", "コマツ", "6301.T"),
    (74, "拡張", "アステラス製薬", "4503.T"),
    (75, "拡張", "コストコ", "COST"),
    (76, "拡張", "コヒレント", "COHR"),
    (77, "拡張", "ルメンタム", "LITE"),
    (78, "拡張", "コーニング", "GLW"),
    (79, "拡張", "アンフェノール", "APH"),
    (80, "拡張", "セレスティカ", "CLS"),
    (81, "拡張", "コンフォート・システムズUSA", "FIX"),
    (82, "拡張", "キャタピラー", "CAT"),
    (83, "拡張", "タレン・エナジー", "TLN"),
    (84, "拡張", "BWXテクノロジーズ", "BWXT"),
    (85, "拡張", "サンリオ", "8136.T"),
    (86, "拡張", "シンボティック", "SYM"),
    (87, "拡張", "インテュイティブ・サージカル", "ISRG"),
    (88, "拡張", "テスラ", "TSLA"),
    (89, "拡張", "フリーポート・マクモラン", "FCX"),
    (90, "拡張", "クラウドストライク", "CRWD"),
    (91, "拡張", "ネビウス", "NBIS"),
    (92, "拡張", "ASMインターナショナル", "ASM.AS"),
    (93, "拡張", "BEセミコンダクター", "BESI.AS"),
    (94, "拡張", "インフィニオン", "IFX.DE"),
    (95, "拡張", "ABB", "ABBN.SW"),
    (96, "拡張", "緯穎科技（Wiwynn）", "6669.TW"),
    (97, "拡張", "世芯電子（Alchip）", "3661.TW"),
    (98, "拡張", "メディアテック", "2454.TW"),
    (99, "拡張", "ハンミ半導体", "042700.KS"),
    (100, "拡張", "LSエレクトリック", "010120.KS"),
]

# 比較対象（円建てに換算して同じ基準日=1000にそろえる）
BENCHMARKS = {
    "NASDAQ-100 (QQQ)": "QQQ",
    "SOX (SOXX)": "SOXX",
    "TOPIX (1306)": "1306.T",
}

# ティッカーの末尾 → 通貨
SUFFIX_CCY = {
    ".T": "JPY", ".TW": "TWD", ".KS": "KRW", ".KQ": "KRW",
    ".DE": "EUR", ".PA": "EUR", ".MI": "EUR", ".AS": "EUR",
    ".SW": "CHF",
}

# 通貨 → 円への為替（Yahoo Financeのティッカー）
FX_TICKERS = {
    "USD": "JPY=X",     # 1ドル=何円
    "TWD": "TWDJPY=X",
    "KRW": "KRWJPY=X",
    "EUR": "EURJPY=X",
    "CHF": "CHFJPY=X",
}


def currency_of(ticker):
    for suffix, ccy in SUFFIX_CCY.items():
        if ticker.endswith(suffix):
            return ccy
    return "USD"


def download_closes(tickers, start, end):
    """終値（配当は調整しない・分割は調整済み）を取得する。"""
    import yfinance as yf

    data = yf.download(
        tickers, start=start, end=end, auto_adjust=False,
        progress=False, group_by="column", threads=True,
    )
    if data.empty:
        return pd.DataFrame()
    closes = data["Close"]
    if isinstance(closes, pd.Series):
        closes = closes.to_frame(name=tickers[0])
    return closes.dropna(how="all", axis=1)


def to_jpy(closes, fx):
    """各銘柄の終値を円に換算する。"""
    out = {}
    for t in closes.columns:
        ccy = currency_of(t)
        if ccy == "JPY":
            out[t] = closes[t]
        else:
            out[t] = closes[t] * fx[FX_TICKERS[ccy]]
    return pd.DataFrame(out)


def rebalance_dates(index_dates, base):
    """基準日と、各四半期の最初の取引日。"""
    dates = [base]
    quarters = pd.Series(index_dates, index=index_dates).groupby(
        [index_dates.year, index_dates.quarter]).first()
    for d in quarters:
        if d > base:
            dates.append(d)
    return sorted(set(dates))


def compute_index(prices_jpy, base, base_value=1000.0):
    """等ウェイト・四半期リバランスの価格指数を計算する。

    prices_jpy: 日付×銘柄の円建て終値（休場日は前日値で埋めてあること）
    戻り値: (指数のSeries, 最後のリバランス時点の株数のSeries)
    """
    prices = prices_jpy.loc[prices_jpy.index >= base]
    rebal = set(rebalance_dates(prices.index, prices.index[0]))
    level = pd.Series(index=prices.index, dtype=float)
    shares = None
    for d in prices.index:
        if shares is not None:
            level[d] = (shares * prices.loc[d]).sum()
        else:
            level[d] = base_value
        if d in rebal:
            row = prices.loc[d].dropna()
            row = row[row > 0]
            weight_value = level[d] / len(row)
            shares = (weight_value / row).reindex(prices.columns).fillna(0.0)
    return level, shares


# ---------------------------------------------------------------------------
# ヒートマップ
# ---------------------------------------------------------------------------

# 銘柄 → テーマ（ヒートマップのグループ分け）
THEMES = {
    "AI基盤・ソフト": ["MSFT", "GOOGL", "AMZN", "META", "ANT", "SPCX", "9984.T", "CRWD"],
    "半導体チップ": ["NVDA", "AVGO", "AMD", "ARM", "CDNS", "SNPS", "3661.TW", "2454.TW", "IFX.DE"],
    "メモリ": ["000660.KS", "005930.KS", "MU", "285A.T"],
    "半導体製造・装置": ["2330.TW", "ASML.AS", "AMAT", "LRCX", "KLAC", "6857.T", "8035.T", "6146.T",
                   "6525.T", "6361.T", "ASM.AS", "BESI.AS", "3711.TW", "042700.KS"],
    "材料・電子部品": ["2802.T", "4062.T", "6981.T", "4063.T", "5016.T", "4004.T", "4183.T", "APH"],
    "電力（発電・燃料）": ["CEG", "VST", "NEE", "CCJ", "TLN", "9503.T", "642A.T"],
    "電力設備・インフラ": ["GEV", "ENR.DE", "SU.PA", "ETN", "PWR", "PRY.MI", "2308.TW", "267260.KS",
                    "034020.KS", "7011.T", "6501.T", "5802.T", "CAT", "BWXT", "ABBN.SW", "010120.KS"],
    "データセンター・通信": ["VRT", "EQIX", "DLR", "CRWV", "NBIS", "ANET", "5803.T", "5801.T",
                    "COHR", "LITE", "GLW", "FIX", "3249.T"],
    "AIサーバー": ["2317.TW", "2382.TW", "6669.TW", "CLS"],
    "物理AI・機械": ["6383.T", "6506.T", "6954.T", "6301.T", "SYM", "ISRG", "TSLA", "6758.T"],
    "資源・商社": ["8058.T", "FCX"],
    "創薬": ["LLY", "4503.T"],
    "消費・IP・サービス": ["7974.T", "8136.T", "AAPL", "COST", "9735.T"],
}


def make_heatmap(prices_jpy, value_now, level_now, members, base, path, title):
    """テーマ別のツリーマップ（面積=指数の中のウェイト、色=円建て騰落率）をHTMLで出力する。"""
    import plotly.graph_objects as go

    theme_of = {t: th for th, ts in THEMES.items() for t in ts}
    name_of = {m[3]: m[2] for m in members}
    last = prices_jpy.index[-1]
    prev_idx = prices_jpy.index[prices_jpy.index < last]
    periods = {
        "1日": prev_idx[-1] if len(prev_idx) else last,
        "5日": prev_idx[-5] if len(prev_idx) >= 5 else prices_jpy.index[0],
        "基準日来": base,
    }
    ranges = {"1日": 3.0, "5日": 6.0, "基準日来": 15.0}

    leaves = []
    for t in prices_jpy.columns:
        if t not in name_of or value_now.get(t, 0) <= 0:
            continue
        w = value_now[t] / level_now * 100
        chg = {}
        for label, d in periods.items():
            p0, p1 = prices_jpy.loc[d, t], prices_jpy.loc[last, t]
            chg[label] = float((p1 / p0 - 1) * 100) if p0 and p0 > 0 else 0.0
        leaves.append((t, name_of[t], theme_of.get(t, "その他"), w, chg))

    ids, labels, parents, values, custom = [], [], [], [], []
    colors = {k: [] for k in periods}
    themes = {}
    for t, nm, th, w, chg in leaves:
        themes.setdefault(th, []).append((w, chg))
    for th, items in themes.items():
        tw = sum(w for w, _ in items)
        ids.append(th); labels.append(th); parents.append(""); values.append(tw)
        avg = {k: sum(w * c[k] for w, c in items) / tw for k in periods}
        contrib = {k: sum(w * c[k] for w, c in items) * level_now / 1e4 for k in periods}  # 指数ポイント（概算）
        for k in periods:
            colors[k].append(avg[k])
        custom.append([th, "", tw, contrib])
    for t, nm, th, w, chg in leaves:
        ids.append(t); labels.append(nm); parents.append(th); values.append(w)
        for k in periods:
            colors[k].append(chg[k])
        custom.append([nm, t, w, {k: w * chg[k] * level_now / 1e4 for k in periods}])

    def customdata(k):
        return [[c[0], c[1], c[2], colors[k][i], c[3][k]] for i, c in enumerate(custom)]

    scale = [[0.0, "#c62828"], [0.5, "#303030"], [1.0, "#2e7d32"]]
    hover = ("<b>%{customdata[0]}</b> %{customdata[1]}<br>"
             "騰落率: %{customdata[3]:+.2f}%<br>"
             "ウェイト: %{customdata[2]:.2f}%<br>"
             "寄与度: %{customdata[4]:+.2f}pt<extra></extra>")
    text = "<b>%{label}</b><br>%{customdata[3]:+.2f}%"

    first = "1日"
    fig = go.Figure(go.Treemap(
        ids=ids, labels=labels, parents=parents, values=values,
        branchvalues="total",
        customdata=customdata(first),
        marker=dict(colors=colors[first], colorscale=scale, cmid=0,
                    cmin=-ranges[first], cmax=ranges[first],
                    line=dict(width=1, color="#111")),
        texttemplate=text, hovertemplate=hover,
        textfont=dict(color="white"), tiling=dict(pad=2),
        pathbar=dict(visible=True),
    ))
    buttons = []
    for k in periods:
        buttons.append(dict(
            label=k, method="restyle",
            args=[{"marker.colors": [colors[k]], "customdata": [customdata(k)],
                   "marker.cmin": -ranges[k], "marker.cmax": ranges[k]}],
        ))
    fig.update_layout(
        title=dict(text=f"{title} ヒートマップ（{last.date()}）<br>"
                        "<sup>面積=指数ウェイト　色=円建て騰落率</sup>",
                   x=0.01, xref="paper", yref="container", y=1, yanchor="top",
                   pad=dict(t=14), font=dict(size=16)),
        margin=dict(t=100, l=6, r=6, b=6),
        paper_bgcolor="#1a1a1a", font=dict(color="white"),
        uniformtext=dict(minsize=8, mode="hide"),
        updatemenus=[dict(type="buttons", direction="right", x=0.0, xanchor="left",
                          y=1.0, yanchor="bottom", pad=dict(b=6),
                          buttons=buttons, showactive=True,
                          bgcolor="#dddddd", font=dict(color="black"))],
    )
    fig.write_html(path, include_plotlyjs=True, full_html=True,
                   config={"responsive": True, "displaylogo": False})


def write_site_index(outdir, name, summary_lines, last_date):
    """スマホ向けのトップページ（index.html）を書き出す。"""
    rows = "".join(f"<li>{s}</li>" for s in summary_lines)
    html = f"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{name}</title>
<style>
body{{font-family:-apple-system,BlinkMacSystemFont,"Hiragino Sans",sans-serif;
background:#111;color:#eee;margin:0;padding:16px;max-width:900px;margin:auto}}
a{{color:#7fc4ff}} h1{{font-size:1.4em;margin:.2em 0}}
.btn{{display:block;background:#2e7d32;color:#fff;text-align:center;padding:14px;
border-radius:10px;text-decoration:none;font-size:1.1em;margin:12px 0}}
img{{width:100%;border-radius:8px;background:#fff}} li{{margin:4px 0}}
small{{color:#999}}
</style></head><body>
<h1>{name}</h1>
<small>最終更新：{last_date}（円建て・価格指数・等ウェイト）</small>
<ul>{rows}</ul>
<a class="btn" href="{name.lower()}_heatmap.html">ヒートマップを開く</a>
<img src="{name.lower()}_chart.png" alt="{name} chart">
<p><a href="{name.lower()}_members.csv">銘柄別の騰落率（CSV）</a>　
<a href="{name.lower()}_index.csv">指数の推移（CSV）</a></p>
<p><small>シナリオ分析にもとづく自作指数です。投資助言ではありません。株価データ：Yahoo Finance（yfinance）</small></p>
</body></html>"""
    with open(os.path.join(outdir, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)


def main():
    p = argparse.ArgumentParser(description="AGI100 index (JPY, price return)")
    p.add_argument("--start", default="2026-11-19")
    p.add_argument("--end", default=None)
    p.add_argument("--set", choices=["100", "50"], default="100")
    p.add_argument("--outdir", default=os.path.dirname(os.path.abspath(__file__)))
    p.add_argument("--site", action="store_true", help="スマホ向けのトップページ index.html も書き出す")
    args = p.parse_args()

    end = args.end or (date.today() + pd.Timedelta(days=1)).isoformat()
    members = [m for m in MEMBERS if args.set == "100" or m[1] == "コア"]
    name = f"AGI{args.set}"
    tickers = [m[3] for m in members]

    # 休場日の前日値を使えるよう、基準日の少し前から取得する
    fetch_start = (pd.Timestamp(args.start) - pd.Timedelta(days=14)).date().isoformat()

    print(f"{name}: {len(tickers)}銘柄の株価を取得しています…")
    closes = download_closes(tickers, fetch_start, end)
    missing = [t for t in tickers if t not in closes.columns]

    print("為替レートを取得しています…")
    fx = download_closes(list(FX_TICKERS.values()), fetch_start, end)

    print("比較対象の指数を取得しています…")
    bench = download_closes(list(BENCHMARKS.values()), fetch_start, end)

    # すべての市場の営業日をそろえ、休場日は前日値で埋める
    all_dates = closes.index.union(fx.index).union(bench.index)
    all_dates = all_dates[all_dates.dayofweek < 5]
    closes = closes.reindex(all_dates).ffill()
    fx = fx.reindex(all_dates).ffill()
    bench = bench.reindex(all_dates).ffill()

    prices_jpy = to_jpy(closes, fx)
    bench_jpy = to_jpy(bench, fx)

    base = pd.Timestamp(args.start)
    if base not in prices_jpy.index:
        later = prices_jpy.index[prices_jpy.index >= base]
        if len(later) == 0:
            sys.exit("基準日以降のデータがありません。")
        base = later[0]

    not_at_base = [t for t in prices_jpy.columns if pd.isna(prices_jpy.loc[base, t])]
    level, shares = compute_index(prices_jpy, base)

    # 比較対象を基準日=1000にそろえる
    out = pd.DataFrame({name: level})
    for label, t in BENCHMARKS.items():
        if t in bench_jpy.columns and pd.notna(bench_jpy.loc[base, t]):
            out[label] = bench_jpy.loc[base:, t] / bench_jpy.loc[base, t] * 1000.0
    os.makedirs(args.outdir, exist_ok=True)
    out.round(2).to_csv(os.path.join(args.outdir, f"{name.lower()}_index.csv"),
                        index_label="date")

    # 銘柄ごとの騰落率と現在のウェイト
    last = prices_jpy.index[-1]
    value_now = shares * prices_jpy.loc[last]
    rows = []
    for no, tier, jp_name, t in members:
        if t not in prices_jpy.columns:
            continue
        p0 = prices_jpy.loc[base, t]
        p1 = prices_jpy.loc[last, t]
        rows.append({
            "No": no, "区分": tier, "企業名": jp_name, "ティッカー": t,
            "円建て騰落率(%)": round((p1 / p0 - 1) * 100, 2) if pd.notna(p0) else None,
            "現在のウェイト(%)": round(value_now.get(t, 0) / level[last] * 100, 2),
        })
    pd.DataFrame(rows).sort_values("円建て騰落率(%)", ascending=False).to_csv(
        os.path.join(args.outdir, f"{name.lower()}_members.csv"),
        index=False, encoding="utf-8-sig")

    if missing or not_at_base:
        pd.DataFrame(
            [{"ticker": t, "理由": "株価を取得できない"} for t in missing]
            + [{"ticker": t, "理由": "基準日に株価なし（次のリバランスから組み入れ）"}
               for t in not_at_base]
        ).to_csv(os.path.join(args.outdir, f"{name.lower()}_missing.csv"),
                 index=False, encoding="utf-8-sig")

    # グラフ
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(10, 5.5))
    for col in out.columns:
        lw = 2.4 if col == name else 1.2
        alpha = 1.0 if col == name else 0.7
        ax.plot(out.index, out[col], label=col, linewidth=lw, alpha=alpha)
    ax.axhline(1000, color="gray", linewidth=0.6, linestyle="--")
    change = (level.iloc[-1] / 1000 - 1) * 100
    ax.set_title(f"{name} (JPY, price return, equal weight): "
                 f"{level.iloc[-1]:.1f} ({change:+.1f}% since {base.date()})")
    ax.set_ylabel(f"Index ({base.date()} = 1000)")
    ax.legend(loc="upper left", frameon=False)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(args.outdir, f"{name.lower()}_chart.png"), dpi=150)

    try:
        make_heatmap(prices_jpy, value_now, level[last], members, base,
                     os.path.join(args.outdir, f"{name.lower()}_heatmap.html"), name)
        heatmap_ok = True
    except ImportError:
        heatmap_ok = False

    print()
    print(f"基準日: {base.date()}  最終日: {last.date()}")
    print(f"{name}: {level.iloc[-1]:.2f}（{change:+.2f}%）")
    for col in out.columns[1:]:
        print(f"  {col}: {out[col].iloc[-1]:.2f}（{out[col].iloc[-1] / 10 - 100:+.2f}%）")
    if missing:
        print(f"株価を取得できなかった銘柄: {', '.join(missing)}")
    if not_at_base:
        print(f"基準日に株価がない銘柄: {', '.join(not_at_base)}")
    if args.site:
        lines = [f"<b>{name}: {level.iloc[-1]:.2f}（{change:+.2f}%）</b>"]
        for col in out.columns[1:]:
            lines.append(f"{col}: {out[col].iloc[-1]:.2f}（{out[col].iloc[-1] / 10 - 100:+.2f}%）")
        write_site_index(args.outdir, name, lines, last.date())
    if not heatmap_ok:
        print("ヒートマップを作るには: pip3 install plotly")
    print(f"結果の保存先: {args.outdir}")


if __name__ == "__main__":
    main()
