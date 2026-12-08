import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

from src.pola_antarmuka import rekap_bandwidth_per_gedung, terjemahkan_tabel_antarmuka
from src.rekap_bandwidth import muat_log_trafik, rekap_per_subnet

FITUR_TRAFIK = ["rx_kbps", "tx_kbps", "latency_ms", "packet_loss_pct"]


def _skor_mad_lokal(seri: pd.Series) -> pd.Series:
    median = seri.median()
    mad = (seri - median).abs().median()
    # Konstanta 0.6745 menormalisasi MAD agar setara simpangan baku pada distribusi normal.
    penyebut = mad if mad > 1e-6 else 1.0
    return (0.6745 * (seri - median) / penyebut).round(3)


def deteksi_lonjakan_ambang(
    df: pd.DataFrame,
    batas_rx_kbps: float = 85000.0,
    batas_latency_ms: float = 85.0,
    batas_loss_pct: float = 2.5,
    batas_mad_rx: float = 3.5,
) -> pd.DataFrame:
    keluaran = df.copy()
    keluaran["skor_mad_rx"] = keluaran.groupby("kode_interface")["rx_kbps"].transform(
        _skor_mad_lokal
    )

    daftar_alasan = []
    status_lonjakan = []

    for _, baris in keluaran.iterrows():
        sebab = []
        if baris["rx_kbps"] >= batas_rx_kbps or baris["skor_mad_rx"] >= batas_mad_rx:
            sebab.append("lonjakan_rx")
        if baris["latency_ms"] >= batas_latency_ms:
            sebab.append("latency_tinggi")
        if baris["packet_loss_pct"] >= batas_loss_pct:
            sebab.append("packet_loss_tinggi")

        status_lonjakan.append(len(sebab) > 0)
        daftar_alasan.append(",".join(sebab) if sebab else "normal")

    keluaran["lonjakan_ambang"] = status_lonjakan
    keluaran["alasan_lonjakan"] = daftar_alasan
    return keluaran


def deteksi_anomali_multivariat(
    df: pd.DataFrame,
    kontaminasi: float = 0.06,
    random_state: int = 42,
    izinkan_fallback_mad: bool = True,
) -> pd.DataFrame:
    if not 0.0 < kontaminasi < 0.5:
        raise ValueError("Nilai kontaminasi harus berada di antara 0.0 dan 0.5.")

    keluaran = df.copy()
    matriks = keluaran[FITUR_TRAFIK].to_numpy(dtype=float)

    if importlib.util.find_spec("sklearn") is not None:
        from sklearn.ensemble import IsolationForest
        from sklearn.preprocessing import StandardScaler

        matriks_skala = StandardScaler().fit_transform(matriks)
        model = IsolationForest(
            contamination=kontaminasi,
            random_state=random_state,
            n_estimators=150,
        )
        prediksi = model.fit_predict(matriks_skala)
        # Skor dibalik tandanya supaya nilai positif yang lebih besar berarti semakin menyimpang.
        skor = -model.decision_function(matriks_skala)
        keluaran["skor_anomali"] = np.round(skor, 4)
        keluaran["anomali_multivariat"] = prediksi == -1
        keluaran["metode_deteksi"] = "isolation_forest"
        return keluaran

    if not izinkan_fallback_mad:
        raise ImportError(
            "scikit-learn belum terpasang dan fallback MAD dinonaktifkan."
        )

    median_kol = np.median(matriks, axis=0)
    mad_kol = np.median(np.abs(matriks - median_kol), axis=0)
    mad_aman = np.where(mad_kol > 1e-6, mad_kol, 1.0)
    z_robust = 0.6745 * np.maximum(0.0, matriks - median_kol) / mad_aman
    skor_gabungan = np.sqrt(np.mean(z_robust**2, axis=1))

    ambang_kuantil = float(np.quantile(skor_gabungan, 1.0 - kontaminasi))
    keluaran["skor_anomali"] = np.round(skor_gabungan, 4)
    keluaran["anomali_multivariat"] = skor_gabungan >= ambang_kuantil
    keluaran["metode_deteksi"] = "robust_mad_fallback"
    return keluaran


def jalankan_analisis_lengkap(jalur_csv: str | Path) -> dict[str, object]:
    df_awal = muat_log_trafik(jalur_csv)
    df_gedung = terjemahkan_tabel_antarmuka(df_awal)
    df_ambang = deteksi_lonjakan_ambang(df_gedung)
    df_akhir = deteksi_anomali_multivariat(df_ambang)

    baris_lonjakan = df_akhir[df_akhir["lonjakan_ambang"]].reset_index(drop=True)
    return {
        "data_lengkap": df_akhir,
        "rekap_subnet": rekap_per_subnet(df_akhir),
        "rekap_gedung": rekap_bandwidth_per_gedung(df_akhir),
        "daftar_lonjakan": baris_lonjakan,
        "metode_multivariat": str(df_akhir["metode_deteksi"].iloc[0]),
    }


if __name__ == "__main__":
    jalur_default = Path(__file__).resolve().parents[1] / "data" / "log_trafik_lab.csv"
    hasil = jalankan_analisis_lengkap(jalur_default)
    print("Rekap volume trafik per kelompok gedung:")
    print(hasil["rekap_gedung"].to_string(index=False))
    print("\nTitik lonjakan trafik terdeteksi:")
    kolom_tampil = [
        "waktu",
        "kode_interface",
        "kelompok_gedung",
        "rx_kbps",
        "latency_ms",
        "packet_loss_pct",
        "alasan_lonjakan",
    ]
    print(hasil["daftar_lonjakan"][kolom_tampil].to_string(index=False))
