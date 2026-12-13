import gc
import os
import glob
import shutil
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import ipywidgets as widgets
from IPython.display import display, HTML, clear_output

# ==========================================================
# 1. KONFIGURASI FOLDER DATABASE & VALIDASI KOLOM
# ==========================================================
DB_DIR = "/content/db_transaksi"
os.makedirs(DB_DIR, exist_ok=True)

KOLOM_WAJIB = [
    'tanggal', 'no_transaksi', 'produk', 'kategori',
    'kanal', 'qty', 'total_penjualan', 'laba_bersih'
]

# Deteksi otomatis jika file dasar sudah diunggah ke /content/ Colab
for default_name in ["data_transaksi (2).csv", "data_transaksi.csv"]:
    src_path = os.path.join("/content", default_name)
    dst_path = os.path.join(DB_DIR, default_name)
    if os.path.exists(src_path) and not os.path.exists(dst_path):
        shutil.copy(src_path, dst_path)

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
    temp = None
    for fname in files:
        fpath = os.path.join(DB_DIR, fname)
        try:
            temp = pd.read_csv(fpath)
            temp.columns = [c.strip().lower() for c in temp.columns]
            if all(col in temp.columns for col in KOLOM_WAJIB):
                temp['sumber_file'] = fname
                dfs.append(temp)
            temp = None
        except Exception as e:
            temp = None
            print(f"Gagal membaca {fname}: {e}")

    if not dfs:
        del dfs, temp
        gc.collect()
        return pd.DataFrame()

    df = pd.concat(dfs, ignore_index=True)
    # Lepaskan daftar DataFrame mentah segera setelah digabung
    del dfs, temp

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
# 3. KOMPONEN WIDGET INTERAKTIF
# ==========================================================
upload_widget = widgets.FileUpload(
    accept='.csv',
    multiple=True,
    description='Tambah CSV',
    button_style='success',
    icon='upload'
)

db_select = widgets.Select(
    options=get_db_files(),
    description='Database:',
    rows=4,
    layout=widgets.Layout(width='380px')
)

btn_delete = widgets.Button(
    description='Hapus Database Terpilih',
    button_style='danger',
    icon='trash',
    layout=widgets.Layout(width='210px')
)

filter_kanal = widgets.Dropdown(
    options=['Semua'],
    value='Semua',
    description='Kanal:',
    layout=widgets.Layout(width='230px')
)

filter_kategori = widgets.Dropdown(
    options=['Semua'],
    value='Semua',
    description='Kategori:',
    layout=widgets.Layout(width='280px')
)

status_label = widgets.HTML(value="<i>Siap digunakan. Unggah file CSV jika database masih kosong.</i>")
dashboard_out = widgets.Output()

# ==========================================================
# 4. FUNGSI RENDER KPI & 4 GRAFIK MATPLOTLIB
# ==========================================================
def update_filter_options(df):
    kanal_opts = ['Semua'] + (sorted(df['kanal'].dropna().unique().tolist()) if not df.empty else [])
    kat_opts = ['Semua'] + (sorted(df['kategori'].dropna().unique().tolist()) if not df.empty else [])

    old_kanal = filter_kanal.value
    old_kat = filter_kategori.value

    filter_kanal.options = kanal_opts
    filter_kanal.value = old_kanal if old_kanal in kanal_opts else 'Semua'

    filter_kategori.options = kat_opts
    filter_kategori.value = old_kat if old_kat in kat_opts else 'Semua'

def render_dashboard(*args):
    with dashboard_out:
        clear_output(wait=True)
        df_all = load_all_data()

        if df_all.empty:
            del df_all
            gc.collect()
            display(HTML("""
            <div style='padding:20px; background:#FEF2F2; border:1px solid #FECACA; border-radius:8px; color:#991B1B;'>
                <b>Database kosong.</b> Silakan klik tombol <b>Tambah CSV</b> di atas untuk mengunggah file transaksi.
            </div>
            """))
            return

        # Terapkan filter tanpa menyimpan salinan berulang setelah selesai dipakai
        df = df_all
        if filter_kanal.value != 'Semua':
            df = df[df['kanal'] == filter_kanal.value]
        if filter_kategori.value != 'Semua':
            df = df[df['kategori'] == filter_kategori.value]
        df = df.copy()
        del df_all

        if df.empty:
            del df
            gc.collect()
            display(HTML("<div style='padding:14px; background:#FFFBEB; border:1px solid #FDE68A; border-radius:8px;'>Tidak ada data untuk kombinasi filter yang dipilih.</div>"))
            return

        # Hitung KPI
        total_pendapatan = df['total_penjualan'].sum()
        total_laba = df['laba_bersih'].sum()
        margin_pct = (total_laba / total_pendapatan * 100) if total_pendapatan > 0 else 0
        total_qty = df['qty'].sum()
        total_transaksi = df['no_transaksi'].nunique()
        aov = (total_pendapatan / total_transaksi) if total_transaksi > 0 else 0

        # Tampilkan Kartu KPI (HTML)
        kpi_html = f"""
        <div style="display:flex; gap:12px; flex-wrap:wrap; margin:12px 0 18px 0; font-family:sans-serif;">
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
        display(HTML(kpi_html))

        # Setup Matplotlib 2x2 Grid
        plt.rcParams['axes.edgecolor'] = '#D1D5DB'
        plt.rcParams['axes.linewidth'] = 0.8
        fig, axes = plt.subplots(2, 2, figsize=(16, 11), dpi=110)
        fig.patch.set_facecolor('#F9FAFB')

        # ------------------------------------------------------
        # GRAFIK 1: 10 Produk Pendapatan Tertinggi (Batang Horizontal)
        # ------------------------------------------------------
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
        del top10, colors_1, bars1, ax1

        # ------------------------------------------------------
        # GRAFIK 2: Porsi Pendapatan per Kategori (Batang Bertumpuk per Kanal)
        # ------------------------------------------------------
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
        del cat_kanal, kanal_cols, left_vals, ax2

        # ------------------------------------------------------
        # GRAFIK 3: Tren Pendapatan Bulanan (Diagram Garis)
        # ------------------------------------------------------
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
        del monthly, x_pos, ax3

        # ------------------------------------------------------
        # GRAFIK 4: Produk Terlaris Menurut Kategori (Batang Horizontal)
        # ------------------------------------------------------
        ax4 = axes[1, 1]
        ax4.set_facecolor('#FFFFFF')
        if filter_kategori.value == 'Semua':
            prod_cat = df.groupby(['kategori', 'produk'], as_index=False)['qty'].sum()
            best_cat = prod_cat.sort_values('qty', ascending=False).drop_duplicates('kategori')
            best_cat = best_cat.sort_values('qty', ascending=True)
            labels_4 = [f"{r['produk']}\n({r['kategori']})" for _, r in best_cat.iterrows()]
            vals_4 = best_cat['qty'].values
            title_4 = "4. Produk Terlaris (#1 Qty) per Kategori"
            del prod_cat, best_cat
        else:
            top_in_cat = df.groupby('produk')['qty'].sum().sort_values(ascending=True).tail(10)
            labels_4 = top_in_cat.index.tolist()
            vals_4 = top_in_cat.values
            title_4 = f"4. Top Produk Terlaris - {filter_kategori.value} (Qty)"
            del top_in_cat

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
        del labels_4, vals_4, colors_4, bars4, ax4

        # DataFrame utama sudah selesai dipakai untuk seluruh KPI dan grafik
        del df

        plt.tight_layout()
        plt.show()
        plt.close(fig)
        del fig, axes
        gc.collect()

# ==========================================================
# 5. HANDLER TAMBAH & HAPUS FILE DATABASE
# ==========================================================
def on_upload_change(change):
    uploaded = change['new']
    if not uploaded:
        return

    # Kompatibel dengan ipywidgets versi 7 (dict) dan versi 8 (tuple)
    items = uploaded.items() if isinstance(uploaded, dict) else [(f['name'], f) for f in uploaded]
    saved_files = []
    rejected_files = []

    for fname, file_info in items:
        fpath = os.path.join(DB_DIR, fname)
        with open(fpath, 'wb') as f:
            f.write(file_info['content'])
        # Validasi struktur kolom
        check_df = None
        try:
            check_df = pd.read_csv(fpath, nrows=5)
            cols = [c.strip().lower() for c in check_df.columns]
            if all(k in cols for k in KOLOM_WAJIB):
                saved_files.append(fname)
            else:
                os.remove(fpath)
                rejected_files.append(fname)
        except Exception:
            if os.path.exists(fpath):
                os.remove(fpath)
            rejected_files.append(fname)
        finally:
            if check_df is not None:
                del check_df

    # Reset widget upload
    upload_widget.value.clear() if isinstance(upload_widget.value, dict) else setattr(upload_widget, 'value', ())
    if hasattr(upload_widget, '_counter'):
        upload_widget._counter = 0

    db_select.options = get_db_files()
    all_data = load_all_data()
    update_filter_options(all_data)
    del all_data

    msg = []
    if saved_files:
        msg.append(f"<span style='color:green;'><b>Berhasil ditambahkan:</b> {', '.join(saved_files)}</span>")
    if rejected_files:
        msg.append(f"<span style='color:red;'><b>Ditolak (kolom tidak sesuai):</b> {', '.join(rejected_files)}</span>")
    status_label.value = " | ".join(msg)
    gc.collect()
    render_dashboard()

def on_delete_click(b):
    selected = db_select.value
    if not selected:
        status_label.value = "<span style='color:orange;'>Pilih dulu file database yang ingin dihapus.</span>"
        return

    fpath = os.path.join(DB_DIR, selected)
    if os.path.exists(fpath):
        os.remove(fpath)
        status_label.value = f"<span style='color:#B91C1C;'><b>File dihapus:</b> {selected}</span>"

    db_select.options = get_db_files()
    all_data = load_all_data()
    update_filter_options(all_data)
    del all_data
    gc.collect()
    render_dashboard()

# Hubungkan event listener
upload_widget.observe(on_upload_change, names='value')
btn_delete.on_click(on_delete_click)
filter_kanal.observe(render_dashboard, names='value')
filter_kategori.observe(render_dashboard, names='value')

# ==========================================================
# 6. TAMPILKAN PANEL KONTROL & DASHBOARD
# ==========================================================
_init_df = load_all_data()
update_filter_options(_init_df)
del _init_df
gc.collect()

panel_db = widgets.VBox([
    widgets.HTML("<h3 style='margin:0 0 6px 0;'>Manajemen File Database (.csv)</h3>"),
    widgets.HBox([upload_widget, btn_delete]),
    db_select,
    status_label
])

panel_filter = widgets.VBox([
    widgets.HTML("<h3 style='margin:0 0 6px 0;'>Filter Dashboard</h3>"),
    filter_kanal,
    filter_kategori
])

ui = widgets.VBox([
    widgets.HTML("<h2 style='margin:0 0 10px 0; color:#111827;'>Dashboard Interaktif KPI Penjualan</h2>"),
    widgets.HBox([panel_db, panel_filter], layout=widgets.Layout(gap='30px', align_items='flex-start')),
    widgets.HTML("<hr style='margin:14px 0;'>"),
    dashboard_out
])

display(ui)
render_dashboard()