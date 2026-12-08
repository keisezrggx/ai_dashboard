import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import logging

# from backend.kula.chatbot_optimized import ChatbotOptimized
from streamlit_chatbox import *
from st_aggrid import AgGrid
from st_aggrid.grid_options_builder import GridOptionsBuilder
from datetime import timedelta

from dashboard_metrics import (
    aggregate_csat_dual,
    aggregate_sum,
    aggregate_table_with_granularity,
    aggregation_ratio,
)

logging.getLogger('streamlit.runtime.scriptrunner').setLevel(logging.ERROR)

CURRENT_THEME = "light" 
IS_DARK_THEME = False
st.set_page_config(layout="wide")


# -------------------------------------------------
# Cached data loader — avoids re-reading CSVs on every Streamlit re-render
# -------------------------------------------------
@st.cache_data(ttl=3600)
def load_csv(path, **kwargs):
    """Load a CSV once and cache the result for 1 hour."""
    return pd.read_csv(path, **kwargs)


# -------------------------------------------------
# Reusable AgGrid renderer — replaces 8 repeated blocks
# -------------------------------------------------
def render_aggrid(df, height=400):
    """Build and display an AgGrid table with standard options."""
    gb = GridOptionsBuilder.from_dataframe(df)
    for col in df.columns:
        gb.configure_column(col, filter=False, sortable=True, resizable=True)
    gb.configure_pagination()
    AgGrid(df, gridOptions=gb.build(), height=height)

# team = st.sidebar.radio('Team', ['QC'])
team = 'QC'

if team == 'QC':
    st.sidebar.header("Adjust Data")

    # page = st.sidebar.selectbox("Pages", ["Agent Sample", "Hotline Calibration"])
    page = 'Hotline Calibration'



# ============ Multiselect filter date for bad surey and like dislike table ============
def sidebar_filters():
    company_filter = st.sidebar.multiselect(
        'Select Company',
        options=['ASI','AFI','No Differentiated','AFI/ASI'],
        default=['ASI']
    )
    
    date_mode = st.sidebar.radio('Date Mode', ['Range','Single'], index=0)

    selected_date = None

    if date_mode == 'Single':
        selected_date = st.sidebar.date_input(
            'Selected Date',
            value=pd.to_datetime('today').date(),
            key='global_date'
        )

    return company_filter, date_mode, selected_date


with st.container():
    cols = st.columns([3.5,0.5])

    with cols[0]:
        st.title("KULA Dashboard")
    with cols[1]:
        granularity = st.selectbox(
            '',
            options=['Daily', 'Weekly', 'Monthly'],
            index=0
        )

# Chart 1: Ratio Success Rate
df_ratio = load_csv('dataset_kula/success_ratio.csv')
df_ratio['Date'] = pd.to_datetime(df_ratio['Date'], format='%d-%b-%Y')

# Default range: 2 minggu terakhir
end_date = df_ratio['Date'].max()
start_date = end_date - timedelta(days=13)  # total 14 hari termasuk hari ini

# Tampilkan date range filter
selected_range = st.sidebar.date_input(
    "Select Date",
    value=(start_date, end_date),
    min_value=df_ratio['Date'].min(),
    max_value=df_ratio['Date'].max()
)

# Filter data berdasarkan tanggal
if isinstance(selected_range, tuple) and len(selected_range) == 2:
    start, end = selected_range
    filtered_df = df_ratio[(df_ratio['Date'] >= pd.to_datetime(start)) & (df_ratio['Date'] <= pd.to_datetime(end))]
else:
    filtered_df = df_ratio.copy()

filtered_df = aggregation_ratio(filtered_df, 'Date', granularity)

# point on line
fig = px.line(
    filtered_df.sort_values('Date'),
    x='Date',
    y='Robot Success ratio',
    title='Ratio Success Rate 机器人有效拦截率',
    markers=True,
    text='Robot Success ratio'
)

fig.update_traces(
    textposition="top center",
    text=[f"<span style='color:black'>{x:.2f}%" for x in filtered_df['Robot Success ratio']],
    fill='tonexty',
    fillcolor='rgba(0, 123, 255, 0.2)'
)

y_min = filtered_df['Robot Success ratio'].min()
y_max = filtered_df['Robot Success ratio'].max()
x_min = filtered_df['Date'].min()
x_max = filtered_df['Date'].max()

y_margin = (y_max - y_min) * 0.25

fig.update_layout(
    xaxis_title='',
    xaxis=dict(range=[x_min - pd.Timedelta(days=1), x_max + pd.Timedelta(days=1)]),
    yaxis_title='',
    yaxis=dict(
        range=[y_min - y_margin, y_max + y_margin],
        ticksuffix='%'
    ),
    template='plotly_white'
)
 
st.plotly_chart(fig, use_container_width=True)


# Chart 2: CSAT Robot

csat_before = load_csv('dataset_kula/csat_before_takeout.csv')
csat_after = load_csv('dataset_kula/csat_after_takeout.csv')

# Parse dates
csat_before['Date'] = pd.to_datetime(csat_before['Date'], errors='coerce')
csat_after['Date'] = pd.to_datetime(csat_after['Date'], errors='coerce')

# filter by selected range
start_dt = pd.to_datetime(start)
end_dt = pd.to_datetime(end)
before_filtered = csat_before[(csat_before['Date'] >= start_dt) & (csat_before['Date'] <= end_dt)]
after_filtered = csat_after[(csat_after['Date'] >= start_dt) & (csat_after['Date'] <= end_dt)]

# Aggregate per granularity
filtered_df = aggregate_csat_dual(before_filtered, after_filtered, 'Date', granularity)

fig = go.Figure()

fig.add_trace(go.Scatter(
    x=filtered_df['Date'],
    y=filtered_df['CSAT [Before]'],
    mode='lines+markers+text',
    name='Before take out',
    text=[f"<span style='color:black'>{x:.2f}" for x in filtered_df['CSAT [Before]']],
    textposition='top center',
    fill='tonexty',
    fillcolor='rgba(0, 123, 255, 0.2)'
))

fig.add_trace(go.Scatter(
    x=filtered_df['Date'],
    y=filtered_df['CSAT [After]'],
    mode='lines+markers+text',
    name='After take out',
    line=dict(color='red'),
    text=[f"<span style='color:black'>{x:.2f}" for x in filtered_df['CSAT [After]']],
    textposition='top center',
    fill='tonexty',
    fillcolor='rgba(255,0,0,0.2)'
))

if not filtered_df.empty:
    x_min = filtered_df['Date'].min()
    x_max = filtered_df['Date'].max()
else:
    # fallback
    x_min, x_max = start_dt, end_dt

fig.update_layout(
    title='CSAT Robot 机器人用户满意度',
    xaxis=dict(range=[(x_min - pd.Timedelta(days=1)),x_max + pd.Timedelta(days=1)]),
    yaxis_title='',
    yaxis=dict(range=[1,5]),
    legend=dict(
        orientation='v',
        yanchor='top',
        y=1.1,
        xanchor='right',
        x=1,
        title=None
    )
)

st.plotly_chart(fig, use_container_width=True)

# Load data bad survey
df_bad_survey = load_csv('dataset_kula/bad_survey.csv')

# Pastikan kolom tanggal dalam format datetime
df_bad_survey['Conversation Start Time'] = pd.to_datetime(df_bad_survey['Conversation Start Time'], errors='coerce')

# Sidebar filter untuk Company
company_filter, date_mode, selected_date = sidebar_filters()

if date_mode == 'Range':
    selected_range = (start, end)
else:
    selected_range = None

# Filter tanggal
if date_mode == 'Single' and selected_date:
    df_bad_survey = df_bad_survey[df_bad_survey['Conversation Start Time'].dt.date == selected_date]
elif date_mode == 'Range' and selected_range and len(selected_range) == 2:
    start_date, end_date = pd.to_datetime(selected_range[0]), pd.to_datetime(selected_range[1])
    df_bad_survey = df_bad_survey[df_bad_survey['Conversation Start Time'].between(start_date, end_date)]

# Terapkan filter company
if company_filter:
    df_bad_survey = df_bad_survey[df_bad_survey['Business Type'].isin(company_filter)]

# === Table 1: Sub Category with Granularity ===
if granularity in ['Weekly', 'Monthly'] and date_mode == 'Range':
    subcat_summary = aggregate_table_with_granularity(
        df_bad_survey,
        category_col='Sub Category',
        date_col='Conversation Start Time',
        granularity=granularity,
        start_date=start_date,
        end_date=end_date
    )
else:
    subcat_summary = (
        df_bad_survey.groupby('Sub Category')
        .size()
        .reset_index(name='Total Sample')
        .sort_values('Total Sample', ascending=False)
    )

# === Table 2: QC result with Granularity ===
if granularity in ['Weekly', 'Monthly'] and date_mode == 'Range':
    cat_summary = aggregate_table_with_granularity(
        df_bad_survey,
        category_col='QC Result',
        date_col='Conversation Start Time',
        granularity=granularity,
        start_date=start_date,
        end_date=end_date
    )
else:
    cat_summary = (
        df_bad_survey.groupby('QC Result')
        .size()
        .reset_index(name='Total Sample')
        .sort_values('Total Sample', ascending=False)
    )

# if there is percent label
if 'Total Sample' in subcat_summary.columns:
    subcat_summary['Percentage'] = (
        subcat_summary['Total Sample'] / subcat_summary['Total Sample'].sum() * 100
    ).round(2).astype(str) + '%'

if 'Total Sample' in cat_summary.columns:
    cat_summary['Percentage'] = (
        cat_summary['Total Sample'] / cat_summary['Total Sample'].sum() * 100
    ).round(2).astype(str) + '%'

# Tampilkan di dashboard AGGrid
with st.container():
    st.markdown("##### Bad Survey")
    cols = st.columns([0.5, 0.45])

    with cols[0]:
        render_aggrid(subcat_summary, height=300)

    with cols[1]:
        render_aggrid(cat_summary, height=300)

# Like and Dislike
st.markdown('##### Like and Dislike')
with st.container():
    cols = st.columns([2,2])
    
    #The Linechart
    df_like_dislike = load_csv('dataset_kula/kula_like_dislike.csv')
    df_like_dislike['Date'] = pd.to_datetime(df_like_dislike['Date'])

    df_like_dislike = df_like_dislike[(df_like_dislike['Date'] >= pd.to_datetime(start)) & (df_like_dislike['Date'] <= pd.to_datetime(end))]

    # Split by model BEFORE company filter:
    # 3-1robot2 (Code == "0") has no business labels, so company filter would drop all its rows
    df_like_dislike['Code'] = df_like_dislike['Code'].astype(str)
    df_ld_robot1 = df_like_dislike[df_like_dislike['Code'] != '0']
    df_ld_robot2 = df_like_dislike[df_like_dislike['Code'] == '0']

    # Apply company filter only to robot1 (robot2 has no business differentiation)
    if company_filter:
        df_ld_robot1 = df_ld_robot1[
            df_ld_robot1['Manual Check [business]'].isin(company_filter)
        ]
        # Also filter df_like_dislike for downstream tables
        df_like_dislike = df_like_dislike[
            df_like_dislike['Manual Check [business]'].isin(company_filter)
        ]

    # --- Aggregation for 3-1robot (previous model) ---
    df_daily_r1 = aggregate_sum(df_ld_robot1, 'Date', granularity, {
        "solved_num": "sum",
        "unsolved_num": "sum"
    }, start_date=start, end_date=end)
    df_daily_r1.rename(columns={'solved_num': 'Like', 'unsolved_num': 'Dislike'}, inplace=True)

    # --- Aggregation for 3-1robot2 (new model) ---
    df_daily_r2 = aggregate_sum(df_ld_robot2, 'Date', granularity, {
        "solved_num": "sum",
        "unsolved_num": "sum"
    }, start_date=start, end_date=end)
    df_daily_r2.rename(columns={'solved_num': 'Like', 'unsolved_num': 'Dislike'}, inplace=True)

    latest_date = df_daily_r1['Date'].max() if not df_daily_r1.empty else None
    latest_data = pd.DataFrame()
    if latest_date is not None:
        latest_data = df_daily_r1[df_daily_r1['Date'] == latest_date].melt(
            id_vars='Date',
            value_vars=['Like', 'Dislike'],
            var_name='Category',
            value_name='Total'
        )

    # Plot line chart — 3-1robot (previous model)
    fig_r1 = go.Figure()

    if not df_daily_r1.empty:
        fig_r1.add_trace(go.Scatter(
            x=df_daily_r1['Date'],
            y=df_daily_r1['Like'],
            mode='lines+markers+text',
            name='Like',
            text=[f"<span style='color:black'>{x:.0f}" for x in df_daily_r1['Like']],
            textposition=['top center' if like >= dislike else 'bottom center'
                          for like, dislike in zip(df_daily_r1['Like'], df_daily_r1['Dislike'])],
            fill='tonexty',
            fillcolor='rgba(0, 123, 255, 0.2)'
        ))

        fig_r1.add_trace(go.Scatter(
            x=df_daily_r1['Date'],
            y=df_daily_r1['Dislike'],
            mode='lines+markers+text',
            name='Dislike',
            line=dict(color='red'),
            text=[f"<span style='color:black'>{x:.0f}" for x in df_daily_r1['Dislike']],
            textposition=['bottom center' if like >= dislike else 'top center'
                          for like, dislike in zip(df_daily_r1['Like'], df_daily_r1['Dislike'])],
            fill='tonexty',
            fillcolor='rgba(255,0,0,0.2)'
        ))

        x_min_r1 = df_ld_robot1['Date'].min()
        x_max_r1 = df_ld_robot1['Date'].max()
        fig_r1.update_layout(
            xaxis=dict(range=[x_min_r1 - pd.Timedelta(days=0.5), x_max_r1 + pd.Timedelta(days=0.5)]),
        )

    fig_r1.update_layout(
        title=dict(text='3-1robot (Previous Model)', x=0.4),
        yaxis=dict(title=None, tickformat=',.0f'),
        legend=dict(
            orientation="v",
            yanchor="top",
            y=1.1,
            xanchor="right",
            x=1
        )
    )
    fig_r1.update_traces(hovertemplate='%{x}<br>%{y:,.0f}<extra>%{fullData.name}</extra>')

    cols[0].plotly_chart(fig_r1, use_container_width=True)

    # Plot line chart — 3-1robot2 (New Model)
    fig_r2 = go.Figure()

    if not df_daily_r2.empty:
        fig_r2.add_trace(go.Scatter(
            x=df_daily_r2['Date'],
            y=df_daily_r2['Like'],
            mode='lines+markers+text',
            name='Like',
            text=[f"<span style='color:black'>{x:.0f}" for x in df_daily_r2['Like']],
            textposition=['top center' if like >= dislike else 'bottom center'
                          for like, dislike in zip(df_daily_r2['Like'], df_daily_r2['Dislike'])],
            fill='tonexty',
            fillcolor='rgba(0, 123, 255, 0.2)'
        ))

        fig_r2.add_trace(go.Scatter(
            x=df_daily_r2['Date'],
            y=df_daily_r2['Dislike'],
            mode='lines+markers+text',
            name='Dislike',
            line=dict(color='red'),
            text=[f"<span style='color:black'>{x:.0f}" for x in df_daily_r2['Dislike']],
            textposition=['bottom center' if like >= dislike else 'top center'
                          for like, dislike in zip(df_daily_r2['Like'], df_daily_r2['Dislike'])],
            fill='tonexty',
            fillcolor='rgba(255,0,0,0.2)'
        ))

        x_min_r2 = df_ld_robot2['Date'].min()
        x_max_r2 = df_ld_robot2['Date'].max()
        fig_r2.update_layout(
            xaxis=dict(range=[x_min_r2 - pd.Timedelta(days=0.5), x_max_r2 + pd.Timedelta(days=0.5)]),
        )

    fig_r2.update_layout(
        title=dict(text='3-1robot2 (Latest Model)', x=0.4),
        yaxis=dict(title=None, tickformat=',.0f'),
        legend=dict(
            orientation="v",
            yanchor="top",
            y=1.1,
            xanchor="right",
            x=1
        )
    )
    fig_r2.update_traces(hovertemplate='%{x}<br>%{y:,.0f}<extra>%{fullData.name}</extra>')

    cols[1].plotly_chart(fig_r2, use_container_width=True)

# Tabel data category like and dislike
# For Single date mode, narrow df_like_dislike to selected_date for tables only
# (chart above already rendered with full range data)
if date_mode == 'Single' and selected_date:
    df_like_dislike = df_like_dislike[df_like_dislike['Date'].dt.date == selected_date]
df_like_dislike['unsolved_num'] = pd.to_numeric(df_like_dislike['unsolved_num'], errors='coerce').fillna(0)

# ===== Table 1: Berdasarkan Team/Category =====
if granularity in ['Weekly', 'Monthly'] and date_mode == 'Range':
    team_summary = aggregate_table_with_granularity(
        df_like_dislike,
        category_col = 'Team/Category',
        value_col = 'unsolved_num',
        date_col = 'Date',
        granularity = granularity,
        start_date = start_date,
        end_date = end_date
    )
else:
    team_summary = (
        df_like_dislike.groupby('Team/Category')
        .agg(
            **{
                'Total Dislike': ('unsolved_num', 'sum')
            }
        )
        .reset_index()
        .sort_values('Total Dislike', ascending=False)
    )

# ===== Table 2: Berdasarkan Background detail =====
if granularity in ['Weekly', 'Monthly'] and date_mode == 'Range':
    bg_summary = aggregate_table_with_granularity(
        df_like_dislike,
        category_col='Background detail',
        value_col='unsolved_num',
        date_col='Date',
        granularity=granularity,
        start_date=start_date,
        end_date=end_date
    )
else:
    bg_summary = (
        df_like_dislike.groupby('Background detail')
        .agg(
            **{
                'Total Dislike': ('unsolved_num', 'sum')
            }
        )
        .reset_index()
        .sort_values('Total Dislike', ascending=False)
    )

# ===== Tampilkan di dashboard =====
# st.markdown("##### Dislike Summary")
# with st.container():
#     cols = st.columns([0.45, 0.5])

#     with cols[0]:
#         render_aggrid(team_summary)

#     with cols[1]:
#         render_aggrid(bg_summary)


#     # Table QC KULA
#     df_qc_kula = load_csv('dataset_kula/qc_kula.csv')
#     df_qc_kula['Score_date'] = pd.to_datetime(df_qc_kula['Score_date'], errors='coerce')

#     if date_mode == 'Single' and selected_date:
#         df_qc_kula = df_qc_kula[df_qc_kula['Score_date'].dt.date == selected_date]
#     elif date_mode == 'Range' and selected_range and len(selected_range) == 2:
#         start_date, end_date = pd.to_datetime(selected_range[0]), pd.to_datetime(selected_range[1])
#         df_qc_kula = df_qc_kula[df_qc_kula['Score_date'].between(start_date, end_date)]

#     # Filter the company
#     if company_filter:
#         df_qc_kula = df_qc_kula[df_qc_kula['Business Type'].isin(company_filter)]

#     # === Table 1: Main Category & Sub Category ===
#     if granularity in ['Weekly', 'Monthly'] and date_mode == 'Range':
#         main_sub_summary = aggregate_table_with_granularity(
#             df_qc_kula,
#             category_col=['Main Category', 'Checking Result (Sub Category)'],
#             date_col='Score_date',
#             granularity=granularity,
#             start_date=start_date,
#             end_date=end_date
#         )
#     else:
#         main_sub_summary = (
#             df_qc_kula.groupby(['Main Category', 'Checking Result (Sub Category)'])
#             .size()
#             .reset_index(name='Total Sample')
#             .sort_values('Total Sample', ascending=False)
#         )

#     # === Table 2: Team Category ===
#     if granularity in ['Weekly', 'Monthly'] and date_mode == 'Range':
#         team_cat_qc = aggregate_table_with_granularity(
#             df_qc_kula,
#             category_col='Team/Category',
#             date_col='Score_date',
#             granularity=granularity,
#             start_date=start_date,
#             end_date=end_date
#         )
#     else:
#         team_cat_qc = (
#             df_qc_kula.groupby('Team/Category')
#             .size()
#             .reset_index(name='Total Sample')
#             .sort_values('Total Sample', ascending=False)
#         )

#     # === Table 3: Background Detail ===
#     if granularity in ['Weekly', 'Monthly'] and date_mode == 'Range':
#         bg_summary = aggregate_table_with_granularity(
#             df_qc_kula,
#             category_col='Background detail- ID',
#             date_col='Score_date',
#             granularity=granularity,
#             start_date=start_date,
#             end_date=end_date
#         )
#     else:
#         bg_summary = (
#             df_qc_kula.groupby('Background detail- ID')
#             .size()
#             .reset_index(name='Total Sample')
#             .sort_values('Total Sample', ascending=False)
#         )

    # # === Show the data ===
    # st.markdown('##### QC Dislike')
    # with st.container():
    #     cols = st.columns([4, 3])

    #     with cols[0]:
    #         render_aggrid(main_sub_summary)

    #     with cols[1]:
    #         render_aggrid(team_cat_qc)
    
    # with st.container():
    #     cols = st.columns([3,2])

    #     with cols[0]:
    #         render_aggrid(bg_summary)
