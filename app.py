import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import io
import xlrd.book

# Sommige LinkedIn .xls-exports bevatten tekens (bijv. emoji) die xlrd niet kan decoderen
# (UnicodeDecodeError in unpack_SST_table). Vervang die tekens i.p.v. te crashen.
xlrd.book.unicode = lambda b, enc: b.decode(enc, errors="replace")

st.set_page_config(page_title="LinkedIn Analytics Dashboard", page_icon="🧬", layout="wide")

# LinkedIn-exports komen in de taal van het LinkedIn-account (NL of EN). Intern werkt de app met
# de Nederlandse sheetnamen; Engelse sheets/kolommen worden bij het laden hiernaartoe vertaald.
SHEET_EN_NL = {"All posts":"Alle bijdragen","Metrics":"Statistieken","New followers":"Nieuwe volgers",
               "Visitor metrics":"Statistieken over bezoekers","Location":"Locatie","Job function":"Functie",
               "Seniority":"Senioriteitsniveau","Industry":"Branche","Company size":"Bedrijfsgrootte"}
SHEET_NL_EN = {v: k for k, v in SHEET_EN_NL.items()}

def read_sheet(xl, nl_name, **kw):
    """Lees een sheet op Nederlandse naam, of op de Engelse equivalent als de export Engels is."""
    name = nl_name if nl_name in xl.sheet_names else SHEET_NL_EN.get(nl_name, nl_name)
    return pd.read_excel(xl, sheet_name=name, **kw)

ORANGE = "#EA5B0C"
BLUE   = "#08A4D4"
GREEN  = "#8CB63C"
GRAY   = "#888780"

DAG_NL = {"Monday":"Maandag","Tuesday":"Dinsdag","Wednesday":"Woensdag","Thursday":"Donderdag","Friday":"Vrijdag","Saturday":"Zaterdag","Sunday":"Zondag"}

MAAND_NL = {"januari":"01","februari":"02","maart":"03","april":"04","mei":"05","juni":"06","juli":"07","augustus":"08","september":"09","oktober":"10","november":"11","december":"12"}
MAAND_KORT = {"01":"Jan","02":"Feb","03":"Mrt","04":"Apr","05":"Mei","06":"Jun","07":"Jul","08":"Aug","09":"Sep","10":"Okt","11":"Nov","12":"Dec"}
def fmt_maand(ym):
    y, m = ym.split("-")
    return f"{MAAND_KORT.get(m, m)} {y}"

TRELLO_CLUSTER_MAP = {
    "Park ecosysteem":            "Park ecosysteem",
    "Onderwijs/Talent":           "Onderwijs/talent",
    "LSH":                        "Positionering sector (LSH)",
    "Internationale positionering":"Internationale bekendheid",
    "Lobby + politiek":           "Overheidsinstanties",
}

CLUSTER_DEF = {
    "Park ecosysteem":           {"type":"locatie","keys":["Randstad"]},
    # Zoektermen bevatten NL en EN varianten (een export heeft maar één taal, dus geen dubbeltelling).
    # Een term die met "=" begint moet exact overeenkomen i.p.v. "bevat".
    "Overheidsinstanties":       {"type":"mixed","branche_keys":["overheidsinstanties","Openbaar bestuur","Government Administration","Public Policy Offices"],"locatie_keys":["Brussel"]},  # "Brussel" zit ook in "Brussels" (EN)
    "Internationale bekendheid": {"type":"locatie","keys":["Boston","Parijs","Paris","Zürich","Berlijn","Berlin","Barcelona","London","Oxford","Cambridge","Kopenhagen","Copenhagen","Stockholm","München","Munich","Leuven","Louvain","Gent","Ghent","New York","India"]},
    "Positionering sector (LSH)":{"type":"branche","keys":["Biotechnologisch","Biotechnology Research","Geneesmiddelen","Pharmaceutical Manufacturing","Onderzoeksdiensten","Research Services","Medische praktijken","Medical Practices","Ziekenhuizen","Hospitals","medische apparatuur","Medical Equipment Manufacturing","diagnostisch","Diagnostic"]},
    "Onderwijs/talent":          {"type":"mixed","branche_keys":["onderwijs","Higher Education","Primary and Secondary Education","=Education"],"seniority_keys":["Stagiair","Training"],"functie_keys":["onderwijs","=Education"]},
}

st.markdown("""<style>
[data-testid="stMetric"]{background:#f7f7f5;border-radius:10px;padding:1rem}
[data-testid="stMetricLabel"]{font-size:12px!important;text-transform:uppercase;letter-spacing:.06em;color:#888!important}
[data-testid="stMetricValue"]{font-size:26px!important;font-weight:500!important}
.strategy-banner{background:#EA5B0C18;border-left:4px solid #EA5B0C;padding:.75rem 1rem;border-radius:0 8px 8px 0;font-size:14px;margin-bottom:1.5rem}
.section-head{font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.08em;color:#888;margin:1.5rem 0 .5rem}
</style>""", unsafe_allow_html=True)

@st.cache_data(show_spinner=False)
def load_content(file_bytes):
    xl = pd.ExcelFile(io.BytesIO(file_bytes), engine="xlrd")
    # header=1: rij 0 is een titelregel, rij 1 de kolomnamen. (Met skiprows=[0] erbij ging de eerste datarij verloren.)
    df_posts = read_sheet(xl, "Alle bijdragen", header=1)
    df_posts.columns = ["Titel","Link","Soort","Campagne","Geplaatst_door","Aangemaakt","Campagne_start","Campagne_eind","Doelgroep","Weergaven","Weergaven2","Weergaven_buiten","Klikken","CTR","Interessant","Commentaren","Reposts","Gevolgd","Engagement_pct","Type_content"]
    df_posts = df_posts[df_posts["Aangemaakt"].notna()].copy()
    df_posts["Aangemaakt"] = pd.to_datetime(df_posts["Aangemaakt"], errors="coerce")
    df_posts = df_posts[df_posts["Aangemaakt"].notna()]
    df_posts["Type_content"] = df_posts["Type_content"].fillna("Tekst/Afbeelding")
    df_posts["Dag"] = df_posts["Aangemaakt"].dt.day_name()
    df_posts["Maand"] = df_posts["Aangemaakt"].dt.to_period("M").astype(str)
    df_posts["Titel_kort"] = df_posts["Titel"].str.replace("\xa0"," ").str.replace("\n"," ").str.strip().str[:90]
    for col in ["Weergaven","Klikken","Interessant","Commentaren","Reposts"]:
        df_posts[col] = pd.to_numeric(df_posts[col], errors="coerce").fillna(0).astype(int)
    df_posts["Engagement_pct"] = pd.to_numeric(df_posts["Engagement_pct"], errors="coerce").fillna(0)*100
    df_posts["CTR"] = pd.to_numeric(df_posts["CTR"], errors="coerce").fillna(0)*100
    df_stats = read_sheet(xl, "Statistieken", header=1)
    df_stats.columns = ["Datum","Weergaven_spontaan","Weergaven_gesponsord","Weergaven_totaal","Unieke_weergaven","Klikken_spontaan","Klikken_gesponsord","Klikken_totaal","Reacties_spontaan","Reacties_gesponsord","Reacties_totaal","Comments_spontaan","Comments_gesponsord","Comments_totaal","Reposts_spontaan","Reposts_gesponsord","Reposts_totaal","Engagement_spontaan","Engagement_gesponsord","Engagement_totaal"]
    df_stats["Datum"] = pd.to_datetime(df_stats["Datum"], errors="coerce")
    df_stats = df_stats[df_stats["Datum"].notna()]
    return df_posts, df_stats

@st.cache_data(show_spinner=False)
def load_followers(file_bytes):
    xl = pd.ExcelFile(io.BytesIO(file_bytes), engine="xlrd")
    df_growth = read_sheet(xl, "Nieuwe volgers").rename(columns={"Date":"Datum","Total followers":"Totaal aantal volgers"})
    df_growth["Datum"] = pd.to_datetime(df_growth["Datum"])
    sheets = {s: read_sheet(xl, s) for s in ["Locatie","Functie","Senioriteitsniveau","Branche","Bedrijfsgrootte"]}
    return df_growth, sheets

@st.cache_data(show_spinner=False)
def load_visitors(file_bytes):
    xl = pd.ExcelFile(io.BytesIO(file_bytes), engine="xlrd")
    df_visits = read_sheet(xl, "Statistieken over bezoekers").rename(columns={
        "Date":"Datum",
        "Total page views (total)":"Totaal aantal paginaweergaven (totaal)",
        "Total unique visitors (total)":"Totaal aantal unieke bezoekers (totaal)"})
    df_visits["Datum"] = pd.to_datetime(df_visits["Datum"])
    sheets = {s: read_sheet(xl, s) for s in ["Locatie","Functie","Senioriteitsniveau","Branche","Bedrijfsgrootte"]}
    return df_visits, sheets

@st.cache_data(show_spinner=False)
def load_competitors(file_bytes):
    xl = pd.ExcelFile(io.BytesIO(file_bytes), engine="openpyxl")
    df = pd.read_excel(xl, sheet_name="COMPETITORS", header=1)
    df.columns = ["Pagina","Nieuwe_volgers","Bijdragen","Commentaren","Commentaren_per_dag","Reacties"]
    return df[df["Pagina"].notna()]

@st.cache_data(show_spinner=False)
def load_trello(file_bytes):
    df = pd.read_excel(io.BytesIO(file_bytes))
    df.columns = ["Label"] + [str(c).strip() for c in df.columns[1:]]
    df = df[df["Label"].notna()].copy()
    df["Label"] = df["Label"].astype(str).str.strip()
    df = df[df["Label"] != "nan"]
    # Drop totals row (purely numeric label or empty)
    df = df[~df["Label"].str.match(r'^\d+$')]
    df_long = df.melt(id_vars="Label", var_name="Maand_naam", value_name="Posts")
    df_long["Posts"] = pd.to_numeric(df_long["Posts"], errors="coerce").fillna(0).astype(int)
    # Convert Dutch month name to YYYY-MM (infer year from current data range)
    def to_ym(naam):
        naam_l = str(naam).lower().strip()
        m = MAAND_NL.get(naam_l)
        if not m: return None
        year = 2026
        return f"{year}-{m}"
    df_long["Maand"] = df_long["Maand_naam"].apply(to_ym)
    df_long = df_long[df_long["Maand"].notna()]
    return df_long

def base_layout(**kw):
    return dict(paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",font=dict(family="Helvetica Neue,sans-serif",size=12,color="#555"),margin=dict(l=0,r=0,t=24,b=0),**kw)

def horiz_bar(df, x_col, y_col, color, height=220, pct=False):
    fmt = lambda v: f"{v:.1f}%" if pct else f"{int(v):,}".replace(",",".")
    fig = go.Figure(go.Bar(x=df[x_col],y=df[y_col],orientation="h",marker_color=color,text=df[x_col].apply(fmt),textposition="outside"))
    fig.update_layout(**base_layout(height=height),xaxis=dict(showgrid=False,visible=False),yaxis=dict(showgrid=False))
    return fig

def post_table(df):
    d = df[["Titel_kort","Aangemaakt","Dag","Weergaven","Klikken","Interessant","Engagement_pct"]].copy()
    d["Aangemaakt"] = d["Aangemaakt"].dt.strftime("%Y-%m-%d")
    d["Dag"] = d["Dag"].map(DAG_NL)
    d["Engagement_pct"] = d["Engagement_pct"].round(1).astype(str)+"%"
    d.columns = ["Post","Datum","Dag","Views","Klikken","Likes","Engagement"]
    d["Views"] = d["Views"].apply(lambda v: f"{v:,}".replace(",","."))
    d["Klikken"] = d["Klikken"].apply(lambda v: f"{v:,}".replace(",","."))
    st.dataframe(d, use_container_width=True, hide_index=True)

def _sum_matches(df, key):
    """Som de volgers van alle rijen waarvan het label de zoekterm bevat ("=term" = exacte match)."""
    labels = df[df.columns[0]].astype(str).str.strip()
    if key.startswith("="):
        mask = labels.str.lower() == key[1:].lower()
    else:
        mask = labels.str.contains(key, na=False, case=False, regex=False)
    return int(pd.to_numeric(df.loc[mask, df.columns[1]], errors="coerce").fillna(0).sum())

def cluster_score(fol_sheets, name):
    c = CLUSTER_DEF[name]
    total = 0
    if c["type"] == "locatie":
        total += sum(_sum_matches(fol_sheets["Locatie"], k) for k in c["keys"])
    elif c["type"] == "branche":
        total += sum(_sum_matches(fol_sheets["Branche"], k) for k in c["keys"])
    elif c["type"] == "mixed":
        for sheet, dict_key in [("Locatie","locatie_keys"),("Branche","branche_keys"),("Senioriteitsniveau","seniority_keys"),("Functie","functie_keys")]:
            if dict_key in c:
                total += sum(_sum_matches(fol_sheets[sheet], k) for k in c[dict_key])
    return total

# ═══════════════ MAIN ═══════════════
st.markdown("## LinkedIn Analytics Dashboard")
st.sidebar.markdown("### Data uploads")
content_files = st.sidebar.file_uploader("Content export(s)", type=["xls"], accept_multiple_files=True)
followers_files = st.sidebar.file_uploader("Volgers exports (meerdere mag)", type=["xls"], accept_multiple_files=True)
visitors_file = st.sidebar.file_uploader("Bezoekers export", type=["xls"])
competitor_file = st.sidebar.file_uploader("Concurrenten export", type=["xlsx"])
trello_file = st.sidebar.file_uploader("Thema-overzicht (Trello)", type=["xlsx","xls"])

if not content_files:
    st.info("Upload minimaal de **Content export** via de sidebar. Volgers, Bezoekers en Concurrenten zijn optioneel.")
    st.stop()

with st.spinner("Data laden..."):
    all_posts,all_stats=[],[]
    for f in content_files:
        p,s=load_content(f.read()); all_posts.append(p); all_stats.append(s)
    df_posts=pd.concat(all_posts,ignore_index=True).drop_duplicates(subset=["Link"],keep="last").sort_values("Aangemaakt").reset_index(drop=True)
    df_stats=pd.concat(all_stats,ignore_index=True).drop_duplicates(subset=["Datum"],keep="last").sort_values("Datum").reset_index(drop=True)

all_months=sorted(df_posts["Maand"].unique())
default_idx = all_months.index("2026-04") if "2026-04" in all_months else len(all_months)-1
strategy_idx=st.sidebar.selectbox("Nieuwe strategie vanaf",options=all_months,index=default_idx)

fol_growth=fol_sheets=vis_data=vis_sheets=df_comp=None
fol_history = []  # list of (date, clusters_dict)
if followers_files:
    # Load all followers exports, sort by date
    fol_loaded = []
    for ff in followers_files:
        g, s = load_followers(ff.read())
        export_date = g["Datum"].max()
        clusters = {c: cluster_score(s, c) for c in CLUSTER_DEF.keys()}
        fol_loaded.append((export_date, g, s, clusters))
    fol_loaded.sort(key=lambda x: x[0])
    # Combine all growth data across exports, deduplicate by date
    fol_growth = pd.concat([g for _, g, _, _ in fol_loaded], ignore_index=True)
    fol_growth = fol_growth.drop_duplicates(subset=["Datum"], keep="last").sort_values("Datum").reset_index(drop=True)
    fol_sheets = fol_loaded[-1][2]
    # Build history for trend chart
    fol_history = [(d, cl) for d, g, s, cl in fol_loaded]
if visitors_file: vis_data,vis_sheets=load_visitors(visitors_file.read())
if competitor_file: df_comp=load_competitors(competitor_file.read())
df_trello = load_trello(trello_file.read()) if trello_file else None

df_stats_m=df_stats.copy(); df_stats_m["Maand"]=df_stats_m["Datum"].dt.to_period("M").astype(str)
monthly=df_stats_m.groupby("Maand").agg(Weergaven=("Weergaven_totaal","sum"),Klikken=("Klikken_totaal","sum"),Reacties=("Reacties_totaal","sum"),Comments=("Comments_totaal","sum"),Reposts=("Reposts_totaal","sum")).reset_index()
monthly["Engagement_rate"]=(monthly["Klikken"]+monthly["Reacties"]+monthly["Comments"]+monthly["Reposts"])/monthly["Weergaven"].replace(0,pd.NA)*100
days=df_posts[df_posts["Dag"].isin(DAG_NL)].groupby("Dag").agg(Gem_weergaven=("Weergaven","mean"),Gem_engagement=("Engagement_pct","mean"),Aantal_posts=("Titel_kort","count")).reset_index()
posts_new=df_posts[df_posts["Maand"]>=strategy_idx]; posts_old=df_posts[df_posts["Maand"]<strategy_idx]
# Only posts with actual views, use median to avoid outlier distortion
avg_new=posts_new[posts_new["Weergaven"]>0]["Engagement_pct"].median() if len(posts_new[posts_new["Weergaven"]>0]) else 0
avg_old=posts_old[posts_old["Weergaven"]>0]["Engagement_pct"].median() if len(posts_old[posts_old["Weergaven"]>0]) else 0

# Period subtitle
periode_van = df_stats["Datum"].min().strftime("%d %b %Y")
periode_tot = df_stats["Datum"].max().strftime("%d %b %Y")
n_exports = len(content_files)
st.caption(f"📅 Periode: {periode_van} – {periode_tot} · {n_exports} export(s) · {len(df_posts)} posts")

st.markdown(f'<div class="strategy-banner">📌 Nieuwe strategie gestart vanaf <strong>{strategy_idx}</strong> — data vóór deze maand is de baseline.</div>',unsafe_allow_html=True)
periode_van = df_stats["Datum"].min().strftime("%b %Y")
periode_tot = df_stats["Datum"].max().strftime("%b %Y")
# Growth calculations vs first half of period
half = len(monthly) // 2
views_first = int(monthly.iloc[:half]["Weergaven"].sum()) if half > 0 else 0
views_second = int(monthly.iloc[half:]["Weergaven"].sum()) if half > 0 else 0
views_growth = ((views_second - views_first) / views_first * 100) if views_first > 0 else 0
posts_first = len(df_posts[df_posts["Maand"] <= monthly.iloc[half-1]["Maand"]]) if half > 0 else 0
posts_second = len(df_posts[df_posts["Maand"] > monthly.iloc[half-1]["Maand"]]) if half > 0 else 0
posts_growth = ((posts_second - posts_first) / posts_first * 100) if posts_first > 0 else 0
mid = monthly.iloc[half]["Maand"] if half < len(monthly) else periode_tot

c1,c2,c3,c4,c5=st.columns(5)
c1.metric(
    f"Weergaven ({periode_van} – {periode_tot})",
    f"{int(monthly['Weergaven'].sum()):,}".replace(",","."),
    delta=f"{views_growth:+.0f}% ({mid}+) vs eerder",
    help=f"Eerste helft: {views_first:,} · Tweede helft: {views_second:,}".replace(",",".")
)
c2.metric("Beste maand", monthly.loc[monthly['Weergaven'].idxmax(),'Maand'], f"{int(monthly['Weergaven'].max()):,} views".replace(",","."))
c3.metric(
    f"Posts ({periode_van} – {periode_tot})",
    len(df_posts),
    delta=f"{posts_growth:+.0f}% ({mid}+) vs eerder",
    help=f"Eerste helft: {posts_first} posts · Tweede helft: {posts_second} posts"
)
# Follower growth % — requires followers file
if fol_growth is not None:
    import os, json
    _cfg = os.path.join(os.path.dirname(__file__), "config.json")
    _cur = 24875
    if os.path.exists(_cfg):
        try: _cur = json.load(open(_cfg)).get("current_total", 24875)
        except: pass
    _new = int(fol_growth["Totaal aantal volgers"].sum())
    _start = _cur - _new
    _fol_pct = (_new / _start * 100) if _start > 0 else 0
    c5.metric(
        f"Volgers groei ({periode_van} – {periode_tot})",
        f"+{_new:,}".replace(",","."),
        delta=f"{_fol_pct:+.1f}% t.o.v. startdatum",
        help=f"Van {_start:,} naar {_cur:,} volgers".replace(",",".")
    )
with c4:
    eng_arrow = "+" if avg_new >= avg_old else "-"
    eng_delta = abs(avg_new - avg_old)
    st.markdown(f'<div style="background:#EA5B0C;border-radius:10px;padding:1rem;"><div style="font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:rgba(255,255,255,0.75);margin-bottom:4px;">Gem. engagement nieuwe strategie</div><div style="font-size:26px;font-weight:500;color:white;">{avg_new:.1f}%</div><div style="font-size:13px;color:rgba(255,255,255,0.85);margin-top:2px;">{eng_arrow}{eng_delta:.1f}% vs baseline</div></div>', unsafe_allow_html=True)
st.markdown("---")

tab_names=["📊 Content"]
if fol_growth is not None: tab_names.append("👥 Volgers")
if vis_data is not None: tab_names.append("👁 Bezoekers")
if fol_sheets is not None: tab_names.append("🎯 Strategie clusters")
if df_comp is not None: tab_names.append("🏆 Concurrenten")
tab_objs=st.tabs(tab_names)
tm={n:o for n,o in zip(tab_names,tab_objs)}

# ── CONTENT TAB ──
with tm["📊 Content"]:
    st.markdown('<p class="section-head">Maandelijks bereik</p>',unsafe_allow_html=True)
    ctrl1, ctrl2 = st.columns([3,1])
    with ctrl1:
        mc=st.radio("Metric",["Weergaven","Klikken","Reacties","Engagement %"],horizontal=True,label_visibility="collapsed")
    with ctrl2:
        show_eng=st.toggle("Mediaan engagement %", value=False)
    bar_colors=[ORANGE if m>=strategy_idx else BLUE for m in monthly["Maand"]]
    if mc == "Engagement %":
        y_vals = monthly["Engagement_rate"]
        fmt_fn = lambda v: f"{v:.2f}%" if pd.notna(v) else ""
    else:
        y_vals = monthly[mc]
        fmt_fn = lambda v: f"{v/1000:.1f}k" if v>=1000 else str(v)
    fig_m=go.Figure(go.Bar(x=monthly["Maand"],y=y_vals,marker_color=bar_colors,text=y_vals.apply(fmt_fn),textposition="outside",textfont=dict(size=10)))
    if show_eng:
        monthly_eng=df_posts[df_posts["Weergaven"]>0].groupby("Maand")["Engagement_pct"].median().reset_index()
        monthly_eng.columns=["Maand","Mediaan_eng"]
        fig_m.add_trace(go.Scatter(x=monthly_eng["Maand"],y=monthly_eng["Mediaan_eng"],mode="lines+markers",name="Mediaan engagement %",line=dict(color=GREEN,width=2),marker=dict(size=6),yaxis="y2",hovertemplate="%{x}<br>Mediaan engagement: %{y:.2f}%<extra></extra>"))
        fig_m.update_layout(yaxis2=dict(overlaying="y",side="right",showgrid=False,ticksuffix="%",title="Engagement %"))
    yaxis_cfg=dict(showgrid=True,gridcolor="#eee",ticksuffix="%" if mc=="Engagement %" else "")
    fig_m.update_layout(**base_layout(height=300),xaxis=dict(tickangle=-45,showgrid=False),yaxis=yaxis_cfg,bargap=0.35,legend=dict(orientation="h",y=1.08))
    fig_m.add_annotation(x=0.01,y=1.06,xref="paper",yref="paper",text=f"<b style='color:{ORANGE}'>■</b> Nieuwe strategie &nbsp; <b style='color:{BLUE}'>■</b> Baseline",showarrow=False,font=dict(size=11,color="#888"),align="left")
    st.plotly_chart(fig_m,use_container_width=True)

    col_e,col_r=st.columns(2)
    with col_e:
        st.markdown('<p class="section-head">Engagement per dag</p>',unsafe_allow_html=True)
        es=days.sort_values("Gem_engagement",ascending=True)
        st.plotly_chart(horiz_bar(es.assign(D=es["Dag"].map(DAG_NL)),"Gem_engagement","D",ORANGE,pct=True),use_container_width=True)
    with col_r:
        st.markdown('<p class="section-head">Bereik per dag</p>',unsafe_allow_html=True)
        rs=days.sort_values("Gem_weergaven",ascending=True)
        st.plotly_chart(horiz_bar(rs.assign(D=rs["Dag"].map(DAG_NL)),"Gem_weergaven","D",BLUE),use_container_width=True)

    st.markdown('<p class="section-head">Per auteur</p>',unsafe_allow_html=True)
    aut_maanden = ["Alle maanden"] + sorted(df_posts["Maand"].unique())
    aut_filter = st.multiselect("Filter op maand", options=aut_maanden[1:], placeholder="Alle maanden", label_visibility="collapsed")
    aut_df = df_posts[df_posts["Maand"].isin(aut_filter)] if aut_filter else df_posts
    aut=aut_df.groupby("Geplaatst_door").agg(Posts=("Titel_kort","count"),Gem_views=("Weergaven","mean"),Gem_eng=("Engagement_pct","mean"),Totaal=("Weergaven","sum")).round(1).sort_values("Gem_eng",ascending=False).reset_index()
    aut["Gem_views"]=aut["Gem_views"].apply(lambda v:f"{int(v):,}".replace(",","."))
    aut["Totaal"]=aut["Totaal"].apply(lambda v:f"{int(v):,}".replace(",","."))
    aut["Gem_eng"]=aut["Gem_eng"].apply(lambda v:f"{v:.1f}%")
    aut.columns=["Auteur","Posts","Gem. views","Gem. engagement","Totaal views"]
    st.dataframe(aut,use_container_width=True,hide_index=True)

    st.markdown('<p class="section-head">Formaat performance</p>',unsafe_allow_html=True)
    fmt_df = df_posts[df_posts["Weergaven"]>0].groupby("Type_content").agg(
        Posts=("Titel_kort","count"),
        Gem_views=("Weergaven","median"),
        Gem_eng=("Engagement_pct","median"),
        Totaal_views=("Weergaven","sum"),
    ).reset_index()
    fmt_df = fmt_df[fmt_df["Posts"] >= 2]  # minimaal 2 posts voor betrouwbaarheid
    f1, f2 = st.columns(2)
    with f1:
        st.caption("Mediaan engagement % per formaat")
        fe = fmt_df.sort_values("Gem_eng", ascending=True)
        fig_fe = go.Figure(go.Bar(
            x=fe["Gem_eng"], y=fe["Type_content"], orientation="h",
            marker_color=ORANGE, text=fe["Gem_eng"].apply(lambda v: f"{v:.1f}%"),
            textposition="outside",
            customdata=fe["Posts"],
            hovertemplate="<b>%{y}</b><br>Mediaan engagement: %{x:.1f}%<br>%{customdata} posts<extra></extra>",
        ))
        fig_fe.update_layout(**base_layout(height=max(200, len(fe)*40)),
            xaxis=dict(showgrid=False, visible=False), yaxis=dict(showgrid=False))
        st.plotly_chart(fig_fe, use_container_width=True)
    with f2:
        st.caption("Mediaan bereik (views) per formaat")
        fv = fmt_df.sort_values("Gem_views", ascending=True)
        fig_fv = go.Figure(go.Bar(
            x=fv["Gem_views"], y=fv["Type_content"], orientation="h",
            marker_color=BLUE, text=fv["Gem_views"].apply(lambda v: f"{int(v):,}".replace(",",".")),
            textposition="outside",
            customdata=fv["Posts"],
            hovertemplate="<b>%{y}</b><br>Mediaan views: %{x:,}<br>%{customdata} posts<extra></extra>",
        ))
        fig_fv.update_layout(**base_layout(height=max(200, len(fv)*40)),
            xaxis=dict(showgrid=False, visible=False), yaxis=dict(showgrid=False))
        st.plotly_chart(fig_fv, use_container_width=True)

    st.markdown('<p class="section-head">Top posts</p>',unsafe_allow_html=True)
    t1,t2,t3=st.tabs(["Meeste views","Hoogste engagement","Nieuwe strategie"])
    with t1: post_table(df_posts.sort_values("Weergaven",ascending=False).head(10))
    with t2: post_table(df_posts[df_posts["Engagement_pct"]>0].sort_values("Engagement_pct",ascending=False).head(10))
    with t3:
        np_=df_posts[df_posts["Maand"]>=strategy_idx].sort_values("Weergaven",ascending=False)
        post_table(np_.head(10)) if len(np_) else st.info("Nog geen posts in nieuwe strategie periode.")

    st.markdown('<p class="section-head">Views vs engagement</p>',unsafe_allow_html=True)
    sc=df_posts[df_posts["Weergaven"]>0].copy()
    sc["Periode"]=sc["Maand"].apply(lambda m:"Nieuwe strategie" if m>=strategy_idx else "Baseline")
    fig_sc=px.scatter(sc,x="Weergaven",y="Engagement_pct",color="Periode",color_discrete_map={"Nieuwe strategie":ORANGE,"Baseline":BLUE},hover_data={"Titel_kort":True,"Aangemaakt":True,"Engagement_pct":":.1f"},labels={"Weergaven":"Views","Engagement_pct":"Engagement %"})
    fig_sc.update_traces(marker=dict(size=8,opacity=0.7))
    fig_sc.update_layout(**base_layout(height=320),legend=dict(orientation="h",y=1.08))
    st.plotly_chart(fig_sc,use_container_width=True)

# ── VOLGERS TAB ──
if "👥 Volgers" in tm:
    with tm["👥 Volgers"]:
        total_new=int(fol_growth["Totaal aantal volgers"].sum())
        # Load saved follower count from config file
        import os, json
        config_path = os.path.join(os.path.dirname(__file__), "config.json")
        saved_total = 24875
        if os.path.exists(config_path):
            try:
                with open(config_path) as _f:
                    saved_total = json.load(_f).get("current_total", 24875)
            except: pass
        current_total = st.sidebar.number_input("Huidig totaal volgers", value=saved_total, step=1, help="Pas aan en sla op als je volgersaantal verandert")
        if current_total != saved_total:
            try:
                with open(config_path, "w") as _f:
                    json.dump({"current_total": current_total}, _f)
            except: pass
        start_count = current_total - total_new
        fol_growth["Cumulatief"] = start_count + fol_growth["Totaal aantal volgers"].cumsum()

        c1,c2,c3,c4=st.columns(4)
        c1.metric("Totaal volgers nu", f"{current_total:,}".replace(",","."))
        c2.metric("Nieuwe volgers (periode)", f"{total_new:,}".replace(",","."))
        c3.metric("Gem. per dag", f"{fol_growth['Totaal aantal volgers'].mean():.1f}")
        c4.metric("Piek dag", fol_growth.loc[fol_growth["Totaal aantal volgers"].idxmax(),"Datum"].strftime("%d %b %Y"), f"{int(fol_growth['Totaal aantal volgers'].max())} volgers")

        # Grafiek 1: nieuwe volgers per dag, per geselecteerde maand
        st.markdown('<p class="section-head">Nieuwe volgers per dag</p>',unsafe_allow_html=True)
        fol_growth["_Maand"] = fol_growth["Datum"].dt.strftime("%Y-%m")
        beschikbare_maanden = sorted(fol_growth["_Maand"].unique())
        maand_labels = {m: pd.to_datetime(m).strftime("%b %Y") for m in beschikbare_maanden}
        gekozen_maand = st.selectbox("Maand", options=beschikbare_maanden, format_func=lambda m: maand_labels[m], index=len(beschikbare_maanden)-1, label_visibility="collapsed")
        fol_dag = fol_growth[fol_growth["_Maand"]==gekozen_maand].copy()
        fig_dag = go.Figure(go.Bar(
            x=fol_dag["Datum"], y=fol_dag["Totaal aantal volgers"],
            marker_color=ORANGE,
            text=fol_dag["Totaal aantal volgers"],
            textposition="outside", textfont=dict(size=10),
        ))
        fig_dag.update_layout(**base_layout(height=280),
            xaxis=dict(tickformat="%d %b", showgrid=False, dtick="D1"),
            yaxis=dict(showgrid=True, gridcolor="#eee"))
        st.plotly_chart(fig_dag, use_container_width=True)

        # Grafiek 2: totaal nieuwe volgers per maand
        st.markdown('<p class="section-head">Nieuwe volgers per maand</p>',unsafe_allow_html=True)
        fol_maand = fol_growth.groupby("_Maand")["Totaal aantal volgers"].sum().sort_index().reset_index()
        fol_maand["Label"] = pd.to_datetime(fol_maand["_Maand"]).dt.strftime("%b %Y")
        fig_maand = go.Figure(go.Bar(
            x=fol_maand["Label"], y=fol_maand["Totaal aantal volgers"],
            marker_color=BLUE,
            text=fol_maand["Totaal aantal volgers"],
            textposition="outside", textfont=dict(size=10),
        ))
        fig_maand.update_layout(**base_layout(height=280),
            xaxis=dict(tickangle=-45, showgrid=False),
            yaxis=dict(showgrid=True, gridcolor="#eee"))
        st.plotly_chart(fig_maand, use_container_width=True)

# ── BEZOEKERS TAB ──
if "👁 Bezoekers" in tm:
    with tm["👁 Bezoekers"]:
        # Totaal over alle pagina's (overzicht + werken bij + vacatures), alle apparaten
        tc="Totaal aantal paginaweergaven (totaal)" if "Totaal aantal paginaweergaven (totaal)" in vis_data.columns else vis_data.columns[1]
        uc="Totaal aantal unieke bezoekers (totaal)" if "Totaal aantal unieke bezoekers (totaal)" in vis_data.columns else vis_data.columns[2]
        # Monthly comparison
        vis_data["Maand"] = vis_data["Datum"].dt.to_period("M").astype(str)
        vis_monthly = vis_data.groupby("Maand").agg(Views=(tc,"sum"), Uniek=(uc,"sum")).reset_index()
        vis_van = vis_data["Datum"].min().strftime("%b %Y")
        vis_tot = vis_data["Datum"].max().strftime("%b %Y")
        cur_views = int(vis_monthly.iloc[-1]["Views"]) if len(vis_monthly) >= 1 else 0
        prev_views = int(vis_monthly.iloc[-2]["Views"]) if len(vis_monthly) >= 2 else 0
        cur_uniek = int(vis_monthly.iloc[-1]["Uniek"]) if len(vis_monthly) >= 1 else 0
        prev_uniek = int(vis_monthly.iloc[-2]["Uniek"]) if len(vis_monthly) >= 2 else 0
        cur_maand = vis_monthly.iloc[-1]["Maand"] if len(vis_monthly) >= 1 else ""
        prev_maand = vis_monthly.iloc[-2]["Maand"] if len(vis_monthly) >= 2 else ""

        c1,c2,c3,c4=st.columns(4)
        c1.metric(f"Paginaweergaven ({vis_van} – {vis_tot})", f"{int(vis_data[tc].sum()):,}".replace(",","."))
        c2.metric(f"Unieke bezoekers ({vis_van} – {vis_tot})", f"{int(vis_data[uc].sum()):,}".replace(",","."))
        c3.metric(f"Views {cur_maand}", f"{cur_views:,}".replace(",","."),
            delta=f"{cur_views-prev_views:+,} vs {prev_maand}".replace(",","."))
        c4.metric(f"Uniek {cur_maand}", f"{cur_uniek:,}".replace(",","."),
            delta=f"{cur_uniek-prev_uniek:+,} vs {prev_maand}".replace(",","."))
        st.markdown('<p class="section-head">Bezoekers over tijd</p>',unsafe_allow_html=True)
        fig_v=go.Figure()
        fig_v.add_trace(go.Scatter(x=vis_data["Datum"],y=vis_data[tc],line=dict(color=BLUE,width=2),name="Paginaweergaven"))
        fig_v.add_trace(go.Scatter(x=vis_data["Datum"],y=vis_data[uc],line=dict(color=ORANGE,width=2,dash="dot"),name="Unieke bezoekers"))
        fig_v.update_layout(**base_layout(height=280),legend=dict(orientation="h",y=1.08))
        st.plotly_chart(fig_v,use_container_width=True)
        v1,v2=st.columns(2)
        with v1:
            st.caption("Functie")
            df_vf=vis_sheets["Functie"].sort_values(vis_sheets["Functie"].columns[1],ascending=True)
            st.plotly_chart(horiz_bar(df_vf,df_vf.columns[1],df_vf.columns[0],ORANGE,height=280),use_container_width=True)
        with v2:
            st.caption("Senioriteitsniveau")
            df_vs=vis_sheets["Senioriteitsniveau"].sort_values(vis_sheets["Senioriteitsniveau"].columns[1],ascending=True)
            st.plotly_chart(horiz_bar(df_vs,df_vs.columns[1],df_vs.columns[0],BLUE,height=280),use_container_width=True)

# ── STRATEGIE CLUSTERS TAB ──
if "🎯 Strategie clusters" in tm:
    with tm["🎯 Strategie clusters"]:
        cnames=list(CLUSTER_DEF.keys())
        ccols=[ORANGE,BLUE,GREEN,"#8B5CF6","#F59E0B"]



        # Current values
        cvals=[cluster_score(fol_sheets,c) for c in cnames]
        target_pct = 5.0

        st.markdown(f"Volgers per strategiecluster · nulmeting **{fol_growth['Datum'].max().strftime('%b %Y')}** · Doel: **+5% groei per jaar**")
        st.caption(f"Upload elke 1e van de maand een nieuwe volgers-export om groei per cluster bij te houden. {len(fol_history)} export(s) geladen.")

        # KPI cards with target indicator
        cols=st.columns(len(cnames))
        for i,(n,v) in enumerate(zip(cnames,cvals)):
            target = int(v * (1 + target_pct/100))
            cols[i].metric(n, f"{v:,}".replace(",","."), help=f"Doel over 1 jaar: {target:,}".replace(",","."))

        st.markdown('<p class="section-head">Huidige clustergrootte · nulmeting april 2026</p>',unsafe_allow_html=True)

        # Trend charts if multiple exports available
        if len(fol_history) >= 2:
            cluster_colors_map = dict(zip(cnames, ccols))
            dates = [d.strftime("%b %Y") for d, _ in fol_history]

            ch1, ch2 = st.columns(2)
            with ch1:
                st.markdown('<p class="section-head">Relatieve groei per cluster (%)</p>',unsafe_allow_html=True)
                fig_trend = go.Figure()
                for cn in cnames:
                    values = [cl[cn] for _, cl in fol_history]
                    baseline = values[0]
                    pct_growth = [(v - baseline) / baseline * 100 for v in values]
                    fig_trend.add_trace(go.Scatter(x=dates, y=pct_growth, mode="lines+markers", name=cn,
                        line=dict(color=cluster_colors_map[cn], width=2), marker=dict(size=8),
                        hovertemplate=f"<b>{cn}</b><br>%{{x}}<br>Groei: %{{y:.1f}}%<extra></extra>"))
                fig_trend.add_hline(y=5, line_dash="dot", line_color="rgba(0,0,0,0.3)",
                    annotation_text="Doel +5%", annotation_position="right")
                fig_trend.update_layout(**base_layout(height=320),
                    yaxis=dict(showgrid=True, gridcolor="#eee", ticksuffix="%"),
                    xaxis=dict(showgrid=False), legend=dict(orientation="h", y=1.08))
                st.plotly_chart(fig_trend, use_container_width=True)

            with ch2:
                st.markdown('<p class="section-head">Absolute groei per cluster (volgers)</p>',unsafe_allow_html=True)
                fig_abs = go.Figure()
                for cn in cnames:
                    values = [cl[cn] for _, cl in fol_history]
                    baseline = values[0]
                    abs_growth = [v - baseline for v in values]
                    fig_abs.add_trace(go.Scatter(x=dates, y=abs_growth, mode="lines+markers", name=cn,
                        line=dict(color=cluster_colors_map[cn], width=2), marker=dict(size=8),
                        hovertemplate=f"<b>{cn}</b><br>%{{x}}<br>+%{{y:,}} volgers<extra></extra>"))
                fig_abs.add_hline(y=0, line_color="rgba(0,0,0,0.15)")
                fig_abs.update_layout(**base_layout(height=320),
                    yaxis=dict(showgrid=True, gridcolor="#eee"),
                    xaxis=dict(showgrid=False), legend=dict(orientation="h", y=1.08))
                st.plotly_chart(fig_abs, use_container_width=True)

            # Growth table — one row per cluster, one column per export
            st.markdown('<p class="section-head">Groei t.o.v. nulmeting</p>', unsafe_allow_html=True)
            baseline_date, baseline_cl = fol_history[0]
            current_date, current_cl = fol_history[-1]
            growth_rows = []
            for cn in cnames:
                row = {"Cluster": cn}
                for d, cl in fol_history:
                    row[d.strftime("%b %Y")] = f"{cl[cn]:,}".replace(",",".")
                b, c = baseline_cl[cn], current_cl[cn]
                diff = c - b
                pct = (diff / b * 100) if b > 0 else 0
                on_track = "✅" if pct >= 5 else ("🟡" if pct >= 2.5 else "🔴")
                row["Abs. groei"] = f"{diff:+,}".replace(",",".")
                row["%"] = f"{pct:+.1f}%"
                row["Status"] = on_track
                growth_rows.append(row)
            st.dataframe(pd.DataFrame(growth_rows), use_container_width=True, hide_index=True)
        else:
            st.caption("Upload elke 1e van de maand een nieuwe volgers-export om groei per cluster te zien. Zodra je 2+ exports hebt verschijnt hier een trendlijn.")

        fig_cl=go.Figure(go.Bar(
            x=cnames, y=cvals, marker_color=ccols,
            text=[f"{v:,}".replace(",",".") for v in cvals],
            textposition="outside",
            customdata=[int(v*1.05) for v in cvals],
            hovertemplate="<b>%{x}</b><br>Huidig: %{y:,}<br>Doel (+5%): %{customdata:,}<extra></extra>",
        ))
        # Add target line per cluster as scatter
        fig_cl.add_trace(go.Scatter(
            x=cnames, y=[int(v*1.05) for v in cvals],
            mode="markers", marker=dict(symbol="line-ew", size=20, color="rgba(0,0,0,0.3)", line=dict(width=2, color="rgba(0,0,0,0.3)")),
            name="Doel (+5%)", hovertemplate="Doel: %{y:,}<extra></extra>",
        ))
        fig_cl.update_layout(**base_layout(height=320),
            xaxis=dict(showgrid=False),
            yaxis=dict(showgrid=True,gridcolor="#eee"),
            bargap=0.4,
            legend=dict(orientation="h",y=1.08))
        st.plotly_chart(fig_cl,use_container_width=True)

        # ── POSTS VS CLUSTERGROEI ──
        if df_trello is not None and len(fol_history) >= 1:
            st.markdown('<p class="section-head">Posts per thema vs clustergrootte</p>', unsafe_allow_html=True)
            st.caption("Bars = aantal posts dat thema (Trello) · Lijn = clustergrootte bij export")

            # Cluster values per export month (YYYY-MM key)
            hist_lookup = {(d.strftime("%Y-%m"), cn): cl[cn] for d, cl in fol_history for cn in cnames}

            cluster_colors_map = dict(zip(cnames, ccols))
            cols_corr = st.columns(2)
            col_idx = 0
            for trello_label, cluster_name in TRELLO_CLUSTER_MAP.items():
                posts_data = df_trello[df_trello["Label"]==trello_label].sort_values("Maand")
                if posts_data.empty: continue

                maanden = sorted(posts_data["Maand"].unique())
                labels_x = [fmt_maand(m) for m in maanden]
                posts_y = [int(posts_data[posts_data["Maand"]==m]["Posts"].sum()) for m in maanden]

                # Month-over-month cluster delta (only where export data exists)
                cl_vals = [hist_lookup.get((m, cluster_name)) for m in maanden]
                cl_delta = []
                for i, v in enumerate(cl_vals):
                    if v is None or i == 0 or cl_vals[i-1] is None:
                        cl_delta.append(None)
                    else:
                        cl_delta.append(v - cl_vals[i-1])

                fig_c = go.Figure()
                fig_c.add_trace(go.Bar(
                    x=labels_x, y=posts_y,
                    name="Posts", marker_color=BLUE, opacity=0.7,
                    text=posts_y, textposition="outside", textfont=dict(size=10),
                ))
                if any(v is not None for v in cl_delta):
                    fig_c.add_trace(go.Scatter(
                        x=labels_x, y=cl_delta,
                        name="Clustergroei (volgers)", mode="lines+markers",
                        line=dict(color=cluster_colors_map.get(cluster_name, ORANGE), width=2),
                        marker=dict(size=7), yaxis="y2",
                        connectgaps=False,
                        hovertemplate="%{x}<br>%{y:+,} volgers<extra></extra>",
                    ))
                fig_c.add_hline(y=0, line_color="rgba(0,0,0,0.12)", yref="y2")
                fig_c.update_layout(
                    **base_layout(height=260),
                    title=dict(text=f"<b>{trello_label}</b>", font=dict(size=12)),
                    xaxis=dict(showgrid=False, type="category"),
                    yaxis=dict(showgrid=True, gridcolor="#eee", title="Posts"),
                    yaxis2=dict(overlaying="y", side="right", showgrid=False, title="Groei volgers"),
                    legend=dict(orientation="h", y=1.12),
                )
                with cols_corr[col_idx % 2]:
                    st.plotly_chart(fig_c, use_container_width=True)
                col_idx += 1

# ── CONCURRENTEN TAB ──
if "🏆 Concurrenten" in tm:
    with tm["🏆 Concurrenten"]:
        st.markdown('<p class="section-head">Benchmark vs concurrenten</p>',unsafe_allow_html=True)
        for metric,label in [("Nieuwe_volgers","Nieuwe volgers"),("Bijdragen","Posts"),("Reacties","Reacties")]:
            ds=df_comp.sort_values(metric,ascending=True)
            cc=[ORANGE if "Leiden" in str(p) else BLUE for p in ds["Pagina"]]
            fig=go.Figure(go.Bar(x=ds[metric],y=ds["Pagina"],orientation="h",marker_color=cc,text=ds[metric],textposition="outside"))
            fig.update_layout(**base_layout(height=200),title=dict(text=label,font=dict(size=13)),xaxis=dict(showgrid=False,visible=False),yaxis=dict(showgrid=False))
            st.plotly_chart(fig,use_container_width=True)
        st.caption("Oranje = Leiden Bio Science Park")

st.markdown("---")
st.caption(f"Content: {df_stats['Datum'].min().strftime('%d %b %Y')} – {df_stats['Datum'].max().strftime('%d %b %Y')} · {len(df_posts)} posts · LinkedIn Analytics Dashboard")
