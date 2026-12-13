# Hitung KPI
total_pendapatan = df['total_penjualan'].sum()
total_laba = df['laba_bersih'].sum()
margin_pct = (total_laba / total_pendapatan * 100) if total_pendapatan > 0 else 0
total_qty = df['qty'].sum()
total_transaksi = df['no_transaksi'].nunique()

# Tampilkan Kartu KPI
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total Pendapatan", fmt_rp(total_pendapatan))
k2.metric("Total Laba Bersih", fmt_rp(total_laba))
k3.metric("Margin Laba", f"{margin_pct:.1f}%")
k4.metric("Total Transaksi", f"{total_transaksi:,}")
k5.metric("Total Qty Terjual", f"{total_qty:,.0f}")

st.divider()

# Render 4 Grafik Matplotlib
fig, axes = plt.subplots(2, 2, figsize=(14, 9))
plt.subplots_adjust(hspace=0.4, wspace=0.25)

# 1. Tren Pendapatan & Laba Bulanan
bulanan = df.groupby('bulan')[['total_penjualan', 'laba_bersih']].sum().sort_index()
axes[0, 0].plot(bulanan.index, bulanan['total_penjualan'], marker='o', label='Pendapatan', color='#1f77b4')
axes[0, 0].plot(bulanan.index, bulanan['laba_bersih'], marker='s', label='Laba Bersih', color='#2ca02c')
axes[0, 0].set_title("Tren Pendapatan & Laba Bulanan", fontweight='bold')
axes[0, 0].yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: fmt_rp(x)))
axes[0, 0].tick_params(axis='x', rotation=45)
axes[0, 0].legend()
axes[0, 0].grid(True, linestyle='--', alpha=0.5)

# 2. Pendapatan per Kategori
per_kat = df.groupby('kategori')['total_penjualan'].sum().sort_values(ascending=True)
axes[0, 1].barh(per_kat.index, per_kat.values, color='#ff7f0e')
axes[0, 1].set_title("Pendapatan per Kategori", fontweight='bold')
axes[0, 1].xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: fmt_rp(x)))
axes[0, 1].grid(True, axis='x', linestyle='--', alpha=0.5)

# 3. Proporsi Pendapatan per Kanal
per_kanal = df.groupby('kanal')['total_penjualan'].sum()
axes[1, 0].pie(per_kanal.values, labels=per_kanal.index, autopct='%1.1f%%', startangle=140)
axes[1, 0].set_title("Proporsi Pendapatan per Kanal", fontweight='bold')

# 4. Top 5 Produk Terlaris (Berdasarkan Pendapatan)
top_prod = df.groupby('produk')['total_penjualan'].sum().nlargest(5).sort_values(ascending=True)
axes[1, 1].barh(top_prod.index, top_prod.values, color='#9467bd')
axes[1, 1].set_title("Top 5 Produk (Pendapatan)", fontweight='bold')
axes[1, 1].xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: fmt_rp(x)))
axes[1, 1].grid(True, axis='x', linestyle='--', alpha=0.5)

st.pyplot(fig)
plt.close(fig)