#!/usr/bin/env python3
"""
THE SILENT MARGIN - full 290-kommun analysis (self-discovering, resilient)
==========================================================================
Question: in how many Swedish kommuner is the foreign-citizen electorate
(eligible only in kommunval) larger than the 2022 margin between the top
two parties in kommunfullmaktige?

Verified method (pilots Sodertalje, Botkyrka, Stockholm, Aug 2026):
  KF_only = eligible(KF 2022) - eligible(RD 2022)   # conservative
  margin  = votes(#1) - votes(#2) in KF 2022
  silent  = KF_only * (1 - 0.40)                    # SCB group turnout ~40%
  FLAG A: KF_only > margin
  FLAG B: silent  > margin

No hard-coded file URLs: the script reads Valmyndigheten's radata index
page and discovers the current download links by keyword, so it survives
their site reorganisations. Deps: pandas (0.25+ ok), requests, openpyxl
Kalla: Valmyndigheten (fri att anvanda med kallhanvisning) + SCB.
"""
import io, re, sys, time, zipfile
import requests, pandas as pd

INDEX = "https://www.val.se/valresultat-och-statistik/statistik-och-data/radata-fran-val-2002-2022"
GROUP_TURNOUT = 0.40
UA = {"User-Agent": "silent-margin-analysis/1.0 (civic research; source cited)"}

def get(url, tries=4):
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=90)
            r.raise_for_status()
            print(f"[ok] {url} ({len(r.content):,} bytes)")
            return r.content
        except Exception as e:
            print(f"[retry {i+1}/{tries}] {url} -> {e}", file=sys.stderr)
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"FAILED after {tries} tries: {url}")

def discover_links():
    html = get(INDEX).decode("utf-8", "replace")
    links = re.findall(r'href="([^"]+)"', html)
    links = [l if l.startswith("http") else "https://www.val.se" + l for l in links]
    def find(*words):
        hits = [l for l in links if all(w in l.lower() for w in words)]
        if not hits:
            raise RuntimeError(f"No link matching {words} on index page - "
                               f"open {INDEX} and check current filenames.")
        print(f"[found] {words} -> {hits[0]}")
        return hits[0]
    # Show every "slutlig" 2022 link so failures are debuggable
    cand = [l for l in links if "slutlig" in l.lower() and "2022" in l]
    for l in cand:
        print("[candidate]", l)
    def pick(*words):
        hits = [l for l in cand if all(w in l.lower() for w in words)]
        return hits[0] if hits else None
    url_res = (pick("kommunfullmaktige") or pick("kommun") or
               pick("valresultat", "k"))
    if not url_res:
        raise RuntimeError("No kommun results link found - see [candidate] lines above.")
    print("[picked results]", url_res)
    url_elig = find("rostberattigade", "2022")
    return url_res, url_elig

def load_any_tables(content, name_hint=""):
    """Return list of DataFrames from zip/csv/xlsx content."""
    if content[:2] == b"PK" and not name_hint.endswith(".xlsx"):
        try:
            z = zipfile.ZipFile(io.BytesIO(content))
            out = []
            for n in z.namelist():
                if n.endswith(".csv"):
                    out.append(pd.read_csv(z.open(n), sep=";", dtype=str, encoding="utf-8"))
                elif n.endswith(".xlsx"):
                    out.append(pd.read_excel(z.open(n), dtype=str))
            if out:
                return out
        except zipfile.BadZipFile:
            pass
    try:
        return [pd.read_excel(io.BytesIO(content), dtype=str)]
    except Exception:
        return [pd.read_csv(io.BytesIO(content), sep=";", dtype=str, encoding="utf-8")]

def norm(df):
    df.columns = [re.sub(r"\s+", " ", str(c)).strip().lower() for c in df.columns]
    return df

def col(df, *cands):
    for c in df.columns:
        if any(k in c for k in cands):
            return c
    raise KeyError(f"none of {cands} in columns {list(df.columns)}")

def main():
    url_res, url_elig = discover_links()

    # ---- eligible per kommun per valtyp ----------------------------------
    sheets = pd.read_excel(io.BytesIO(get(url_elig)), sheet_name=None, header=None, dtype=str)
    elig = rd_c = kf_c = None
    for sname, raw in sheets.items():
        for i in range(min(25, len(raw))):
            row = [str(x) for x in raw.iloc[i].tolist()]
            short = [c for c in row if c != "nan" and len(c) < 45]
            if len(short) < 3:
                continue  # skip prose/info rows
            cand = raw.iloc[i+1:].copy()
            cand.columns = [re.sub(r"\s+", " ", str(c)).strip().lower() for c in raw.iloc[i]]
            def count_col(key):
                hits = [c for c in cand.columns
                        if key in c and "kod" not in c and "krets" not in c
                        and c not in ("kommun", "region", "l\u00e4n")]
                return hits[0] if hits else None
            r, k = count_col("riksdag"), (count_col("kommunfullm") or count_col("kommunval") or count_col("kommun"))
            if r and k:
                elig, rd_c, kf_c = cand, r, k
                print(f"[eligible] sheet '{sname}', header row {i}")
                print("[eligible all columns]", list(cand.columns))
                print(f"[eligible picks] RD='{r}'  KF='{k}'")
                break
        if elig is not None:
            break
    if elig is None:
        for sname, raw in sheets.items():
            print(f"--- sheet '{sname}' first rows ---")
            print(raw.head(6).to_string())
        raise RuntimeError("No sheet with riksdag+kommun columns found - see dumps above.")
    # kommun identity from the kommunkod column, repaired for Excel disease:
    # merged cells (value only on first row -> ffill) and stripped leading
    # zeros (numeric cast -> zero-pad to 4). Fail fast if not 290 kommuner.
    kk = elig["kommunkod"].astype(str).str.replace(r"\.0$", "", regex=True)
    kk = kk.where(~kk.isin(["nan", "None", ""]), None)
    kk = kk.ffill().str.replace(r"\D", "", regex=True).str.zfill(4)
    elig["kommunkod"] = kk
    for c in ("kommun", "kommunnamn"):
        if c in elig.columns:
            elig[c] = elig[c].ffill()
    n_k = elig["kommunkod"].nunique()
    print("[kommun sample]", elig[["valdistriktskod", "kommunkod"]].head(3).to_string(index=False).replace("\n", " | "))
    print(f"[kommun count] {n_k} distinct kommunkoder (expect ~290-291 incl. any total row)")
    if not 285 <= n_k <= 295:
        raise RuntimeError("Kommun repair failed - see sample above. Do NOT trust downstream output.")
    # keep only real district rows: drop kommun subtotals and the national total,
    # which double the sums (sanity check catches this if the structure changes)
    if "valdistriktskod" in elig.columns:
        dk = elig["valdistriktskod"].astype(str).str.replace(r"\D", "", regex=True)
        before = len(elig)
        elig = elig[dk.str.len() >= 5].copy()
        elig = elig.drop_duplicates(subset=["valdistriktskod"])
        print(f"[filter] kept {len(elig)} district rows of {before} total rows")
    kname = "kommun" if "kommun" in list(elig.columns) else ("kommunnamn" if "kommunnamn" in list(elig.columns) else None)
    if kname:
        elig = elig.loc[:, ~pd.Index(elig.columns).duplicated()]
    for c in (rd_c, kf_c):
        elig[c] = pd.to_numeric(elig[c], errors="coerce")
    agg = {rd_c: "sum", kf_c: "sum"}
    piv = elig.groupby("kommunkod", as_index=False).agg(agg).rename(columns={rd_c: "RD", kf_c: "KF"})
    if kname:
        piv = piv.merge(elig[["kommunkod", kname]].drop_duplicates("kommunkod"), on="kommunkod", how="left").rename(columns={kname: "kommun"})
    piv["kf_only"] = piv["KF"] - piv["RD"]
    print(f"[sanity] national totals: RD={piv['RD'].sum():,.0f} (expect ~7,770,000)  "
          f"KF={piv['KF'].sum():,.0f} (expect ~8,200,000)  kommuner={len(piv)} (expect 290)")
    if not (7_500_000 < piv["RD"].sum() < 8_100_000 and 7_900_000 < piv["KF"].sum() < 8_500_000):
        raise RuntimeError("Sanity check failed - wrong columns were summed. See picks above.")

    # ---- KF results: top-2 margin per kommun -----------------------------
    content = get(url_res)
    tabs = []
    try:
        sheets = pd.read_excel(io.BytesIO(content), sheet_name=None, header=None, dtype=str)
    except Exception:
        sheets = {"csv": None}
    if sheets.get("csv", "x") is None:
        tabs = [t for t in load_any_tables(content, url_res)]
    else:
        for sname, raw in sheets.items():
            hdr = None
            for i in range(min(15, len(raw))):
                cells = " ".join(str(x).lower() for x in raw.iloc[i].tolist())
                if ("kommun" in cells) and ("parti" in cells or "röster" in cells or "roster" in cells):
                    hdr = i; break
            if hdr is None:
                continue
            t = raw.iloc[hdr+1:].copy()
            t.columns = [re.sub(r"\s+", " ", str(c)).strip().lower() for c in raw.iloc[hdr]]
            t["__sheet"] = sname
            tabs.append(t)
    if not tabs:
        raise RuntimeError("No usable sheet found in results file - open it once in Excel and tell me its layout.")
    res = pd.concat(tabs, ignore_index=True)
    print("[results columns]", list(res.columns)[:15], "... sheets:", sorted({t["__sheet"].iloc[0] for t in tabs if "__sheet" in t}))
    res = res.loc[:, ~pd.Index(res.columns).duplicated()]
    try:
        rk = col(res, "kommunkod", "kommun kod", "distriktkod", "valdistriktskod")
    except KeyError:
        rk = col(res, "kod")
    res["__kk"] = res[rk].astype(str).str.replace(r"\D", "", regex=True).str[:4]
    # exact name first; otherwise the SHORTEST roster-ish column (titles are long)
    cand_v = [c for c in res.columns
              if ("roster" in c or "r\u00f6ster" in c)
              and "berattigade" not in c and "ber\u00e4ttigade" not in c]
    long_v = "r\u00f6ster" if "r\u00f6ster" in res.columns else ("roster" if "roster" in res.columns else (min(cand_v, key=len) if cand_v else None))
    print(f"[results picks] votes column='{long_v}'")
    if long_v and any("parti" in c for c in res.columns):
        # long format: one row per parti
        pcol = [c for c in res.columns if "parti" in c][0]
        res[long_v] = pd.to_numeric(res[long_v], errors="coerce")
        res = res.dropna(subset=[long_v])
        res = res[res[pcol].notna()]
        res = res[~res[pcol].astype(str).str.lower().str.contains(
            "total|summa|giltiga|ogiltiga|blank|r\u00f6stande|rostande|deltag|samtliga|antal|valdelt|ej r\u00f6st", na=False)]
        # ---- CALIBRATE against hand-verified ground truth ----------------
        # Sodertalje KF 2022 final: S=14,749  M=9,067 (Valmyndigheten/SVT).
        # Try reading strategies; keep the first that reproduces S within 2%.
        def strat_all(d): return d
        def strat_sheet(d): return d[d["__sheet"] == "roster_KF"] if "__sheet" in d else d
        def strat_dedup(d):
            keys = [c for c in ("valdistriktskod", pcol) if c in d.columns]
            return strat_sheet(d).drop_duplicates(subset=keys) if len(keys) == 2 else strat_sheet(d)
        def strat_noradet(d):
            dd = strat_sheet(d)
            return dd[dd["radetiketter"].isna()] if "radetiketter" in dd.columns else dd
        chosen = None
        for name, f in (("sheet_only", strat_sheet), ("sheet+dedup", strat_dedup),
                        ("sheet+noradet", strat_noradet), ("all_rows", strat_all)):
            d = f(res)
            s_tot = d[(d["__kk"] == "0181") &
                      d[pcol].astype(str).str.lower().str.contains("socialdemokrat")][long_v].sum()
            print(f"[calibrate] strategy '{name}': Sodertalje S = {s_tot:,.0f} (truth 14,749)")
            if 14_450 <= s_tot <= 15_050:
                chosen = (name, d); break
        if chosen is None:
            samp = res[res["__kk"] == "0181"]
            cols = [c for c in ("__sheet", "valdistriktskod", pcol, long_v) if c in samp.columns]
            print(samp[cols].head(20).to_string(index=False))
            raise RuntimeError("Calibration failed: no reading strategy matches ground truth. See sample rows above.")
        print(f"[calibrate] using strategy '{chosen[0]}'")
        res = chosen[1]
        kp = res.groupby(["__kk", pcol], as_index=False)[long_v].sum()
        top5 = kp[kp["__kk"] == "0181"].nlargest(5, long_v)
        print("[verify] Sodertalje top labels:")
        print(top5[[pcol, long_v]].to_string(index=False))
        # structural belt-and-braces: a totals row equals ~half of the naive
        # group sum (it duplicates all parties). A real party would need >92%
        # of the vote to reach 48% of that sum - none does. Drop >=48% rows.
        tot = kp.groupby("__kk")[long_v].transform("sum")
        kp = kp[kp[long_v] < 0.48 * tot]
        rows = []
        for kk, g in kp.groupby("__kk"):
            v = sorted(g[long_v].tolist(), reverse=True)
            if len(v) >= 2:
                rows.append({"__kk": kk, "margin": v[0] - v[1]})
        top2 = pd.DataFrame(rows)
        if top2.empty:
            raise RuntimeError(f"Margin table came out empty - votes column '{long_v}' had no usable numbers.")
    else:
        # wide format: one column per parti; exclude meta/total columns
        bad = ("kod", "namn", "kommun", "l\u00e4n", "lan", "krets", "distrikt", "region",
               "valdeltagande", "berattigade", "ber\u00e4ttigade", "giltiga", "ogiltiga",
               "totalt", "summa", "andel", "procent", "__")
        parties = [c for c in res.columns if not any(b in c for b in bad)]
        for c in parties:
            res[c] = pd.to_numeric(res[c], errors="coerce")
        parties = [c for c in parties if res[c].notna().sum() > 0]
        print("[results party columns]", parties)
        if len(parties) < 2:
            print("[results all columns]", list(res.columns))
            raise RuntimeError("Could not identify party vote columns - see list above.")
        summed = res.groupby("__kk")[parties].sum()
        def margin_row(row):
            top = sorted(row.values)[-2:]
            return top[1] - top[0]
        top2 = summed.apply(margin_row, axis=1).rename("margin").reset_index()
    top2 = top2.rename(columns={"__kk": "kommunkod"})


    # ---- join, flags, report ---------------------------------------------
    df = piv.merge(top2, on="kommunkod", how="inner")

    df["silent"] = (df["kf_only"] * (1 - GROUP_TURNOUT)).round()
    df["flag_group_gt_margin"] = df["kf_only"] > df["margin"]
    df["flag_silent_gt_margin"] = df["silent"] > df["margin"]
    df = df.sort_values("margin")

    # tripwire: hand-verified Sodertalje pilot (kommunkod 0181):
    # KF 77,540  RD 67,079  kf_only ~10,461  margin S-M 5,682 (2022 final)
    st = df[df["kommunkod"].astype(str) == "0181"]
    if len(st) != 1:
        raise RuntimeError("Tripwire: Sodertalje (0181) missing from results.")
    st_kf, st_m = float(st["kf_only"].iloc[0]), float(st["margin"].iloc[0])
    print(f"[tripwire] Sodertalje: kf_only={st_kf:,.0f} (expect ~10,000-11,000)  margin={st_m:,.0f} (expect ~5,700)")
    if not (8_000 < st_kf < 13_000 and 4_500 < st_m < 7_000):
        raise RuntimeError("Tripwire FAILED: computed values contradict the hand-verified pilot. Do NOT use this output.")
    n, a, b = len(df), int(df["flag_group_gt_margin"].sum()), int(df["flag_silent_gt_margin"].sum())
    print("=" * 60)
    print(f"Kommuner analysed:                              {n}")
    print(f"FLAG A  group > victory margin:                 {a}")
    print(f"FLAG B  non-voters alone > victory margin:      {b}")
    print("=" * 60)
    print("HEADLINE: In", b, "of", n, "kommuner, the eligible foreign")
    print("citizens who stayed home outnumbered the margin of victory.")
    df.to_csv("silent_margin_290.csv", index=False)
    print("Saved silent_margin_290.csv  (kalla: Valmyndigheten + SCB)")

if __name__ == "__main__":
    main()
