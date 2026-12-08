# Netwatch MikroTik Kampus

Skrip Python dan notebook Jupyter untuk merekap pemakaian bandwidth per subnet VLAN serta menerjemahkan kode antarmuka mentah router MikroTik (`ether1-wan-isp`, `sfp-plus1-core-teknik`, `vlan10-lab-jarkom`, `wlan1-perpus-lt2`) menjadi kelompok gedung kampus. Modul ini juga memeriksa titik lonjakan trafik unduh, kenaikan latency, dan packet loss menggunakan aturan ambang operasional, simpangan median lokal (`MAD`), serta `IsolationForest` dari Scikit-Learn.

## Perangkat dan Pustaka

- Python 3.10+
- `pandas` dan `numpy` untuk agregasi volume trafik per interval pencatatan 15 menit
- `scikit-learn` untuk deteksi anomali multivariat `IsolationForest` (disertai cadangan jarak `MAD` deterministik bila pustaka belum terpasang)
- `matplotlib` dan Jupyter Notebook untuk penelusuran grafik laju trafik antarmuka

## Struktur Modul

| Jalur Berkas | Keterangan |
|---|---|
| `data/log_trafik_lab.csv` | Rekaman sampel 72 baris metrik 6 antarmuka router kampus dari pukul 07.30 sampai 10.15 |
| `src/rekap_bandwidth.py` | Pembacaan CSV log trafik, konversi laju kbps ke volume megabyte, dan rekap per subnet VLAN |
| `src/pola_antarmuka.py` | Pemetaan awalan port dan nomor VLAN mentah ke kelompok gedung serta peran jaringan |
| `src/deteksi_lonjakan.py` | Pemeriksaan lonjakan berbasis ambang operasional, skor MAD per port, dan `IsolationForest` |
| `notebooks/analisis_trafik_jaringan.ipynb` | Notebook pemeriksaan tabel volume gedung dan visualisasi tren trafik pagi |
| `tests/test_netwatch.py` | Pengujian unit memakai pustaka standar `unittest` |

## Hasil Uji pada Data Sampel

Eksekusi `python -m src.deteksi_lonjakan` pada 72 baris `data/log_trafik_lab.csv` menghasilkan estimasi total volume jalur `Gerbang Internet Kampus` sebesar `110328.75 MB` dengan puncak unduh `148500.0 kbps`, diikuti jalur `Distribusi Utama Fakultas Teknik` sebesar `82316.25 MB`. Pemeriksaan ambang dan skor `MAD` mendeteksi 6 baris kejadian lonjakan, mencakup kepadatan unduh pada `vlan10-lab-jarkom` pukul `09:15` (`94200.0 kbps`, latency `96.4 ms`), interferensi pada `wlan1-perpus-lt2` pukul `09:45` (latency `134.2 ms`, packet loss `4.6%`), serta lonjakan unduh pada `vlan20-lab-rpl` pukul `10:00` (`88600.0 kbps`).

## Cara Menjalankan

```bash
pip install -r requirements.txt
python -m src.deteksi_lonjakan
python -m unittest discover -s tests -v
```

Untuk membuka lembar kerja eksperimen secara interaktif, jalankan `jupyter notebook notebooks/analisis_trafik_jaringan.ipynb`.

## Lisensi

Dirilis di bawah lisensi MIT. Lihat berkas `LICENSE` (`Copyright (c) 2026 Fauzan Aidil Luthfi`).
