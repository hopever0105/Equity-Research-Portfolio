"""LS ELECTRIC(010120) 밸류에이션 모델 — 2026-11-27 재조사. 단위: 억원(주당·배수·비율 제외). 실행: python valuation/LS ELECTRIC/model.py
원래 리포트: 2026-09-01 BUY 259,000원(기준주가 08-24 192,300원). 기준일 2026-11-27(금) · 기준주가 11-27 종가(네이버 기반 FinanceDataReader).
  예약 작업이 토요일로 옮겨져(11-26) 이번 주 마지막 거래일 종가를 쓴다.
자료: DART 연결재무제표(2021~3Q26) → fs_summary_2026-11-27.csv, 3Q26 분기보고서(11-16: 자기주식·수주잔고·부문 매출), 3Q26 잠정(10-21),
     단일판매·공급계약(08-24·10-01·10-13·10-19), 종속회사 유상증자(09-22, 유타 공장), LS메탈 영업양도(11-05), 단기차입 한도 증액(11-05),
     파생상품 손실(08-14). 피어 배수: tools/peers.py → peers_power_20261127.csv(2Q26까지 4개 분기 합).
방법: A. 2027E EPS × 전력기기 피어 PER 중앙값 60% + B. DCF(FCFF) − 순차입금 + 투자 금융자산 40%.
'BUY가 되기 위한 조건'(재조사 원칙 8)은 목표가와 따로 계산. 증권사 목표주가는 쓰지 않음(교차확인 표만). 출력: results.json
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from valuation.tools.beta import beta_kr
from valuation.tools.report_kit import rating_of
from valuation.tools.simple_val import hist, band
from valuation.tools.buy_cond import buy_price, solve_min, cond_price

ASOF = "2026-11-27"
ORIG = dict(date="2026-09-01", px_date="2026-08-24", rating="BUY", tp=259000, method="증권사 목표주가 가중평균 + 정성 조정 3%")
MAC = json.loads((HERE.parents[0] / "tools" / "macro_2026-11-27.json").read_text(encoding="utf-8"))
RF = MAC["ktb10y"]["value"] / 100
MRP = 0.07
G_T = 0.025                                                # 전력망 교체·데이터센터 장기 수요, 명목 성장 수준
TAX = 0.25                                                 # 9M26 순이익 / 세전이익 = 3,776 / 5,050 = 74.8%
W_A, W_B = 0.6, 0.4

# ───────────────────────── 시세
px = pd.read_csv(HERE / "price_fdr.csv", index_col=0, parse_dates=True)
px = px[px.index <= ASOF]
PRICE = float(px["Close"].iloc[-1])
w52 = px[px.index > pd.Timestamp(ASOF) - pd.Timedelta(days=365)]
HI52, LO52 = float(w52["High"].max()), float(w52["Low"].min())
PX_ORIG = float(px.loc[ORIG["px_date"], "Close"])
HI_SINCE = float(px.loc[ORIG["date"]:ASOF, "Close"].max()); HI_SINCE_D = str(px.loc[ORIG["date"]:ASOF, "Close"].idxmax().date())
HI_ALL = float(px["Close"].max()); HI_ALL_D = str(px["Close"].idxmax().date())
SH_ISSUED, TREASURY = 150_000_000, 1_182_130              # 3Q26 분기보고서
SH = SH_ISSUED - TREASURY                                  # 148,817,870
MCAP = PRICE * SH / 1e8

# ───────────────────────── 실적
FY, Q = hist("LS ELECTRIC", ASOF)
YRS = ["2021", "2022", "2023", "2024", "2025"]
M9 = {k: Q["20261Q"][k] + Q["20262Q"][k] + Q["20263Q"][k] for k in ("매출", "영업이익", "세전이익", "지배순이익")}
M9P = {k: Q["20251Q"][k] + Q["20252Q"][k] + Q["20253Q"][k] for k in ("매출", "영업이익", "세전이익", "지배순이익")}
EQ_3Q = Q["20263Q"]["지배자본"]
# 9월 말 재무상태표(억원): 단기차입금 6,243 + 유동성장기차입금 1,426 + 장기차입금 7,363 + 리스부채 354
DEBT = 6243.4 + 1425.9 + 7362.5 + 233.9 + 120.4
CASH = 7981.5
INVEST = 1134.8 + 108.5                                    # 당기손익·기타포괄 공정가치 금융자산(비유동)
NCI = 687.4
NETDEBT = DEBT - CASH
BACKLOG = 70430.0                                          # LS ELECTRIC 별도 수주잔고 2026-09-30 (연초 50,154, 9M 수주 44,877)
BACKLOG_BOY, ORDERS_9M, DELIV_9M = 50154.0, 44877.0, 24601.0
SEG_9M = dict(전력=54074.67, 자동화=4327.04, 금속=5134.38, IT=1191.83, 조정=-16414.53)   # 3Q26 누적, 연결조정 전
CAPEX_9M, DA_9M = 1511.3 + 65.8, 775.5 + 205.9

# ───────────────────────── 할인율
BETA = beta_kr("010120", ASOF, 2)
COE = RF + BETA["blume"] * MRP
KD = 0.042                                                 # 회사채 AA급 3년 수준(세전)
D_W = NETDEBT / (NETDEBT + MCAP)
WACC = COE * (1 - D_W) + KD * (1 - TAX) * D_W

# ───────────────────────── 피어 PER (TTM 2Q26)
PEER = pd.read_csv(HERE / "peers_power_20261127.csv")
PEER = PEER[PEER["PER"].notna()][["name", "PER", "PBR", "EV/EBITDA", "OPM"]]
PEER["name"] = PEER["name"].replace({"LS_ELECTRIC": "LS ELECTRIC"})
PEER_EX = PEER[PEER["name"] != "LS ELECTRIC"]
PEER_PER_MED = float(PEER_EX["PER"].median())

# ───────────────────────── 추정
SC = {"보수": dict(q4=18500, q4m=0.110, g27=0.10, m27=0.110, g28=0.05, m_lt=0.090, per=15.0),
      "기본": dict(q4=19500, q4m=0.120, g27=0.20, m27=0.125, g28=0.12, m_lt=0.105, per=PEER_PER_MED),
      "낙관": dict(q4=21000, q4m=0.130, g27=0.30, m27=0.140, g28=0.18, m_lt=0.120, per=25.0)}
G_LATE = [0.10, 0.08, 0.07, 0.06, 0.05, 0.04, 0.03, 0.03]   # 2029~2036
NONOP = -400.0                                              # 순이자·파생손익 등(9M26 −336억)
DA_R, CAPEX_R, NWC_R = 0.020, 0.032, 0.25                   # 9M26 감가상각 981억 / 매출 4.83조 = 2.0%, 설비투자 1,577억 = 3.3%
NI_Q4_ADJ = 0.0


def forecast(s):
    rev26 = M9["매출"] + s["q4"]; op26 = M9["영업이익"] + s["q4"] * s["q4m"]
    rows = [dict(year=2026, rev=rev26, op=op26, opm=op26 / rev26)]
    rev = rev26 * (1 + s["g27"]); rows.append(dict(year=2027, rev=rev, op=rev * s["m27"], opm=s["m27"]))
    rev *= 1 + s["g28"]; rows.append(dict(year=2028, rev=rev, op=rev * s["m27"], opm=s["m27"]))
    ms = np.linspace(s["m27"], s["m_lt"], len(G_LATE) + 1)[1:]
    for i, (g, m) in enumerate(zip(G_LATE, ms)):
        rev *= 1 + g; rows.append(dict(year=2029 + i, rev=rev, op=rev * m, opm=float(m)))
    prev_rev = FY["2025"]["매출"]
    for i, r in enumerate(rows):
        if i == 0:   # 2026E = 9M 실적 지배순이익 + 4Q 추정
            r["ni"] = M9["지배순이익"] + (s["q4"] * s["q4m"] + NONOP / 4) * (1 - TAX)
        else:
            r["ni"] = (r["op"] + NONOP) * (1 - TAX)
        r["eps"] = r["ni"] * 1e8 / SH
        r["da"] = r["rev"] * DA_R
        r["capex"] = r["rev"] * CAPEX_R
        r["dnwc"] = (r["rev"] - prev_rev) * NWC_R
        r["fcff"] = r["op"] * (1 - TAX) + r["da"] - r["capex"] - r["dnwc"]
        prev_rev = r["rev"]
    return rows


def dcf(rows, wacc):
    t0 = (pd.Timestamp("2026-12-31") - pd.Timestamp(ASOF)).days / 365
    r26 = rows[0]
    q4_share = (r26["rev"] - M9["매출"]) / r26["rev"]
    pv = r26["fcff"] * q4_share / (1 + wacc) ** (t0 / 2)
    for i, r in enumerate(rows[1:]):
        pv += r["fcff"] / (1 + wacc) ** (t0 + i + 0.5)
    tv = rows[-1]["fcff"] * (1 + G_T) / (wacc - G_T) / (1 + wacc) ** (t0 + len(rows) - 1)
    return (pv + tv - NETDEBT + INVEST - NCI) * 1e8 / SH, pv, tv


def value(s, wacc=None):
    rows = forecast(s)
    va = rows[1]["eps"] * s["per"]
    vb, pv, tv = dcf(rows, wacc or WACC)
    return dict(rows=rows, per=s["per"], va=va, vb=vb, pv=pv, tv=tv, tp=W_A * va + W_B * vb)


pser = px["Close"].astype(float)
PEBAND = band(pser, Q, SH, ASOF, start="2022-03-31", kind="per")
pe = pd.Series(PEBAND["series"]); PEBAND["median"] = float(pe.median()); PEBAND["q75"] = float(pe.quantile(.75))

OUT = {k: value(s) for k, s in SC.items()}
for v in OUT.values():
    v["upside"] = v["tp"] / PRICE - 1
Bs = OUT["기본"]
TP = int(round(Bs["tp"], -3))
UP = TP / PRICE - 1
RATING = rating_of(UP)

per_list = [15, PEER_PER_MED, 22, 25, 30]
m_list = [0.11, 0.125, 0.14]
SENS_P = dict(per=per_list, m=m_list, v=[[value(dict(SC["기본"], m27=m, per=p))["tp"] for p in per_list] for m in m_list])
w_list = [WACC - 0.02, WACC - 0.01, WACC, WACC + 0.01]
ml_list = [0.09, 0.105, 0.12]
SENS_D = dict(wacc=w_list, m=ml_list, v=[[dcf(forecast(dict(SC["기본"], m_lt=m)), w)[0] for w in w_list] for m in ml_list])

# ───────────────────────── BUY가 되기 위한 조건
BUYP = buy_price(PRICE)
need_per = solve_min(lambda p: value(dict(SC["기본"], per=p))["tp"], 10, 200, BUYP)
need_m27 = solve_min(lambda m: value(dict(SC["기본"], m27=m))["tp"], 0.10, 0.40, BUYP)       # 같은 매출일 때 필요한 2027 영업이익률
need_g27 = solve_min(lambda g: value(dict(SC["기본"], g27=g, m27=0.14))["tp"], 0, 3, BUYP)   # 영업이익률 14%일 때 필요한 2027 성장
rows_m = forecast(dict(SC["기본"], m27=need_m27)) if need_m27 else None
rows_g = forecast(dict(SC["기본"], g27=need_g27, m27=0.14)) if need_g27 is not None else None
PEAK = dict(rev=max(FY[y]["매출"] for y in YRS), op=max(FY[y]["영업이익"] for y in YRS), ni=max(FY[y]["지배순이익"] for y in YRS),
            rev_y=max(YRS, key=lambda y: FY[y]["매출"]), opm=max(FY[y]["영업이익"] / FY[y]["매출"] for y in YRS),
            opm_y=max(YRS, key=lambda y: FY[y]["영업이익"] / FY[y]["매출"]), q_opm=Q["20263Q"]["영업이익"] / Q["20263Q"]["매출"])
BUY = dict(buy_price=BUYP, need_per=need_per, base_eps27=Bs["rows"][1]["eps"],
           need_m27=need_m27, need_op27_m=rows_m[1]["op"] if rows_m else None,
           need_g27=need_g27, need_rev27=rows_g[1]["rev"] if rows_g else None, need_op27=rows_g[1]["op"] if rows_g else None,
           peak=PEAK, backlog=BACKLOG,
           cond=[dict(cond="지금 추정(기본) 그대로", px=cond_price(Bs["tp"])),
                 dict(cond="분기 매출 2.2조 이상 · 영업이익률 14% 이상 2개 분기 연속 + 별도 수주잔고 8조 이상(낙관 경로)", px=cond_price(OUT["낙관"]["tp"]))])

TTM_OP = Q["20254Q"]["영업이익"] + M9["영업이익"]
TTM_NI = Q["20254Q"]["지배순이익"] + M9["지배순이익"]
R = dict(asof=ASOF, price=PRICE, tp=TP, upside=UP, rating=RATING, mcap=MCAP, sh=SH, sh_issued=SH_ISSUED, treasury=TREASURY,
         hi52=HI52, lo52=LO52, px_orig=PX_ORIG, chg_since=PRICE / PX_ORIG - 1, hi_since=HI_SINCE, hi_since_d=HI_SINCE_D,
         hi_all=HI_ALL, hi_all_d=HI_ALL_D, orig=ORIG,
         hist={y: dict(rev=FY[y]["매출"], op=FY[y]["영업이익"], ni=FY[y]["지배순이익"], eq=FY[y]["지배자본"]) for y in YRS},
         q={k: dict(rev=Q[k]["매출"], op=Q[k]["영업이익"], ni=Q[k]["지배순이익"]) for k in ("20251Q", "20252Q", "20253Q", "20254Q", "20261Q", "20262Q", "20263Q")},
         m9=M9, m9p=M9P, debt=DEBT, cash=CASH, invest=INVEST, nci=NCI, netdebt=NETDEBT, eq_3q=EQ_3Q,
         backlog=BACKLOG, backlog_boy=BACKLOG_BOY, orders_9m=ORDERS_9M, deliv_9m=DELIV_9M, seg_9m=SEG_9M, capex_9m=CAPEX_9M, da_9m=DA_9M,
         rf=RF, mrp=MRP, beta=BETA, coe=COE, kd=KD, d_w=D_W, wacc=WACC, g_t=G_T, tax=TAX, w=(W_A, W_B), nonop=NONOP,
         peband=PEBAND, peer=PEER.to_dict("records"), peer_per_med=PEER_PER_MED,
         scen=OUT, scen_assump=SC, g_late=G_LATE, sens_p=SENS_P, sens_d=SENS_D, buy=BUY,
         ttm_op=TTM_OP, ttm_ni=TTM_NI, per_ttm=MCAP / TTM_NI, pbr=MCAP / EQ_3Q, per_27_now=PRICE / Bs["rows"][1]["eps"],
         per_26_now=PRICE / Bs["rows"][0]["eps"])
(HERE / "results.json").write_text(json.dumps(R, ensure_ascii=False, indent=1, default=float), encoding="utf-8")

if __name__ == "__main__":
    print(f"가격 {PRICE:,.0f} (08-24 {PX_ORIG:,.0f} {PRICE/PX_ORIG-1:+.1%}, 09-01 이후 최고 {HI_SINCE:,.0f} {HI_SINCE_D}, 전체 최고 {HI_ALL:,.0f} {HI_ALL_D}) 시총 {MCAP:,.0f}억 52주 {HI52:,.0f}/{LO52:,.0f}")
    print(f"beta {BETA['raw']:.2f}/{BETA['blume']:.2f} COE {COE:.4f} D/V {D_W:.3f} WACC {WACC:.4f} 피어PER {PEER_PER_MED:.1f} PER밴드 중앙 {PEBAND['median']:.1f} 현재 {PEBAND['now']:.1f}")
    print(f"TTM PER {MCAP/TTM_NI:.1f} PBR {MCAP/EQ_3Q:.2f} 순차입 {NETDEBT:,.0f}")
    for k, v in OUT.items():
        r = v["rows"]
        print(k, f"26E {r[0]['rev']:,.0f}/{r[0]['op']:,.0f}/{r[0]['ni']:,.0f} 27E {r[1]['rev']:,.0f}/{r[1]['op']:,.0f} EPS27 {r[1]['eps']:,.0f} A {v['va']:,.0f} B {v['vb']:,.0f} TP {v['tp']:,.0f} {v['upside']:+.1%}")
    print("TP", TP, RATING, f"{UP:+.1%}", f"PER27 {PRICE/Bs['rows'][1]['eps']:.1f}")
    print("BUY", {k: (round(v, 3) if isinstance(v, float) else v) for k, v in BUY.items() if k not in ("cond", "peak")}, [round(c["px"], -2) for c in BUY["cond"]])
