import csv
import json
import math
import os
import urllib.request

FOLDER = os.path.dirname(os.path.abspath(__file__))
RUTE_CSV = os.path.join(FOLDER, "data", "rute.csv")
JALUR_DIR = os.path.join(FOLDER, "data", "jalur")

START_LAT = -6.284631
START_LON = 107.170799
BEARING_DEG = 122.0


def hav(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dlat = math.radians(b[0] - a[0])
    dlon = math.radians(b[1] - a[1])
    h = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def ambil_jalur(lat1, lon1, lat2, lon2):
    endpoints = [
        f"https://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}?overview=full&geometries=geojson",
        f"https://routing.openstreetmap.de/routed-foot/route/v1/foot/{lon1},{lat1};{lon2},{lat2}?overview=full&geometries=geojson",
    ]
    for url in endpoints:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "OUTSTEP/1.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            routes = data.get("routes") or []
            if routes:
                coords = routes[0]["geometry"]["coordinates"]
                titik = [[float(c[1]), float(c[0])] for c in coords]
                if len(titik) >= 2:
                    return titik
        except Exception:
            continue
    return []


def potong(pts, km):
    out = [pts[0]]
    jarak_sekarang = 0.0
    for _, b in zip(pts, pts[1:]):
        ruas = hav(out[-1], b)
        if ruas <= 0:
            continue
        if jarak_sekarang + ruas >= km:
            sisa = km - jarak_sekarang
            f = sisa / ruas
            out.append([
                out[-1][0] + (b[0] - out[-1][0]) * f,
                out[-1][1] + (b[1] - out[-1][1]) * f,
            ])
            break
        out.append(b)
        jarak_sekarang += ruas
    return out


def main():
    os.makedirs(JALUR_DIR, exist_ok=True)
    with open(RUTE_CSV, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    bearing = math.radians(BEARING_DEG)

    for r in rows:
        if not r.get("id") or not r.get("jarak_diukur_km"):
            continue
        try:
            rid = str(int(float(r["id"])))
            nama = (r.get("nama_rute") or f"Rute {rid}").strip()
            km = float(r["jarak_diukur_km"])

            estimasi = max(km * 1.25, 1.0)
            end_lat = START_LAT + (estimasi / 111.32) * math.cos(bearing)
            end_lon = START_LON + (estimasi / (111.32 * math.cos(math.radians(START_LAT)))) * math.sin(bearing)

            pts = ambil_jalur(START_LAT, START_LON, end_lat, end_lon)
            if not pts:
                print(f"[GAGAL] {rid}.gpx: gagal ambil jalur jalan")
                continue

            pts[0] = [START_LAT, START_LON]
            final = potong(pts, km)

            xml_pts = "\n".join(
                f'      <trkpt lat="{a:.6f}" lon="{o:.6f}"></trkpt>' for a, o in final
            )
            xml = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<gpx version="1.1" creator="OUTSTEP" xmlns="http://www.topografix.com/GPX/1/1">\n'
                '  <trk>\n'
                f'    <name>{nama}</name>\n'
                '    <trkseg>\n'
                f'{xml_pts}\n'
                '    </trkseg>\n'
                '  </trk>\n'
                '</gpx>\n'
            )
            out_path = os.path.join(JALUR_DIR, f"{rid}.gpx")
            with open(out_path, "w", encoding="utf-8") as out_f:
                out_f.write(xml)
            print(f"[OK] {rid}.gpx -> {len(final)} titik | start=({final[0][0]:.6f}, {final[0][1]:.6f})")
        except Exception as e:
            print(f"[ERR] baris {r}: {e}")


if __name__ == "__main__":
    main()
