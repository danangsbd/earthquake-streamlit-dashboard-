import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# ==========================================
# 1. Konfigurasi Dashboard
# ==========================================
st.set_page_config(
    page_title="Earthquake Monitoring",
    page_icon="🌍",
    layout="wide",
)

st.title("🌍 Global Earthquake Monitoring Dashboard")
st.caption(
    "Pipeline: USGS API → PySpark (Google Colab) "
    "→ Supabase PostgreSQL → Streamlit Cloud"
)

# ==========================================
# 2. Koneksi ke Supabase PostgreSQL
# ==========================================
@st.cache_resource
def get_engine():
    cfg = st.secrets["database"]
    url = URL.create(
        drivername="postgresql+psycopg2",
        username=cfg["user"],
        password=cfg["password"],
        host=cfg["host"],
        port=int(cfg["port"]),
        database=cfg["dbname"],
        query={"sslmode": "require"},
    )
    return create_engine(url, pool_pre_ping=True)

# ==========================================
# 3. Mengambil Data dari Database
# ==========================================
@st.cache_data(ttl=60)
def load_data():
    engine = get_engine()
    with engine.connect() as conn:
        # Mengambil data gempa yang sudah dibersihkan
        df_clean = pd.read_sql(
            text("""
                SELECT * 
                FROM public.earthquakes_clean 
                ORDER BY event_time DESC
            """),
            conn,
        )
        # Mengambil data ringkasan gempa
        df_summary = pd.read_sql(
            text("""
                SELECT * 
                FROM public.earthquakes_summary 
                ORDER BY total_events DESC
            """),
            conn,
        )
    return df_clean, df_summary

# ==========================================
# 4. Refresh Data
# ==========================================
if st.button("🔄 Refresh Data from Supabase"):
    st.cache_data.clear()

df_clean, df_summary = load_data()

# Memastikan kolom magnitude_category dibuat kembali di dataframe lokal untuk keperluan filtering
if "magnitude_category" not in df_clean.columns and "magnitude" in df_clean.columns:
    df_clean["magnitude_category"] = pd.cut(
        df_clean["magnitude"],
        bins=[-float("inf"), 3.0, 4.0, 5.0, float("inf")],
        labels=["Minor", "Light", "Moderate", "Strong"],
        right=False
    )

# ==========================================
# 5. Filter Data
# ==========================================
st.sidebar.header("Filter Data")

min_mag = st.sidebar.slider(
    "Minimum Magnitude",
    min_value=0.0,
    max_value=8.0,
    value=2.0,
    step=0.5,
)

# Filter berdasarkan Kategori Magnitudo (Tugas Individu)
categories = ["Minor", "Light", "Moderate", "Strong"]
selected_categories = st.sidebar.multiselect(
    "Filter Magnitude Category",
    options=categories,
    default=categories,
)

search_place = st.sidebar.text_input(
    "Search Location (e.g., Alaska, Japan)"
)

# Terapkan Filter
filtered = df_clean[
    (df_clean["magnitude"] >= min_mag) &
    (df_clean["magnitude_category"].isin(selected_categories))
].copy()

if search_place:
    filtered = filtered[
        filtered["place"].str.contains(
            search_place,
            case=False,
            na=False,
        )
    ]

# ==========================================
# 6. KPI Metrics
# ==========================================
c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Total Events",
    len(filtered),
)

c2.metric(
    "Average Magnitude",
    f"{filtered['magnitude'].mean():.2f}"
    if len(filtered) else "0.00",
)

c3.metric(
    "Max Magnitude",
    f"{filtered['magnitude'].max():.2f}"
    if len(filtered) else "0.00",
)

c4.metric(
    "Tsunami Alerts",
    int(filtered["tsunami"].fillna(0).sum())
    if len(filtered) else 0,
)

# ==========================================
# 7. Visualisasi Data
# ==========================================
col_left, col_right = st.columns([1, 1.3])

# Grafik Kategori Magnitudo
with col_left:
    st.subheader("Events by Magnitude Category")
    fig_bar = px.bar(
        df_summary,
        x="magnitude_category",
        y="total_events",
        color="magnitude_category",
        text="total_events",
        color_discrete_sequence=px.colors.qualitative.Pastel
    )
    st.plotly_chart(fig_bar, use_container_width=True)

    # Grafik Distribusi Kedalaman / Depth Category (Tugas Individu)
    st.subheader("Depth Category Distribution")
    if "depth_category" in filtered.columns and len(filtered) > 0:
        depth_counts = filtered["depth_category"].value_counts().reset_index()
        depth_counts.columns = ["depth_category", "count"]
        fig_pie = px.pie(
            depth_counts,
            names="depth_category",
            values="count",
            hole=0.4,
            color="depth_category",
            color_discrete_map={
                "Shallow": "#66b3ff",
                "Intermediate": "#ffcc99",
                "Deep": "#ff9999"
            }
        )
        st.plotly_chart(fig_pie, use_container_width=True)
    else:
        st.info("No data available for depth distribution.")

# Peta Persebaran Gempa
with col_right:
    st.subheader("Earthquake Epicenter Map")
    if len(filtered) > 0:
        st.map(
            filtered.rename(
                columns={
                    "latitude": "lat",
                    "longitude": "lon",
                }
            )
        )

# ==========================================
# 8. Tabel Data Gempa
# ==========================================
st.subheader("Cleaned Earthquake Records")
st.dataframe(
    filtered,
    use_container_width=True,
)
