import gc
import os
import glob
import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

# ==========================================================
# 0. KONFIGURASI HALAMAN STREAMLIT
# ==========================================================
st.set_page_config(
    page_title="Dashboard Interaktif KPI Penjualan",
    layout="wide"
)

# ==========================================================
# 1. KONFIGURASI FOLDER DATABASE & VALIDASI KOLOM
# ==========================================================
# Menggunakan path relatif agar kompatibel dengan Streamlit Cloud
DB_DIR = "db_transaksi"
os.makedirs(DB_DIR, exist_ok=True)

KOLOM_WAJIB = [
    'tanggal', 'no_transaksi', 'produk', 'kategori',
    'kanal', 'qty', 'total_penjualan', 'laba_bersih'
]

# ==========================================================
# 2. FUNGSI PENGOLAHAN DATA & FORMATTER
# ==========================================================
def get_db_files():
    return sorted([os.path.basename(f) for f in glob.glob(os.path.join(DB_DIR, "*.csv"))])

def load_all_data():
    files = get_db_files()
    if not files:
        return pd.DataFrame()

    dfs = []
    for fname in files:
        fpath = os.path.join(DB_DIR, fname)
        try:
            temp = pd.read_csv(fpath)
            temp.columns = [c.strip().lower() for c in temp.columns]
            if all(col in temp.columns for col in KOLOM_WAJIB):
                temp['sumber_file'] = fname
                dfs.append(temp)
        except Exception as e:
            st.warning(f"Gagal membaca {fname}: {e}")

    if not dfs:
        return pd.DataFrame()

    df = pd.concat(dfs, ignore_index=True)
    del dfs

    df['tanggal'] = pd.to_datetime(df['tanggal'], dayfirst=True, errors='coerce')
    df = df.dropna(subset=['tanggal'])
    df['bulan'] = df['tanggal'].dt.to_period('M').astype(str)

    for num_col in ['qty', 'total_penjualan', 'laba_bersih']:
        df[num_col] = pd.to_numeric(df[num_col], errors='coerce').fillna(0)

    gc.collect()
    return df

def fmt_rp(val):
    if val >= 1_000_000:
        return f"Rp {val/1_000_000:.2f} jt"
    elif val >= 1_000:
        return f"Rp {val/1_000:.0f} rb"
    return f"Rp {val:,.0f}"

# ==========================================================
# 3. ANTARMUKA PENGGUNA (UI) & MANAJEMEN FILE
# ==========================================================
st.title("Dashboard Interaktif KPI Penjualan")

col_db, col_filter = st.columns([1.2, 1], gap="large")

with col_db:
    st.subheader("Manajemen File Database (.csv)")
    uploaded_files = st.file_uploader(
        "Tambah CSV",
        type=["csv"],
        accept_multiple_files=True
    )

    if uploaded_files:
        saved_files = []
        rejected_files = []
        for up_file in uploaded_files:
            fpath = os.path.join(DB_DIR, up_file.name)
            with open(fpath, "wb") as f:
                f.write(up_file.getbuffer())
            try:
                check_df = pd.read_csv(fpath, nrows=5)
                cols = [c.strip().lower() for c in check_df.columns]
                if all(k in cols for k in KOLOM_WAJIB):
                    saved_files.append(up_file.name)
                else:
                    os.remove(fpath)
                    rejected_files.append(up_file.name)
            except Exception:
                if os.path.exists(fpath):
                    os.remove(fpath)
                rejected_files.append(up_file.name)

        if saved_files:
            st.success(f"**Berhasil ditambahkan:** {', '.join(saved_files)}")
        if rejected_files:
            st.error(f"**Ditolak (kolom tidak sesuai):** {', '.join(rejected_files)}")

    db_files = get_db_files()
    selected_db = st.selectbox(
        "Database tersimpan:",
        options=db_files if db_files else ["(Belum ada file)"]
    )

    if st.button("Hapus Database Terpilih", type="primary", disabled=not bool(db_files)):
        fpath = os.path.join(DB_DIR, selected_db)
        if os.path.exists(fpath):
            os.remove(fpath)
            st.rerun()

df_all = load_all_data()

with col_filter:
    st.subheader("Filter Dashboard")
    kanal_opts = ['Semua'] + (sorted(df_all['kanal'].dropna().unique().tolist()) if not df_all.empty else [])
    kat_opts = ['Semua'] + (sorted(df_all['kategori'].dropna().unique().tolist()) if not df_all.empty else [])

    selected_kanal = st.selectbox("Kanal:", options=kanal_opts)
    selected_kategori = st.selectbox("Kategori:", options=kat_opts)

st.divider()

# ==========================================================
# 4. RENDER KPI & 4 GRAFIK MATPLOTLIB
# ==========================================================
if df_all.empty:
    st.warning("**Database kosong.** Silakan unggah file CSV transaksi melalui panel di atas.")
    st.stop()

df = df_all.copy()
if selected_kanal != 'Semua':
    df = df[df['kanal'] == selected_kanal]
if selected_kategori != 'Semua':
    df = df[df['kategori'] == selected_kategori]

if df.empty:
    st.info("Tidak ada data untuk kombinasi filter yang dipilih.")
    st.stop()

# Hitung KPI
total_pendapatan = df['total_penjualan'].sum()
total_laba = df['laba_bersih'].sum()
margin_pct = (total_laba / total_pendapatan * 100) if total_pendapatan > 0 else 0
total_qty = df['qty'].sum()
total_transaksi = df['no_transaksi'].nunique()
aov = (total_pendapatan / total_transaksi) if total_transaksi > 0 else 0

# Tampilkan Kartu KPI (HTML)
kpi_html = f"""
<div style="display:flex; gap:12px; flex-wrap:wrap; margin:4px 0 20px 0; font-family:sans-serif;">
    <div style="flex:1; min-width:170px; background:#EFF6FF; border-left:5px solid #2563EB; padding:12px 16px; border-radius:8px;">
        <div style="font-size:12px; color:#4B5563;">TOTAL PENDAPATAN</div>
        <div style="font-size:20px; font-weight:bold; color:#1E3A8A;">Rp {total_pendapatan:,.0f}</div>
    </div>
    <div style="flex:1; min-width:170px; background:#ECFDF5; border-left:5px solid #10B981; padding:12px 16px; border-radius:8px;">
        <div style="font-size:12px; color:#4B5563;">LABA BERSIH (MARGIN)</div>
        <div style="font-size:20px; font-weight:bold; color:#065F46;">Rp {total_laba:,.0f} <span style="font-size:13px;">({margin_pct:.1f}%)</span></div>
    </div>
    <div style="flex:1; min-width:150px; background:#FFF7ED; border-left:5px solid #EA580C; padding:12px 16px; border-radius:8px;">
        <div style="font-size:12px; color:#4B5563;">TOTAL TERJUAL</div>
        <div style="font-size:20px; font-weight:bold; color:#9A3412;">{int(total_qty):,} pcs</div>
    </div>
    <div style="flex:1; min-width:150px; background:#F5F3FF; border-left:5px solid #7C3AED; padding:12px 16px; border-radius:8px;">
        <div style="font-size:12px; color:#4B5563;">TRANSAKSI / RATA-RATA</div>
        <div style="font-size:20px; font-weight:bold; color:#4C1D95;">{total_transaksi:,} <span style="font-size:12px;">(AOV {fmt_rp(aov)})</span></div>
    </div>
</div>
"""
st.markdown(kpi_html, unsafe_allow_html=True)

# Setup Matplotlib 2x2 Grid
plt.rcParams['axes.edgecolor'] = '#D1D5DB'
plt.rcParams['axes.linewidth'] = 0.8
fig, axes = plt.subplots(2, 2, figsize=(16, 11), dpi=110)
fig.patch.set_facecolor('#F9FAFB')

# GRAFIK 1: Top 10 Produk
ax1 = axes[0, 0]
ax1.set_facecolor('#FFFFFF')
top10 = df.groupby('produk')['total_penjualan'].sum().sort_values(ascending=True).tail(10)
colors_1 = ['#93C5FD'] * (len(top10) - 1) + ['#1D4ED8'] if len(top10) > 0 else []
bars1 = ax1.barh(top10.index, top10.values, color=colors_1, height=0.65)
ax1.set_title("1. Top 10 Produk dengan Pendapatan Tertinggi", fontsize=11, fontweight='bold', pad=10)
ax1.set_xlabel("Pendapatan (Rp)", fontsize=9)
ax1.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, p: f"{x/1e6:.0f} jt" if x >= 1e6 else f"{x/1e3:.0f} rb"))
ax1.grid(axis='x', linestyle='--', alpha=0.4)
ax1.set_axisbelow(True)
ax1.spines['top'].set_visible(False)
ax1.spines['right'].set_visible(False)
max_v1 = top10.max() if len(top10) > 0 else 1
ax1.set_xlim(0, max_v1 * 1.28)
for bar in bars1:
    w = bar.get_width()
    ax1.text(w + max_v1 * 0.015, bar.get_y() + bar.get_height()/2, fmt_rp(w),
             va='center', ha='left', fontsize=8.5, fontweight='bold', color='#1F2937')

# GRAFIK 2: Porsi Pendapatan per Kategori
ax2 = axes[0, 1]
ax2.set_facecolor('#FFFFFF')
cat_kanal = df.pivot_table(index='kategori', columns='kanal', values='total_penjualan', aggfunc='sum', fill_value=0)
cat_kanal['Total'] = cat_kanal.sum(axis=1)
cat_kanal = cat_kanal.sort_values('Total', ascending=True)
kanal_cols = [c for c in cat_kanal.columns if c != 'Total']
palette = ['#0F766E', '#F59E0B', '#6366F1', '#EC4899', '#14B8A6']
left_vals = np.zeros(len(cat_kanal))
for idx, col in enumerate(kanal_cols):
    ax2.barh(cat_kanal.index, cat_kanal[col], left=left_vals,
             label=col, color=palette[idx % len(palette)], height=0.6)
    left_vals += cat_kanal[col].values

ax2.set_title("2. Porsi Pendapatan per Kategori (Bertumpuk per Kanal)", fontsize=11, fontweight='bold', pad=10)
ax2.set_xlabel("Pendapatan (Rp)", fontsize=9)
ax2.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, p: f"{x/1e6:.0f} jt" if x >= 1e6 else f"{x/1e3:.0f} rb"))
ax2.grid(axis='x', linestyle='--', alpha=0.4)
ax2.set_axisbelow(True)
ax2.spines['top'].set_visible(False)
ax2.spines['right'].set_visible(False)
ax2.legend(title="Kanal", loc='lower right', frameon=True, fontsize=8.5)
max_v2 = cat_kanal['Total'].max() if len(cat_kanal) > 0 else 1
ax2.set_xlim(0, max_v2 * 1.38)
for i, (_, row) in enumerate(cat_kanal.iterrows()):
    pct = (row['Total'] / total_pendapatan * 100) if total_pendapatan > 0 else 0
    ax2.text(row['Total'] + max_v2 * 0.015, i, f"{fmt_rp(row['Total'])} ({pct:.1f}%)",
             va='center', ha='left', fontsize=8.5, fontweight='bold', color='#1F2937')

# GRAFIK 3: Tren Pendapatan Bulanan
ax3 = axes[1, 0]
ax3.set_facecolor('#FFFFFF')
monthly = df.groupby('bulan')[['total_penjualan', 'laba_bersih']].sum().reset_index()
x_pos = np.arange(len(monthly))
ax3.plot(x_pos, monthly['total_penjualan'], marker='o', linewidth=2.5, color='#2563EB', label='Pendapatan')
ax3.fill_between(x_pos, monthly['total_penjualan'], color='#2563EB', alpha=0.08)
ax3.plot(x_pos, monthly['laba_bersih'], marker='s', linewidth=2.0, linestyle='--', color='#10B981', label='Laba Bersih')
ax3.set_xticks(x_pos)
ax3.set_xticklabels(monthly['bulan'], rotation=0)
ax3.set_title("3. Tren Pendapatan & Laba Bersih Bulanan", fontsize=11, fontweight='bold', pad=10)
ax3.set_xlabel("Bulan", fontsize=9)
ax3.set_ylabel("Nilai (Rp)", fontsize=9)
ax3.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, p: f"{x/1e6:.0f} jt" if x >= 1e6 else f"{x/1e3:.0f} rb"))
ax3.grid(True, linestyle='--', alpha=0.4)
ax3.spines['top'].set_visible(False)
ax3.spines['right'].set_visible(False)
ax3.legend(loc='upper left', frameon=True, fontsize=8.5)
max_v3 = monthly['total_penjualan'].max() if len(monthly) > 0 else 1
ax3.set_ylim(0, max_v3 * 1.24)
for idx, row in monthly.iterrows():
    ax3.annotate(
        fmt_rp(row['total_penjualan']),
        xy=(idx, row['total_penjualan']),
        xytext=(0, 8), textcoords='offset points',
        ha='center', va='bottom', fontsize=8.5, fontweight='bold', color='#1D4ED8',
        bbox=dict(boxstyle='round,pad=0.15', fc='white', ec='none', alpha=0.8)
    )

# GRAFIK 4: Produk Terlaris Menurut Kategori
ax4 = axes[1, 1]
ax4.set_facecolor('#FFFFFF')
if selected_kategori == 'Semua':
    prod_cat = df.groupby(['kategori', 'produk'], as_index=False)['qty'].sum()
    best_cat = prod_cat.sort_values('qty', ascending=False).drop_duplicates('kategori')
    best_cat = best_cat.sort_values('qty', ascending=True)
    labels_4 = [f"{r['produk']}\n({r['kategori']})" for _, r in best_cat.iterrows()]
    vals_4 = best_cat['qty'].values
    title_4 = "4. Produk Terlaris (#1 Qty) per Kategori"
else:
    top_in_cat = df.groupby('produk')['qty'].sum().sort_values(ascending=True).tail(10)
    labels_4 = top_in_cat.index.tolist()
    vals_4 = top_in_cat.values
    title_4 = f"4. Top Produk Terlaris - {selected_kategori} (Qty)"

colors_4 = ['#FDBA74'] * (len(vals_4) - 1) + ['#EA580C'] if len(vals_4) > 0 else []
bars4 = ax4.barh(labels_4, vals_4, color=colors_4, height=0.65)
ax4.set_title(title_4, fontsize=11, fontweight='bold', pad=10)
ax4.set_xlabel("Jumlah Terjual (Qty)", fontsize=9)
ax4.grid(axis='x', linestyle='--', alpha=0.4)
ax4.set_axisbelow(True)
ax4.spines['top'].set_visible(False)
ax4.spines['right'].set_visible(False)
max_v4 = max(vals_4) if len(vals_4) > 0 else 1
ax4.set_xlim(0, max_v4 * 1.25)
for bar in bars4:
    w = bar.get_width()
    ax4.text(w + max_v4 * 0.015, bar.get_y() + bar.get_height()/2, f"{int(w):,} pcs",
             va='center', ha='left', fontsize=8.5, fontweight='bold', color='#1F2937')

plt.tight_layout()
st.pyplot(fig)
plt.close(fig)
gc.collect()