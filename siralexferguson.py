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

def load_single_csv(fname):
    fpath = os.path.join(DB_DIR, fname)
    df = pd.read_csv(fpath)
    df.columns = [c.strip().lower() for c in df.columns]
    for num_col in ['qty', 'total_penjualan', 'laba_bersih']:
        if num_col in df.columns:
            df[num_col] = pd.to_numeric(df[num_col], errors='coerce').fillna(0)
    return df

def save_single_csv(fname, df):
    fpath = os.path.join(DB_DIR, fname)
    cols_to_save = [c for c in KOLOM_WAJIB if c in df.columns]
    df_out = df[cols_to_save].copy()
    df_out.to_csv(fpath, index=False)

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
        "Pilih file database:",
        options=db_files if db_files else ["(Belum ada file)"]
    )

    if st.button("Hapus File Database Terpilih", type="primary", disabled=not bool(db_files)):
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

# ==========================================================
# 3B. KELOLA ISI DATA (TAMBAH, EDIT, HAPUS BARIS)
# ==========================================================
if db_files and selected_db in db_files:
    with st.expander(f"Kelola Isi Data — {selected_db} (Tambah / Edit / Hapus Baris)", expanded=False):
        df_target = load_single_csv(selected_db)

        tab_tambah, tab_edit, tab_hapus = st.tabs([
            "Tambah Baris Baru",
            "Edit Baris",
            "Hapus Baris"
        ])

        # --- TAB 1: TAMBAH BARIS ---
        with tab_tambah:
            with st.form("form_tambah_baris", clear_on_submit=True):
                c1, c2, c3, c4 = st.columns(4)
                with c1:
                    new_tanggal = st.text_input("tanggal (contoh: 15/05/2026 atau 2026-05-15)")
                with c2:
                    new_no_trx = st.text_input("no_transaksi")
                with c3:
                    new_produk = st.text_input("produk")
                with c4:
                    new_kategori = st.text_input("kategori")

                c5, c6, c7, c8 = st.columns(4)
                with c5:
                    new_kanal = st.text_input("kanal")
                with c6:
                    new_qty = st.number_input("qty", min_value=0.0, step=1.0, value=1.0)
                with c7:
                    new_penjualan = st.number_input("total_penjualan", min_value=0.0, step=1000.0, value=0.0)
                with c8:
                    new_laba = st.number_input("laba_bersih", step=1000.0, value=0.0)

                submitted_add = st.form_submit_button("Simpan Baris Baru")
                if submitted_add:
                    if not new_tanggal.strip() or not new_no_trx.strip() or not new_produk.strip():
                        st.error("Kolom `tanggal`, `no_transaksi`, dan `produk` wajib diisi.")
                    else:
                        row_baru = {
                            'tanggal': new_tanggal.strip(),
                            'no_transaksi': new_no_trx.strip(),
                            'produk': new_produk.strip(),
                            'kategori': new_kategori.strip() or "Umum",
                            'kanal': new_kanal.strip() or "Umum",
                            'qty': new_qty,
                            'total_penjualan': new_penjualan,
                            'laba_bersih': new_laba
                        }
                        df_updated = pd.concat([df_target, pd.DataFrame([row_baru])], ignore_index=True)
                        save_single_csv(selected_db, df_updated)
                        st.success("Baris baru berhasil ditambahkan ke database.")
                        st.rerun()

        # --- TAB 2: EDIT BARIS ---
        with tab_edit:
            if df_target.empty:
                st.info("File database ini belum memiliki baris data untuk diedit.")
            else:
                opsi_baris = [
                    f"Baris #{idx} | {r.get('tanggal', '')} | {r.get('no_transaksi', '')} | {r.get('produk', '')}"
                    for idx, r in df_target.iterrows()
                ]
                pilihan_edit = st.selectbox("Pilih baris yang ingin diedit:", options=opsi_baris, key="select_edit_row")
                idx_edit = int(pilihan_edit.split("#")[1].split(" |")[0])
                row_lama = df_target.loc[idx_edit]

                with st.form("form_edit_baris"):
                    e1, e2, e3, e4 = st.columns(4)
                    with e1:
                        edit_tanggal = st.text_input("tanggal", value=str(row_lama.get('tanggal', '')))
                    with e2:
                        edit_no_trx = st.text_input("no_transaksi", value=str(row_lama.get('no_transaksi', '')))
                    with e3:
                        edit_produk = st.text_input("produk", value=str(row_lama.get('produk', '')))
                    with e4:
                        edit_kategori = st.text_input("kategori", value=str(row_lama.get('kategori', '')))

                    e5, e6, e7, e8 = st.columns(4)
                    with e5:
                        edit_kanal = st.text_input("kanal", value=str(row_lama.get('kanal', '')))
                    with e6:
                        edit_qty = st.number_input("qty", value=float(row_lama.get('qty', 0)), step=1.0)
                    with e7:
                        edit_penjualan = st.number_input("total_penjualan", value=float(row_lama.get('total_penjualan', 0)), step=1000.0)
                    with e8:
                        edit_laba = st.number_input("laba_bersih", value=float(row_lama.get('laba_bersih', 0)), step=1000.0)

                    submitted_edit = st.form_submit_button("Simpan Perubahan Baris")
                    if submitted_edit:
                        df_target.at[idx_edit, 'tanggal'] = edit_tanggal.strip()
                        df_target.at[idx_edit, 'no_transaksi'] = edit_no_trx.strip()
                        df_target.at[idx_edit, 'produk'] = edit_produk.strip()
                        df_target.at[idx_edit, 'kategori'] = edit_kategori.strip()
                        df_target.at[idx_edit, 'kanal'] = edit_kanal.strip()
                        df_target.at[idx_edit, 'qty'] = edit_qty
                        df_target.at[idx_edit, 'total_penjualan'] = edit_penjualan
                        df_target.at[idx_edit, 'laba_bersih'] = edit_laba

                        save_single_csv(selected_db, df_target)
                        st.success(f"Baris #{idx_edit} berhasil diperbarui.")
                        st.rerun()

        # --- TAB 3: HAPUS BARIS ---
        with tab_hapus:
            if df_target.empty:
                st.info("File database ini tidak memiliki baris data untuk dihapus.")
            else:
                opsi_hapus = [
                    f"Baris #{idx} | {r.get('tanggal', '')} | {r.get('no_transaksi', '')} | {r.get('produk', '')} | {fmt_rp(float(r.get('total_penjualan', 0)))}"
                    for idx, r in df_target.iterrows()
                ]
                baris_terpilih = st.multiselect(
                    "Pilih satu atau beberapa baris yang ingin dihapus:",
                    options=opsi_hapus
                )

                if st.button("Hapus Baris Terpilih", type="secondary", disabled=not bool(baris_terpilih)):
                    indices_to_drop = [int(item.split("#")[1].split(" |")[0]) for item in baris_terpilih]
                    df_after_drop = df_target.drop(index=indices_to_drop).reset_index(drop=True)
                    save_single_csv(selected_db, df_after_drop)
                    st.success(f"{len(indices_to_drop)} baris berhasil dihapus dari {selected_db}.")
                    st.rerun()

        st.caption("Cuplikan isi file terpilih saat ini:")
        st.dataframe(df_target, use_container_width=True, height=220)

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
total_transaksi =