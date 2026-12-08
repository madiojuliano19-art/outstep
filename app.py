# app.py - main application for the OUTSTEP web app
# How to run: python app.py, then open http://127.0.0.1:5000

import csv  # read rute.csv
import math  # math.ceil for rounding up
import os  # check whether files exist
import xml.etree.ElementTree as ET  # parse GPX files

import pandas as pd
from flask import Flask, abort, redirect, render_template, request, url_for

app = Flask(__name__)

# ---------- 1. ASSUMPTIONS ----------
MET = {"Jalan": 3.5, "Jogging": 7.0, "Lari": 9.8}  # intensity per activity
SPEED = {"Jalan": 5, "Jogging": 8, "Lari": 10}  # km per hour
MAX_REPEAT = 4  # maximum route repeats considered feasible
MAX_CALORIE_RATIO = 1.5  # exclude routes whose total calories exceed 1.5x target

# The calorie dataset has no activity column (~4.3 average MET), so model output is
# scaled by selected activity MET. Set ADJUST_ACTIVITY = False to use raw model output.
ADJUST_ACTIVITY = True
MET_DATASET = 4.3

# Route starting point: President University (Jl. Ki Hajar Dewantara, Kota Jababeka, Cikarang)
CAMPUS = {
    "nama": "President University",
    "lat": -6.284607,
    "lon": 107.170794,
}

CAMPUS_THRESHOLD_KM = 0.3  # warn if a GPX route starts more than 300 m from campus

# ---------- 2. FILE PATHS ----------
FOLDER = os.path.dirname(os.path.abspath(__file__))
ROUTE_PATH = os.path.join(FOLDER, "data", "rute.csv")
MODEL_PATH = os.path.join(FOLDER, "model", "kalori_model.pkl")

# ---------- 3. LOAD CALORIE MODEL (if trained) ----------
MODEL = None
if os.path.exists(MODEL_PATH):
    import joblib
    MODEL = joblib.load(MODEL_PATH)


def mode_name():
    # text shown on the result page
    if MODEL is not None and ADJUST_ACTIVITY:
        return "Calorie model + activity adjustment (MET)"
    if MODEL is not None:
        return "Calorie model (trained from dataset)"
    return "MET formula (model not trained yet)"


def read_gpx(route_id):
    # read data/jalur/<id>.gpx and return list of [lat, lon] points
    path = os.path.join(FOLDER, "data", "jalur", f"{route_id}.gpx")
    if not os.path.exists(path):
        return []
    points = []
    for elem in ET.parse(path).iter():
        if elem.tag.endswith("trkpt") or elem.tag.endswith("rtept"):
            points.append([float(elem.get("lat")), float(elem.get("lon"))])
    return points


def calc_distance(points):
    # total distance across points in km using the Haversine formula
    total = 0.0
    for (lat1, lon1), (lat2, lon2) in zip(points, points[1:]):
        p1, p2 = math.radians(lat1), math.radians(lat2)
        h = (
            math.sin((p2 - p1) / 2) ** 2
            + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
        )
        total += 2 * 6371 * math.asin(math.sqrt(h))
    return total


def orient_from_campus(path):
    # ensure path starts near campus; reverse if the end point is closer to campus
    if len(path) < 2:
        return path, None
    campus_pt = [CAMPUS["lat"], CAMPUS["lon"]]
    start_dist = calc_distance([campus_pt, path[0]])
    end_dist = calc_distance([campus_pt, path[-1]])
    if end_dist < start_dist:
        path = path[::-1]
        start_dist = end_dist
    return path, start_dist  # distance in km from campus to start point


def read_main_path():
    # read data/jalur/jalur_utama.gpx shared by round-trip routes without individual GPX files
    path = os.path.join(FOLDER, "data", "jalur", "jalur_utama.gpx")
    if not os.path.exists(path):
        return [], None
    points = []
    for elem in ET.parse(path).iter():
        if elem.tag.endswith("trkpt") or elem.tag.endswith("rtept"):
            points.append([float(elem.get("lat")), float(elem.get("lon"))])
    return orient_from_campus(points)


def slice_path(path, distance_km):
    # slice path at distance_km from start, interpolating the final point between GPX nodes
    result = [path[0]]
    remaining = distance_km
    for a, b in zip(path, path[1:]):
        segment = calc_distance([a, b])
        if segment >= remaining:
            if segment > 0:
                ratio = remaining / segment
                result.append([a[0] + (b[0] - a[0]) * ratio, a[1] + (b[1] - a[1]) * ratio])
            return result
        result.append(b)
        remaining -= segment
    return result  # main path shorter than requested route distance


def read_rows():
    # read data/rute.xlsx (preferred) or data/rute.csv as a list of dicts
    xlsx = os.path.join(FOLDER, "data", "rute.xlsx")
    if os.path.exists(xlsx):
        from openpyxl import load_workbook
        sheet_rows = list(load_workbook(xlsx, data_only=True)["Rute"].iter_rows(values_only=True))
        headers = [str(h).strip() for h in sheet_rows[0]]
        rows = []
        for row_vals in sheet_rows[1:]:
            row_dict = {h: ("" if v is None else str(v).strip()) for h, v in zip(headers, row_vals)}
            if row_dict.get("id") and row_dict.get("nama_rute"):
                rows.append(row_dict)
        return rows
    with open(ROUTE_PATH, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_routes():
    # load route definitions and compute one-way and total distances
    routes = []
    main_path, main_start_dist = read_main_path()
    main_length = calc_distance(main_path) if main_path else 0
    for row in read_rows():
        path = read_gpx(int(float(row["id"])))
        path, start_dist = orient_from_campus(path)
        if row["jarak_diukur_km"].strip():
            distance = float(row["jarak_diukur_km"])  # manual one-way or route distance
        elif path:
            distance = calc_distance(path)  # computed from GPX track
        else:
            continue  # skip routes without distance or GPX data

        total_distance = distance * 2 if row["tipe"] == "Bolak-balik" else distance

        warning = ""
        if not path and main_path and row["tipe"] == "Bolak-balik":
            path = slice_path(main_path, distance)
            start_dist = main_start_dist
            if main_length < distance * 0.97:
                warning = (
                    f"Main path is only {main_length:.2f} km, shorter than this route "
                    f"({distance:.2f} km)."
                )
        end_point = path[-1] if path and row["tipe"] == "Bolak-balik" else None
        routes.append({
            "id": int(float(row["id"])),
            "nama": row["nama_rute"],
            "tipe": row["tipe"],
            "jarak_diukur": distance,
            "jarak_total": total_distance,
            "aktivitas": [a.strip() for a in row["aktivitas"].replace(",", ";").split(";")],
            "catatan": row["catatan"],
            "jalur": path,
            "jarak_awal_kampus": start_dist,
            "titik_akhir": end_point,
            "peringatan_jalur": warning,
        })
    return routes


def read_profile(data):
    # parse and validate user profile inputs from form or query params
    try:
        profile = {
            "berat": float(data.get("berat", "")),
            "tinggi": float(data.get("tinggi", "")),
            "umur": float(data.get("umur", "")),
            "target": float(data.get("target", "")),
        }
    except ValueError:
        return None, "Please enter valid numbers in all fields."

    profile["aktivitas"] = data.get("aktivitas", "")
    profile["gender"] = data.get("gender", "")
    if profile["aktivitas"] not in MET:
        return None, "Please select an activity."
    if profile["gender"] not in ("male", "female"):
        return None, "Please select a gender."

    labels = {
        "berat": "Weight",
        "tinggi": "Height",
        "umur": "Age",
        "target": "Calorie target",
    }
    bounds = {
        "berat": (30, 200),
        "tinggi": (120, 220),
        "umur": (10, 90),
        "target": (20, 2000),
    }
    for field, (low, high) in bounds.items():
        if not low <= profile[field] <= high:
            return None, f"{labels[field]} must be between {low} and {high}."

    return profile, None


def calc_route(route, profile):
    # calculate duration, calories per lap, repeat count, and total calories
    speed = SPEED[profile["aktivitas"]]
    duration_hr = route["jarak_total"] / speed
    duration_min = duration_hr * 60

    calories_met = MET[profile["aktivitas"]] * profile["berat"] * duration_hr

    if MODEL is not None:
        features = pd.DataFrame([{
            "Gender": 1 if profile["gender"] == "male" else 0,
            "Age": profile["umur"],
            "Height": profile["tinggi"],
            "Weight": profile["berat"],
            "Duration": duration_min,
        }])
        calories = float(MODEL.predict(features)[0])
        if ADJUST_ACTIVITY:
            calories = calories * MET[profile["aktivitas"]] / MET_DATASET
    else:
        calories = calories_met

    calories = max(calories, 0)
    if calories == 0:
        return None

    repeats = math.ceil(profile["target"] / calories)
    item = dict(route)
    item.update({
        "durasi_menit": duration_min,
        "kalori_putaran": calories,
        "kalori_met": calories_met,
        "ulang": repeats,
        "total_kalori": repeats * calories,
        "layak": repeats <= MAX_REPEAT,
    })
    return item
def build_maps_url(route):
    path = route.get("jalur") or []
    if not path:
        return None
    start_lat, start_lon = path[0]
    end_point = route.get("titik_akhir")
    if end_point and len(end_point) == 2:
        end_lat, end_lon = end_point
        if (start_lat, start_lon) != (end_lat, end_lon):
            return (
                f"https://www.google.com/maps/dir/?api=1"
                f"&origin={start_lat},{start_lon}"
                f"&destination={end_lat},{end_lon}"
                f"&travelmode=walking"
            )
    return f"https://www.google.com/maps/search/?api=1&query={start_lat},{start_lon}"

# ---------- 4. ROUTES ----------
@app.route("/")
def index():
    return render_template("index.html", form={}, error=None)


@app.route("/rekomendasi", methods=["GET", "POST"])
def rekomendasi():
    if request.method == "GET":
        return redirect(url_for("index"))
    
    profile, error = read_profile(request.form)
    if error:
        return render_template("index.html", form=request.form, error=error)

    results = []
    max_allowed_calories = profile["target"] * MAX_CALORIE_RATIO
    for route in read_routes():
        if profile["aktivitas"] not in route["aktivitas"]:
            continue
        calculated = calc_route(route, profile)
        if calculated and calculated["total_kalori"] <= max_allowed_calories:
            results.append(calculated)

    # sort feasible routes first, then smallest calorie surplus, then fewest repeats
    results.sort(key=lambda h: (not h["layak"], h["total_kalori"] - profile["target"], h["ulang"]))
        for item in results:
        item["maps_url"] = build_maps_url(item)

    return render_template(
        "hasil.html",
        daftar=results,
        profil=profile,
        mode=mode_name(),
        maks_ulang=MAX_REPEAT,
    )


@app.route("/rute/<int:rute_id>")
def detail(rute_id):
    profile, error = read_profile(request.args)
    if error:
        return redirect(url_for("index"))
    for route in read_routes():
        if route["id"] == rute_id:
            calculated = calc_route(route, profile)
            if calculated is None:
                abort(404)
            return render_template(
                "detail.html",
                r=calculated,
                profil=profile,
                mode=mode_name(),
                kecepatan=SPEED[profile["aktivitas"]],
                met=MET[profile["aktivitas"]],
                maks_ulang=MAX_REPEAT,
                kampus=CAMPUS,
                ambang=CAMPUS_THRESHOLD_KM,
            )
    abort(404)


if __name__ == "__main__":
    app.run(debug=True)
