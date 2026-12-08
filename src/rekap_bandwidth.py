from pathlib import Path
import pandas as pd

KOLOM_WAJIB = (
    "waktu",
    "kode_interface",
    "subnet_vlan",
    "rx_kbps",
    "tx_kbps",
    "latency_ms",
    "packet_loss_pct",
)


def muat_log_trafik(jalur_csv: str | Path, interval_menit: int = 15) -> pd.DataFrame:
    df = pd.read_csv(jalur_csv)
    kolom_kurang = [kol for kol in KOLOM_WAJIB if kol not in df.columns]
    if kolom_kurang:
        raise ValueError(f"Kolom wajib tidak ditemukan pada CSV: {kolom_kurang}")

    df = df.copy()
    df["waktu"] = pd.to_datetime(df["waktu"])
    for kol in ("rx_kbps", "tx_kbps", "latency_ms", "packet_loss_pct"):
        df[kol] = pd.to_numeric(df[kol], errors="raise")

    df["total_kbps"] = df["rx_kbps"] + df["tx_kbps"]
    # Konversi kilobit per detik selama interval pencatatan menjadi megabyte desimal.
    faktor_mb = (interval_menit * 60.0) / 8000.0
    df["estimasi_volume_mb"] = (df["total_kbps"] * faktor_mb).round(2)
    return df.sort_values(["waktu", "kode_interface"]).reset_index(drop=True)


def rekap_per_subnet(df: pd.DataFrame) -> pd.DataFrame:
    if "total_kbps" not in df.columns or "estimasi_volume_mb" not in df.columns:
        raise ValueError("DataFrame harus diproses melalui muat_log_trafik terlebih dahulu.")

    ringkasan = (
        df.groupby(["subnet_vlan", "kode_interface"], as_index=False)
        .agg(
            jumlah_sampel=("waktu", "count"),
            rata_rx_kbps=("rx_kbps", "mean"),
            puncak_rx_kbps=("rx_kbps", "max"),
            rata_tx_kbps=("tx_kbps", "mean"),
            rata_latency_ms=("latency_ms", "mean"),
            maks_latency_ms=("latency_ms", "max"),
            maks_packet_loss_pct=("packet_loss_pct", "max"),
            total_volume_mb=("estimasi_volume_mb", "sum"),
        )
        .sort_values("total_volume_mb", ascending=False)
        .reset_index(drop=True)
    )

    for kol in ("rata_rx_kbps", "puncak_rx_kbps", "rata_tx_kbps", "rata_latency_ms", "total_volume_mb"):
        ringkasan[kol] = ringkasan[kol].round(2)
    return ringkasan
