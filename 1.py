import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

# 页面配置
st.set_page_config(page_title="四象限产品数据看板｜专业深度版", layout="wide")

# ---------------------- 1. 读取数据 ----------------------
@st.cache_data
def load_data():
    EXCEL_PATH = "/Users/xinying/Desktop/sku_asin.xlsx"
    CSV_PATH = "/Users/xinying/Desktop/edited_full_data_new.csv"

    sku_df = pd.read_excel(EXCEL_PATH)
    sku_df.columns = sku_df.columns.str.strip()
    keep_cols = ["四象限", "pro_grade", "series", "SKU", "asin"]
    sku_df = sku_df[[col for col in keep_cols if col in sku_df.columns]]
    sku_df["asin"] = sku_df["asin"].astype(str).str.strip()

    sales_df = pd.read_csv(CSV_PATH, low_memory=False)
    sales_df["asin"] = sales_df["asin"].astype(str).str.strip()
    sales_df["date"] = pd.to_datetime(sales_df["date"], errors="coerce")

    num_cols = ["orderedunits", "orderedrevenue", "price", "conversionrate", "return_rate"]
    for col in num_cols:
        if col in sales_df.columns:
            sales_df[col] = pd.to_numeric(sales_df[col], errors="coerce")

    merged = pd.merge(sales_df, sku_df, on="asin", how="left")
    merged = merged.dropna(subset=["四象限"])
    return merged

df = load_data()

# ---------------------- 2. 筛选面板 ----------------------
st.sidebar.header("🎛️ 筛选器")
quad_list = sorted(df["四象限"].dropna().unique())
quad = st.sidebar.multiselect("四象限", quad_list, default=quad_list)

asin_list = sorted(df["asin"].dropna().unique())
asin = st.sidebar.multiselect("ASIN", asin_list, default=[])
if not asin:
    asin = asin_list

sku_list = sorted(df["SKU"].dropna().unique())
sku = st.sidebar.multiselect("SKU", sku_list, default=[])
if not sku:
    sku = sku_list

series_list = sorted(df["series"].dropna().unique())
series_opt = st.sidebar.multiselect("产品系列", series_list, default=[])
if not series_opt:
    series_opt = series_list

country_list = sorted(df["country"].dropna().unique())
country = st.sidebar.multiselect("国家", country_list, default=country_list)

min_date = df["date"].min()
max_date = df["date"].max()
date_range = st.sidebar.date_input("日期范围", [min_date, max_date])
start_dt = datetime.combine(date_range[0], datetime.min.time())
end_dt = datetime.combine(date_range[1], datetime.max.time())

min_p, max_p = float(df["price"].min()), float(df["price"].max())
price_range = st.sidebar.slider("价格区间", min_p, max_p, (min_p, max_p))
min_u, max_u = 0.0, float(df["orderedunits"].max())
unit_range = st.sidebar.slider("销量区间", min_u, max_u, (min_u, max_u))

filter_df = df[
    (df["四象限"].isin(quad)) &
    (df["asin"].isin(asin)) &
    (df["SKU"].isin(sku)) &
    (df["series"].isin(series_opt)) &
    (df["country"].isin(country)) &
    (df["date"] >= start_dt) &
    (df["date"] <= end_dt) &
    (df["price"].between(*price_range)) &
    (df["orderedunits"].between(*unit_range))
].copy()

# ---------------------- 3. 核心指标 ----------------------
st.title("📊 四象限产品数据看板")
st.divider()
total_units = filter_df["orderedunits"].sum()
total_rev = filter_df["orderedrevenue"].sum()
avg_price = filter_df["price"].mean()

col1, col2, col3 = st.columns(3)
col1.metric("总销量", f"{total_units:,.0f}")
col2.metric("总销售额", f"{total_rev:,.0f}")
col3.metric("平均价格", f"{avg_price:.1f}")
st.divider()

# ==========================================================
# 一、四象限整体分析 【柱子彻底分开】
# ==========================================================
st.header("一、四象限整体分析")
quad_agg = filter_df.groupby("四象限", as_index=False).agg({
    "orderedunits": "sum",
    "orderedrevenue": "sum",
    "price": "mean"
})

fig = go.Figure()
# 调整柱子宽度 + 偏移，左右错开
fig.add_bar(
    x=quad_agg["四象限"], 
    y=quad_agg["orderedunits"], 
    name="总销量",
    width=0.35,
    offset=-0.18
)
fig.add_bar(
    x=quad_agg["四象限"], 
    y=quad_agg["orderedrevenue"], 
    name="总销售额", 
    yaxis="y2",
    width=0.35,
    offset=0.18
)
fig.update_layout(
    title="四象限销量 & 销售额对比（双轴）",
    yaxis=dict(title="销量"),
    yaxis2=dict(title="销售额", overlaying="y", side="right"),
    barmode="group",
    bargap=0.2
)
st.plotly_chart(fig, use_container_width=True)

c1, c2 = st.columns(2)
c1.plotly_chart(px.pie(quad_agg, values="orderedunits", names="四象限", title="销量占比"), use_container_width=True)
c2.plotly_chart(px.pie(quad_agg, values="orderedrevenue", names="四象限", title="销售额占比"), use_container_width=True)
st.divider()

# ==========================================================
# 二、销售趋势 【折线加透明度，不重叠】
# ==========================================================
st.header("二、销售趋势分析")
daily = filter_df.groupby("date", as_index=False).agg({
    "orderedunits": "sum",
    "orderedrevenue": "sum"
})

fig = go.Figure()
# 销量实线不透明
fig.add_scatter(
    x=daily["date"], y=daily["orderedunits"], 
    name="销量", mode="lines",
    line=dict(width=3, color="#1f77b4")
)
# 销售额虚线+低透明度
fig.add_scatter(
    x=daily["date"], y=daily["orderedrevenue"], 
    name="销售额", mode="lines", 
    yaxis="y2",
    line=dict(width=2, dash="dash", color="#ff7f0e"),
    opacity=0.65
)
fig.update_layout(
    title="日度销量+销售额趋势",
    yaxis2=dict(overlaying="y", side="right")
)
st.plotly_chart(fig, use_container_width=True)

# 月度柱状图 同样错开
filter_df["月份"] = filter_df["date"].dt.to_period("M").astype(str)
month_agg = filter_df.groupby("月份", as_index=False).agg({
    "orderedunits": "sum",
    "orderedrevenue": "sum"
})
fig = go.Figure()
fig.add_bar(x=month_agg["月份"], y=month_agg["orderedunits"], name="销量", width=0.35, offset=-0.18)
fig.add_bar(x=month_agg["月份"], y=month_agg["orderedrevenue"], name="销售额", yaxis="y2", width=0.35, offset=0.18)
fig.update_layout(title="月度销量+销售额", yaxis2=dict(overlaying="y", side="right"),barmode="group")
st.plotly_chart(fig, use_container_width=True)
st.divider()

# ==========================================================
# 三、国家市场分析 柱子错开
# ==========================================================
st.header("三、国家市场深度分析")
top_countries = filter_df.groupby("country", as_index=False).agg({
    "orderedunits": "sum",
    "orderedrevenue": "sum"
}).sort_values("orderedrevenue", ascending=False).head(10)

fig = go.Figure()
fig.add_bar(x=top_countries["country"], y=top_countries["orderedunits"], name="销量", width=0.35, offset=-0.18)
fig.add_bar(x=top_countries["country"], y=top_countries["orderedrevenue"], name="销售额", yaxis="y2", width=0.35, offset=0.18)
fig.update_layout(title="TOP10国家 - 销量+销售额", yaxis2=dict(overlaying="y", side="right"),barmode="group")
st.plotly_chart(fig, use_container_width=True)
st.divider()

# ==========================================================
# 四、价格三维分析
# ==========================================================
st.header("四、价格-销量-象限三维分析")
st.plotly_chart(px.scatter(
    filter_df,
    x="price", y="orderedunits", color="四象限",
    size="orderedrevenue", hover_name="series",
    title="价格 vs 销量（气泡大小=销售额）"
), use_container_width=True)

filter_df["价格段"] = pd.cut(
    filter_df["price"],
    bins=[0, 200, 400, 600, 1000, 99999],
    labels=["0-200", "200-400", "400-600", "600-1000", "1000+"]
)
price_seg = filter_df.groupby("价格段", as_index=False).agg({
    "orderedunits": "sum", "orderedrevenue": "sum"
})
st.plotly_chart(px.bar(
    price_seg, x="价格段", y=["orderedunits", "orderedrevenue"],
    barmode="group", title="各价格段销量&销售额"
), use_container_width=True)
st.divider()

# ==========================================================
# 五、产品系列分析 柱子错开
# ==========================================================
st.header("五、产品系列表现")
top_series = filter_df.groupby("series", as_index=False).agg({
    "orderedunits": "sum",
    "orderedrevenue": "sum"
}).sort_values("orderedrevenue", ascending=False).head(10)

fig = go.Figure()
fig.add_bar(x=top_series["series"], y=top_series["orderedunits"], name="销量", width=0.35, offset=-0.18)
fig.add_bar(x=top_series["series"], y=top_series["orderedrevenue"], name="销售额", yaxis="y2", width=0.35, offset=0.18)
fig.update_layout(title="TOP10系列", yaxis2=dict(overlaying="y", side="right"),barmode="group")
st.plotly_chart(fig, use_container_width=True)
st.divider()

# ==========================================================
# 六、数据明细
# ==========================================================
st.header("六、数据明细")
show_cols = ["四象限", "series", "SKU", "asin", "country", "date", "orderedunits", "orderedrevenue", "price"]
st.dataframe(filter_df[show_cols].head(500), use_container_width=True)