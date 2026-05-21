import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from datetime import datetime

# 页面配置
st.set_page_config(
    page_title="产品生命周期销量趋势看板",
    layout="wide"
)

# ---------------------- 1. 数据读取与处理 ----------------------
@st.cache_data
def load_and_prepare_data():
    # 这里直接用你原来的文件路径
    EXCEL_PATH = "/Users/xinying/Desktop/sku_asin.xlsx"
    CSV_PATH = "/Users/xinying/Desktop/edited_full_data_new.csv"

    # 读取四象限基础数据（如果不需要可以删掉这部分，只留销售数据）
    sku_df = pd.read_excel(EXCEL_PATH)
    sku_df.columns = sku_df.columns.str.strip()
    keep_cols = ["四象限", "pro_grade", "series", "SKU", "asin"]
    sku_df = sku_df[[col for col in keep_cols if col in sku_df.columns]]
    sku_df["asin"] = sku_df["asin"].astype(str).str.strip()

    # 读取销售数据
    sales_df = pd.read_csv(CSV_PATH, low_memory=False)
    sales_df["asin"] = sales_df["asin"].astype(str).str.strip()
    sales_df["date"] = pd.to_datetime(sales_df["date"], errors="coerce")

    # 数值清洗
    num_cols = ["orderedunits", "orderedrevenue", "price", "conversionrate", "return_rate"]
    for col in num_cols:
        if col in sales_df.columns:
            sales_df[col] = pd.to_numeric(sales_df[col], errors="coerce")

    # 合并数据
    merged = pd.merge(sales_df, sku_df, on="asin", how="left")
    merged = merged.dropna(subset=["四象限"])
    return merged

# 加载数据
df = load_and_prepare_data()

# ---------------------- 2. 筛选面板（只保留和这张图相关的筛选） ----------------------
st.sidebar.header("🎛️ 筛选器")

# 四象限筛选
quad_list = sorted(df["四象限"].dropna().unique())
quad = st.sidebar.multiselect("四象限", quad_list, default=quad_list)

# ASIN 筛选
asin_list = sorted(df["asin"].dropna().unique())
asin = st.sidebar.multiselect("ASIN", asin_list, default=[])
if not asin:
    asin = asin_list

# 系列筛选
series_list = sorted(df["series"].dropna().unique())
series_opt = st.sidebar.multiselect("产品系列", series_list, default=[])
if not series_opt:
    series_opt = series_list

# 国家筛选
country_list = sorted(df["country"].dropna().unique())
country = st.sidebar.multiselect("国家", country_list, default=country_list)

# 日期范围
min_date = df["date"].min()
max_date = df["date"].max()
date_range = st.sidebar.date_input("日期范围", [min_date, max_date])
start_dt = datetime.combine(date_range[0], datetime.min.time())
end_dt = datetime.combine(date_range[1], datetime.max.time())

# 筛选数据
filter_df = df[
    (df["四象限"].isin(quad)) &
    (df["asin"].isin(asin)) &
    (df["series"].isin(series_opt)) &
    (df["country"].isin(country)) &
    (df["date"] >= start_dt) &
    (df["date"] <= end_dt)
].copy()

# ---------------------- 3. 核心计算：销售天数 + 7日移动平均 ----------------------
# 计算每个ASIN的首次销售日期
filter_df["first_sale_date"] = filter_df.groupby("asin")["date"].transform("min")
filter_df["days_since_sale"] = (filter_df["date"] - filter_df["first_sale_date"]).dt.days

# 整体销量按销售天数聚合
daily_since_sale = filter_df.groupby("days_since_sale", as_index=False)["orderedunits"].sum()
daily_since_sale = daily_since_sale.sort_values("days_since_sale")
daily_since_sale["7日平均销量"] = daily_since_sale["orderedunits"].rolling(window=7, min_periods=1).mean()

# ---------------------- 4. 看板标题与图表 ----------------------
st.title("📈 产品生命周期销量趋势看板")
st.markdown("按销售天数的7日平均销量趋势（每条彩色线代表单个ASIN，黑色粗线为整体平均）")
st.divider()

# 绘制图表
fig = go.Figure()

# 1. 所有ASIN的个体趋势（低透明度，避免干扰）
for asin_id in filter_df["asin"].unique():
    temp = filter_df[filter_df["asin"] == asin_id].copy()
    temp = temp.groupby("days_since_sale", as_index=False)["orderedunits"].sum()
    temp = temp.sort_values("days_since_sale")
    temp["7日平均"] = temp["orderedunits"].rolling(window=7, min_periods=1).mean()
    fig.add_trace(go.Scatter(
        x=temp["days_since_sale"],
        y=temp["7日平均"],
        mode="lines+markers",
        line=dict(width=1),
        marker=dict(size=2),
        opacity=0.3,
        showlegend=False
    ))

# 2. 整体平均趋势（黑色粗线，突出显示）
fig.add_trace(go.Scatter(
    x=daily_since_sale["days_since_sale"],
    y=daily_since_sale["7日平均销量"],
    mode="lines+markers",
    line=dict(color="black", width=3),
    marker=dict(size=3),
    name="整体7日平均销量"
))

# 图表布局设置
fig.update_layout(
    xaxis_title="Days Since Sale",
    yaxis_title="7日平均销量",
    height=700,
    template="plotly_white",
    hovermode="x unified"
)

# 显示图表
st.plotly_chart(fig, use_container_width=True)

# ---------------------- 5. 补充统计信息 ----------------------
st.divider()
st.subheader("📊 核心统计")
col1, col2, col3 = st.columns(3)
col1.metric("覆盖ASIN数", f"{filter_df['asin'].nunique()}")
col2.metric("最长销售天数", f"{filter_df['days_since_sale'].max()} 天")
col3.metric("峰值销量(7日平均)", f"{daily_since_sale['7日平均销量'].max():.1f}")