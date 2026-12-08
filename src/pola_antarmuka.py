import re
import pandas as pd

_POLA_VLAN = re.compile(r"^vlan(\d+)(?:[-_](.+))?$", re.IGNORECASE)
_POLA_ETHER = re.compile(r"^ether(\d+)(?:[-_](.+))?$", re.IGNORECASE)
_POLA_SFP = re.compile(r"^sfp(?:-plus)?(\d+)(?:[-_](.+))?$", re.IGNORECASE)
_POLA_WLAN = re.compile(r"^wlan(\d+)(?:[-_](.+))?$", re.IGNORECASE)

_PETA_VLAN_GEDUNG = {
    10: ("Gedung Lab Komputer (Jarkom)", "Subnet Praktikum"),
    20: ("Gedung Lab Komputer (RPL)", "Subnet Praktikum"),
    30: ("Gedung Biro Akademik", "Subnet Administrasi"),
    40: ("Gedung Perpustakaan Kampus", "Hotspot Mahasiswa"),
}


def terjemahkan_kode_interface(kode_mentah: str) -> dict[str, object]:
    teks = str(kode_mentah).strip().lower()

    cocok_vlan = _POLA_VLAN.match(teks)
    if cocok_vlan:
        id_vlan = int(cocok_vlan.group(1))
        akhiran = (cocok_vlan.group(2) or "").replace("_", "-")
        if id_vlan in _PETA_VLAN_GEDUNG:
            gedung, peran = _PETA_VLAN_GEDUNG[id_vlan]
        elif "lab" in akhiran:
            gedung, peran = ("Gedung Laboratorium Terpadu", "Subnet Praktikum")
        else:
            gedung, peran = (f"Segmen Gedung VLAN {id_vlan}", "Subnet Internal")
        return {
            "kode_bersih": teks,
            "jenis_port": "VLAN Virtual",
            "nomor_vlan": id_vlan,
            "kelompok_gedung": gedung,
            "peran_jaringan": peran,
        }

    cocok_ether = _POLA_ETHER.match(teks)
    if cocok_ether:
        akhiran = (cocok_ether.group(2) or "").replace("_", "-")
        if "wan" in akhiran or "isp" in akhiran:
            gedung, peran = ("Gerbang Internet Kampus", "Uplink ISP")
        else:
            gedung, peran = ("Ruang Server Pusat", "Tautan Ethernet Lokal")
        return {
            "kode_bersih": teks,
            "jenis_port": "Ethernet",
            "nomor_vlan": 0,
            "kelompok_gedung": gedung,
            "peran_jaringan": peran,
        }

    cocok_sfp = _POLA_SFP.match(teks)
    if cocok_sfp:
        akhiran = (cocok_sfp.group(2) or "").replace("_", "-")
        if "teknik" in akhiran:
            gedung = "Distribusi Utama Fakultas Teknik"
        else:
            gedung = "Distribusi Serat Optik Kampus"
        return {
            "kode_bersih": teks,
            "jenis_port": "SFP+ Serat Optik",
            "nomor_vlan": 0,
            "kelompok_gedung": gedung,
            "peran_jaringan": "Backbone Antar-Gedung",
        }

    cocok_wlan = _POLA_WLAN.match(teks)
    if cocok_wlan:
        akhiran = (cocok_wlan.group(2) or "").replace("_", "-")
        if "perpus" in akhiran:
            gedung = "Gedung Perpustakaan Lantai 2"
        else:
            gedung = "Area Akses Nirkabel Kampus"
        return {
            "kode_bersih": teks,
            "jenis_port": "Akses Nirkabel",
            "nomor_vlan": 0,
            "kelompok_gedung": gedung,
            "peran_jaringan": "Hotspot Mahasiswa",
        }

    return {
        "kode_bersih": teks,
        "jenis_port": "Antarmuka Lainnya",
        "nomor_vlan": 0,
        "kelompok_gedung": "Zona Jaringan Tidak Terpetakan",
        "peran_jaringan": "Tautan Umum",
    }


def terjemahkan_tabel_antarmuka(
    df: pd.DataFrame, kolom_kode: str = "kode_interface"
) -> pd.DataFrame:
    if kolom_kode not in df.columns:
        raise KeyError(f"Kolom {kolom_kode} tidak ditemukan pada DataFrame.")

    hasil_peta = df[kolom_kode].map(terjemahkan_kode_interface).apply(pd.Series)
    keluaran = df.copy()
    for kol in ("jenis_port", "nomor_vlan", "kelompok_gedung", "peran_jaringan"):
        keluaran[kol] = hasil_peta[kol]
    return keluaran


def rekap_bandwidth_per_gedung(df_terjemahan: pd.DataFrame) -> pd.DataFrame:
    wajib = ("kelompok_gedung", "peran_jaringan", "rx_kbps", "estimasi_volume_mb")
    for kol in wajib:
        if kol not in df_terjemahan.columns:
            raise ValueError(f"Kolom {kol} belum tersedia untuk rekap gedung.")

    rekap = (
        df_terjemahan.groupby(["kelompok_gedung", "peran_jaringan"], as_index=False)
        .agg(
            rata_rx_kbps=("rx_kbps", "mean"),
            puncak_rx_kbps=("rx_kbps", "max"),
            rata_latency_ms=("latency_ms", "mean"),
            total_volume_mb=("estimasi_volume_mb", "sum"),
        )
        .sort_values("total_volume_mb", ascending=False)
        .reset_index(drop=True)
    )
    for kol in ("rata_rx_kbps", "puncak_rx_kbps", "rata_latency_ms", "total_volume_mb"):
        rekap[kol] = rekap[kol].round(2)
    return rekap
