import csv
import io
import math
import sqlite3
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path
import streamlit as st

st.set_page_config(
    page_title="GBP Field Tracker",
    page_icon="📚",
    layout="centered",
    initial_sidebar_state="collapsed",
)

DB_FILE = "gbp_field_tracker.db"
SCHOOLS_SEED_CSV = Path("existing_schools_master.csv")
ORDERS_SEED_CSV = Path("existing_orders_loss.csv")
PRODUCTS_SEED_CSV = Path("existing_products.csv")
SAMPLING_SEED_CSV = Path("existing_sampling_history.csv")
VALID_DISTRICTS = ("Kozhikode", "Wayanad", "Malappuram")


def inject_app_css():
    css = (
        "<style>"
        "#MainMenu, footer {visibility: hidden;}"
        ".block-container {padding-top: 1.1rem; padding-bottom: 2.5rem; max-width: 780px;}"
        ".gbp-hero {"
        "  background: linear-gradient(135deg, #0F275C 0%, #1E3A8A 62%, #0F766E 100%);"
        "  color: #FFFFFF; padding: 1.25rem 1.35rem; border-radius: 18px;"
        "  margin-bottom: 0.9rem; box-shadow: 0 10px 26px rgba(15, 39, 92, 0.18);"
        "}"
        ".gbp-hero-sub {font-size: 0.78rem; letter-spacing: 0.04em; text-transform: uppercase; opacity: 0.85; margin-bottom: 0.25rem;}"
        ".gbp-hero-title {font-size: 1.45rem; font-weight: 700; line-height: 1.25; margin: 0;}"
        ".gbp-hero-meta {font-size: 0.86rem; opacity: 0.9; margin-top: 0.45rem;}"
        ".gbp-card {"
        "  background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 16px;"
        "  padding: 0.95rem 1.05rem; margin-bottom: 0.7rem;"
        "  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);"
        "}"
        ".gbp-kpi-grid {display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.65rem; margin-bottom: 0.85rem;}"
        ".gbp-kpi {"
        "  background: #FFFFFF; border: 1px solid #E2E8F0; border-top: 3px solid #1E3A8A;"
        "  border-radius: 14px; padding: 0.8rem 0.95rem;"
        "  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);"
        "}"
        ".gbp-kpi-teal {border-top-color: #0F766E;}"
        ".gbp-kpi-amber {border-top-color: #B45309;}"
        ".gbp-kpi-rose {border-top-color: #BE123C;}"
        ".gbp-kpi-label {font-size: 0.72rem; font-weight: 600; color: #64748B; text-transform: uppercase; letter-spacing: 0.04em;}"
        ".gbp-kpi-val {font-size: 1.32rem; font-weight: 700; color: #0F172A; margin-top: 0.15rem;}"
        ".gbp-kpi-note {font-size: 0.74rem; color: #64748B; margin-top: 0.1rem;}"
        ".gbp-sec-title {font-size: 0.98rem; font-weight: 700; color: #0F172A; margin: 0.95rem 0 0.45rem 0;}"
        ".gbp-avatar {"
        "  width: 58px; height: 58px; border-radius: 50%;"
        "  background: linear-gradient(135deg, #1E3A8A, #0F766E);"
        "  color: #FFFFFF; font-size: 1.35rem; font-weight: 700;"
        "  display: flex; align-items: center; justify-content: center;"
        "  flex-shrink: 0;"
        "}"
        ".gbp-profile-head {display: flex; align-items: center; gap: 0.95rem;}"
        ".gbp-profile-name {font-size: 1.2rem; font-weight: 700; color: #0F172A; margin: 0;}"
        ".gbp-profile-role {font-size: 0.85rem; color: #475569; margin-top: 0.12rem;}"
        ".gbp-badge {"
        "  display: inline-block; background: #EFF6FF; color: #1E3A8A;"
        "  border: 1px solid #BFDBFE; border-radius: 999px;"
        "  padding: 0.15rem 0.6rem; font-size: 0.72rem; font-weight: 600; margin-top: 0.35rem;"
        "}"
        "div.stButton > button {"
        "  border-radius: 12px; font-weight: 600; border: 1px solid #CBD5E1;"
        "  padding: 0.48rem 0.6rem; transition: all 0.15s ease;"
        "}"
        "div.stButton > button[kind='primary'] {"
        "  background: #1E3A8A; border-color: #1E3A8A; color: #FFFFFF;"
        "}"
        "div[data-testid='stMetric'] {"
        "  background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 14px;"
        "  padding: 0.65rem 0.8rem; box-shadow: 0 1px 6px rgba(15, 23, 42, 0.03);"
        "}"
        ".gbp-footer-note {text-align: center; font-size: 0.74rem; color: #94A3B8; margin-top: 1.5rem;}"
        "</style>"
    )
    st.markdown(css, unsafe_allow_html=True)


def get_connection():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_connection() as conn:
        conn.executescript(
            "CREATE TABLE IF NOT EXISTS schools ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "name TEXT NOT NULL, area TEXT NOT NULL, district TEXT NOT NULL, "
            "board TEXT DEFAULT 'CBSE', contact TEXT DEFAULT '', UNIQUE(name, district));"
            "CREATE TABLE IF NOT EXISTS products ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "category TEXT DEFAULT '', series TEXT DEFAULT '', "
            "title TEXT NOT NULL UNIQUE, price_inr REAL NOT NULL DEFAULT 0, "
            "price_note TEXT DEFAULT '');"
            "CREATE TABLE IF NOT EXISTS specimen_inventory ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "title TEXT NOT NULL UNIQUE, class_range TEXT DEFAULT '', "
            "total_received INTEGER NOT NULL DEFAULT 0, total_issued INTEGER NOT NULL DEFAULT 0);"
            "CREATE TABLE IF NOT EXISTS visits_and_sampling ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "visit_date TEXT NOT NULL, school_id INTEGER NOT NULL, purpose TEXT NOT NULL, "
            "specimen_title TEXT DEFAULT '', qty_given INTEGER NOT NULL DEFAULT 0, "
            "sampling_status TEXT NOT NULL DEFAULT 'Pending', followup_date TEXT DEFAULT '', "
            "remarks TEXT DEFAULT '', FOREIGN KEY (school_id) REFERENCES schools(id));"
            "CREATE TABLE IF NOT EXISTS orders_and_loss ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "record_date TEXT NOT NULL, school_id INTEGER NOT NULL, "
            "outcome TEXT NOT NULL CHECK(outcome IN ('Order Taken', 'Lost')), "
            "title_subject TEXT DEFAULT '', value_inr REAL NOT NULL DEFAULT 0, "
            "notes TEXT DEFAULT '', FOREIGN KEY (school_id) REFERENCES schools(id));"
            "CREATE TABLE IF NOT EXISTS sampling_history ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "sample_date_iso TEXT NOT NULL, sample_date_display TEXT DEFAULT '', "
            "lead_title TEXT DEFAULT '', customer TEXT NOT NULL, product TEXT NOT NULL, "
            "price_version TEXT DEFAULT '', qty INTEGER NOT NULL DEFAULT 0, "
            "price_inr REAL NOT NULL DEFAULT 0, cost_inr REAL NOT NULL DEFAULT 0, "
            "remark TEXT DEFAULT '', employee TEXT DEFAULT '', bu TEXT DEFAULT '', "
            "UNIQUE(sample_date_iso, lead_title, customer, product, price_version, qty, price_inr, cost_inr, remark));"
            "CREATE TABLE IF NOT EXISTS tour_plans ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "plan_date TEXT NOT NULL, district TEXT NOT NULL, area TEXT NOT NULL, "
            "school_name TEXT DEFAULT '', objective TEXT DEFAULT '', "
            "status TEXT NOT NULL DEFAULT 'Planned', notes TEXT DEFAULT '');"
            "CREATE TABLE IF NOT EXISTS adoption_reports ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "report_date TEXT NOT NULL, academic_year TEXT DEFAULT '2027-28', "
            "school_id INTEGER NOT NULL, title TEXT NOT NULL, "
            "classes TEXT DEFAULT '', student_strength INTEGER NOT NULL DEFAULT 0, "
            "status TEXT NOT NULL DEFAULT 'Committed', notes TEXT DEFAULT '', "
            "FOREIGN KEY (school_id) REFERENCES schools(id));"
            "CREATE TABLE IF NOT EXISTS sample_requests ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "request_date TEXT NOT NULL, school_id INTEGER NOT NULL, "
            "item_title TEXT NOT NULL, class_range TEXT DEFAULT '', "
            "requested_qty INTEGER NOT NULL DEFAULT 1, given_qty INTEGER NOT NULL DEFAULT 0, "
            "status TEXT NOT NULL DEFAULT 'Pending', due_date TEXT DEFAULT '', "
            "notes TEXT DEFAULT '', FOREIGN KEY (school_id) REFERENCES schools(id));"
            "CREATE TABLE IF NOT EXISTS route_km_proofs ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "trip_date TEXT NOT NULL, source_name TEXT DEFAULT 'GPX', "
            "route_label TEXT DEFAULT '', actual_km REAL NOT NULL DEFAULT 0, "
            "crm_gps_km REAL NOT NULL DEFAULT 0, gap_km REAL NOT NULL DEFAULT 0, "
            "rate_per_km REAL NOT NULL DEFAULT 0, gap_amount_inr REAL NOT NULL DEFAULT 0, "
            "track_points INTEGER NOT NULL DEFAULT 0, duration_min REAL NOT NULL DEFAULT 0, "
            "notes TEXT DEFAULT '');"
            "CREATE TABLE IF NOT EXISTS school_intel ("
            "school_key TEXT PRIMARY KEY, "
            "school_name TEXT NOT NULL, "
            "existing_titles TEXT DEFAULT '', "
            "competitors TEXT DEFAULT '', "
            "new_samples_planned TEXT DEFAULT '', "
            "next_followup_date TEXT DEFAULT '', "
            "expected_order_date TEXT DEFAULT '', "
            "target_status TEXT DEFAULT 'Warm', "
            "target_value_inr REAL NOT NULL DEFAULT 0, "
            "discount_pct REAL NOT NULL DEFAULT 0, "
            "payment_status TEXT DEFAULT 'N/A', "
            "payment_balance_inr REAL NOT NULL DEFAULT 0, "
            "payment_notes TEXT DEFAULT '', "
            "notes TEXT DEFAULT '', "
            "updated_at TEXT DEFAULT '');"
        )
        existing_cols = {r['name'] for r in conn.execute('PRAGMA table_info(school_intel)').fetchall()}
        for col_name, col_def in [
            ('discount_pct', 'REAL NOT NULL DEFAULT 0'),
            ('payment_status', "TEXT DEFAULT 'N/A'"),
            ('payment_balance_inr', 'REAL NOT NULL DEFAULT 0'),
            ('payment_notes', "TEXT DEFAULT ''"),
        ]:
            if col_name not in existing_cols:
                conn.execute(f'ALTER TABLE school_intel ADD COLUMN {col_name} {col_def}')


def seed_existing_data():
    with get_connection() as conn:
        school_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM schools").fetchone()["cnt"]
        if school_cnt == 0 and SCHOOLS_SEED_CSV.exists():
            with SCHOOLS_SEED_CSV.open("r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    s_name = (row.get("School Name") or "").strip()
                    s_area = (row.get("Area") or "Main").strip()
                    s_dist = (row.get("District") or "").strip()
                    s_board = (row.get("Board") or "CBSE").strip()
                    s_contact = (row.get("Contact") or "").strip()
                    if s_name and s_dist:
                        conn.execute(
                            "INSERT OR IGNORE INTO schools (name, area, district, board, contact) VALUES (?, ?, ?, ?, ?)",
                            (s_name, s_area, s_dist, s_board, s_contact),
                        )

        order_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM orders_and_loss").fetchone()["cnt"]
        if order_cnt == 0 and ORDERS_SEED_CSV.exists():
            with ORDERS_SEED_CSV.open("r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    s_name = (row.get("School Name") or "").strip()
                    s_dist = (row.get("District") or "").strip()
                    r_date = (row.get("Record Date") or "2026-03-31").strip()
                    outcome = (row.get("Outcome") or "Order Taken").strip()
                    title_subj = (row.get("Title / Subject") or "").strip()
                    val_str = (row.get("Value (INR)") or "0").strip().replace(",", "")
                    notes = (row.get("Notes") or "").strip()
                    if not s_name or not s_dist:
                        continue
                    match = conn.execute(
                        "SELECT id FROM schools WHERE LOWER(name) = LOWER(?) AND LOWER(district) = LOWER(?)",
                        (s_name, s_dist),
                    ).fetchone()
                    if match:
                        conn.execute(
                            "INSERT INTO orders_and_loss (record_date, school_id, outcome, title_subject, value_inr, notes) VALUES (?, ?, ?, ?, ?, ?)",
                            (r_date, match["id"], outcome, title_subj, float(val_str or 0), notes),
                        )

        prod_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM products").fetchone()["cnt"]
        if prod_cnt == 0 and PRODUCTS_SEED_CSV.exists():
            with PRODUCTS_SEED_CSV.open("r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    cat = (row.get("Category") or "").strip()
                    series = (row.get("Series") or "").strip()
                    title = (row.get("Title") or "").strip()
                    price_str = (row.get("Price (INR)") or "0").strip().replace(",", "")
                    note = (row.get("Price Note") or "").strip()
                    if title:
                        try:
                            price_val = float(price_str or 0)
                        except ValueError:
                            price_val = 0.0
                        conn.execute(
                            "INSERT OR IGNORE INTO products (category, series, title, price_inr, price_note) VALUES (?, ?, ?, ?, ?)",
                            (cat, series, title, price_val, note),
                        )

        samp_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM sampling_history").fetchone()["cnt"]
        if samp_cnt == 0 and SAMPLING_SEED_CSV.exists():
            with SAMPLING_SEED_CSV.open("r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    d_iso = (row.get("Date (Y/m/d)") or "").strip()
                    d_disp = (row.get("Date") or "").strip()
                    lead_t = (row.get("Lead Title") or "").strip()
                    cust = (row.get("Customer") or "").strip()
                    prod = (row.get("Product") or "").strip()
                    p_ver = (row.get("Price Version") or "").strip()
                    q_str = (row.get("Qty") or "0").strip().replace(",", "")
                    pr_str = (row.get("Price") or "0").strip().replace(",", "")
                    c_str = (row.get("Cost") or "0").strip().replace(",", "")
                    rem = (row.get("Remark") or "").strip()
                    emp = (row.get("Employee") or "").strip()
                    bu = (row.get("BU") or "").strip()
                    if d_iso and cust and prod:
                        try:
                            q_val = int(float(q_str or 0))
                        except ValueError:
                            q_val = 0
                        try:
                            pr_val = float(pr_str or 0)
                        except ValueError:
                            pr_val = 0.0
                        try:
                            c_val = float(c_str or 0)
                        except ValueError:
                            c_val = 0.0
                        conn.execute(
                            "INSERT OR IGNORE INTO sampling_history "
                            "(sample_date_iso, sample_date_display, lead_title, customer, product, price_version, qty, price_inr, cost_inr, remark, employee, bu) "
                            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (d_iso, d_disp, lead_t, cust, prod, p_ver, q_val, pr_val, c_val, rem, emp, bu),
                        )

        tp_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM tour_plans").fetchone()["cnt"]
        if tp_cnt == 0:
            seed_reopening_week_tour_plan(conn)


REOPENING_WEEK_TOUR_PLAN = [
    ('2026-12-28', 'Malappuram', 'Nilambur - Pookkottumpadam', 'Mary Matha Public School, Pookkottumpadam', 'Follow-up', 'Last: Oct 29 (60d) | Pending Aptitude sample + ICSE follow-up'),
    ('2026-12-28', 'Malappuram', 'Nilambur - Pookkottumpadam', 'Good Hope English School, Nilambur', 'Sampling', 'Last: Oct 29 (60d) | Deliver promised KG semester book'),
    ('2026-12-28', 'Malappuram', 'Nilambur - Pookkottumpadam', 'Peevees Model School, Nilambur', 'Sampling', 'Last: Dec 10 (18d) | Deliver Maths Success sample (changes by Jan 10)'),
    ('2026-12-28', 'Malappuram', 'Nilambur - Pookkottumpadam', 'Good Shepherd English School, Munda', 'Follow-up', 'Last: Dec 10 (18d) | ICSE sampling follow-up'),
    ('2026-12-28', 'Malappuram', 'Nilambur - Pookkottumpadam', 'Fathimagiri English School, Nilambur', 'Follow-up', 'Last: Dec 10 (18d) | Sampling follow-up'),
    ('2026-12-28', 'Malappuram', 'Nilambur - Pookkottumpadam', 'Carmelgiri English School, Chungathara', 'Follow-up', 'Last: Dec 10 (18d) | Sampling follow-up'),
    ('2026-12-29', 'Malappuram', 'Chelembra - Thenhipalam - Kooriyad', 'Bhavans Chelembra', 'Follow-up', 'Last: Oct 22 (67d) | Promotion follow-up'),
    ('2026-12-29', 'Kozhikode', 'Chelembra - Thenhipalam - Kooriyad', 'Crescent School, Chaliyam', 'Follow-up', 'Last: Nov 27 (31d) | Promotion follow-up'),
    ('2026-12-29', 'Malappuram', 'Chelembra - Thenhipalam - Kooriyad', 'St. Pauls School, Kohinoor', 'Follow-up', 'Last: Nov 27 (31d) | Promotion follow-up'),
    ('2026-12-29', 'Malappuram', 'Chelembra - Thenhipalam - Kooriyad', 'MEMS Thenhipalam', 'Follow-up', 'Last: Nov 27 (31d) | Promotion follow-up'),
    ('2026-12-29', 'Malappuram', 'Chelembra - Thenhipalam - Kooriyad', 'Gems School, Kooriyad', 'Follow-up', 'Last: Nov 27 (31d) | Promotion follow-up'),
    ('2026-12-29', 'Malappuram', 'Chelembra - Thenhipalam - Kooriyad', 'Garden Valley School, Kuttipala', 'Follow-up', 'Last: Nov 27 (31d) | Promotion follow-up'),
    ('2026-12-30', 'Kozhikode', 'Feroke - Mankavu - Olavanna - Nellikode', 'Al Farook Residential School, Feroke', 'Follow-up', 'Last: Nov 26 (32d) | Promotion follow-up'),
    ('2026-12-30', 'Malappuram', 'Feroke - Mankavu - Olavanna - Nellikode', 'Adwaitha Mission, Puthukode', 'Follow-up', 'Last: Nov 26 (32d) | Promotion follow-up'),
    ('2026-12-30', 'Kozhikode', 'Feroke - Mankavu - Olavanna - Nellikode', 'Prestige Public School, Mankavu', 'Follow-up', 'Last: Nov 26 (32d) | Promotion follow-up'),
    ('2026-12-30', 'Kozhikode', 'Feroke - Mankavu - Olavanna - Nellikode', 'Sapphire Central School, Olavanna', 'Follow-up', 'Last: Nov 26 (32d) | Promotion follow-up'),
    ('2026-12-30', 'Kozhikode', 'Feroke - Mankavu - Olavanna - Nellikode', 'Apex International School, Odumbra', 'Follow-up', 'Last: Oct 27 (62d) | Promotion follow-up'),
    ('2026-12-30', 'Kozhikode', 'Feroke - Mankavu - Olavanna - Nellikode', 'Image English School, Nellikode', 'Follow-up', 'Last: Nov 26 (32d) | Promotion follow-up'),
    ('2026-12-31', 'Kozhikode', 'Perambra - Chembanoda - Vattoly - Kuttiyadi', 'Olive Public School, Perambra', 'Order Collection', 'Last: Dec 1 (27d) | Follow-up / payment check'),
    ('2026-12-31', 'Kozhikode', 'Perambra - Chembanoda - Vattoly - Kuttiyadi', 'St. Meeras, Perambra', 'Follow-up', 'Last: Dec 1 (27d) | Follow-up'),
    ('2026-12-31', 'Kozhikode', 'Perambra - Chembanoda - Vattoly - Kuttiyadi', 'Logos International School, Perambra', 'Follow-up', 'Last: Dec 1 (27d) | Follow-up'),
    ('2026-12-31', 'Kozhikode', 'Perambra - Chembanoda - Vattoly - Kuttiyadi', "Raymond's School, Chembanoda", 'Follow-up', 'Last: Dec 1 (27d) | Follow-up'),
    ('2026-12-31', 'Kozhikode', 'Perambra - Chembanoda - Vattoly - Kuttiyadi', 'Hi Tech, Vattoly', 'Follow-up', 'Last: Dec 1 (27d) | Follow-up'),
    ('2026-12-31', 'Kozhikode', 'Perambra - Chembanoda - Vattoly - Kuttiyadi', 'KET, Kuttiyadi', 'Follow-up', 'Last: Dec 1 (27d) | Follow-up'),
    ('2027-01-02', 'Kozhikode', 'Chelavoor - Kuttikkattoor - Mavoor - Mukkam', 'Little Flower, Chelavoor', 'Follow-up', 'Last: Dec 7 (26d) | Connect principal / computer teacher'),
    ('2027-01-02', 'Kozhikode', 'Chelavoor - Kuttikkattoor - Mavoor - Mukkam', 'Beeline, Kuttikkattoor', 'Follow-up', 'Last: Dec 7 (26d) | Sampling follow-up'),
    ('2027-01-02', 'Kozhikode', 'Chelavoor - Kuttikkattoor - Mavoor - Mukkam', 'KPC Sree Narayana, Chethukadavu', 'Follow-up', 'Last: Dec 7 (26d) | Sampling follow-up'),
    ('2027-01-02', 'Kozhikode', 'Chelavoor - Kuttikkattoor - Mavoor - Mukkam', 'Mahlara, Mavoor', 'Follow-up', 'Last: Dec 7 (26d) | Sampling follow-up'),
    ('2027-01-02', 'Kozhikode', 'Chelavoor - Kuttikkattoor - Mavoor - Mukkam', 'Green Valley, Nellikkaparambu', 'Order Collection', 'Last: Dec 2 (31d) | Payment / follow-up'),
    ('2027-01-02', 'Kozhikode', 'Chelavoor - Kuttikkattoor - Mavoor - Mukkam', 'Pallotti Hill Public School, Agasthyamuzhi', 'Adoption Check', 'Last: Nov 24 (39d) | Dec last / Jan finalisation'),
]


def seed_reopening_week_tour_plan(conn=None):
    inserted = 0
    own_conn = conn is None
    db = get_connection() if own_conn else conn
    try:
        for p_date, p_dist, p_area, p_school, p_obj, p_notes in REOPENING_WEEK_TOUR_PLAN:
            exists = db.execute(
                'SELECT 1 FROM tour_plans WHERE plan_date = ? AND LOWER(school_name) = LOWER(?)',
                (p_date, p_school),
            ).fetchone()
            if not exists:
                db.execute(
                    "INSERT INTO tour_plans (plan_date, district, area, school_name, objective, status, notes) VALUES (?, ?, ?, ?, ?, 'Planned', ?)",
                    (p_date, p_dist, p_area, p_school, p_obj, p_notes),
                )
                inserted += 1
        if own_conn:
            db.commit()
    finally:
        if own_conn:
            db.close()
    return inserted


def haversine_km(lat1, lon1, lat2, lon2):
    radius = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * radius * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def parse_gpx_bytes(raw_bytes):
    root = ET.fromstring(raw_bytes)
    points = []
    times = []
    for elem in root.iter():
        tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if tag in ("trkpt", "rtept"):
            lat_s = elem.attrib.get("lat")
            lon_s = elem.attrib.get("lon")
            if lat_s is None or lon_s is None:
                continue
            try:
                lat_v = float(lat_s)
                lon_v = float(lon_s)
            except ValueError:
                continue
            points.append((lat_v, lon_v))
            for child in elem:
                ctag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
                if ctag == "time" and child.text:
                    t_txt = child.text.strip().replace("Z", "+00:00")
                    try:
                        times.append(datetime.fromisoformat(t_txt))
                    except ValueError:
                        pass
    total_km = 0.0
    for i in range(1, len(points)):
        total_km += haversine_km(points[i - 1][0], points[i - 1][1], points[i][0], points[i][1])
    duration_min = 0.0
    trip_date_str = ""
    if times:
        times.sort()
        trip_date_str = times[0].strftime("%Y-%m-%d")
        duration_min = max(0.0, (times[-1] - times[0]).total_seconds() / 60.0)
    return {
        "points": points,
        "point_count": len(points),
        "total_km": total_km,
        "duration_min": duration_min,
        "trip_date": trip_date_str,
    }


def rows_to_csv_bytes(headers, rows):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for r in rows:
        writer.writerow([r[h] for h in headers])
    return output.getvalue().encode("utf-8-sig")


def format_product_label(row):
    note = f" [{row['price_note']}]" if row["price_note"] else ""
    return f"{row['title']} — ₹{row['price_inr']:,.0f}{note}"


def load_categories(conn):
    rows = conn.execute(
        "SELECT DISTINCT category FROM products WHERE category != '' ORDER BY category"
    ).fetchall()
    return [r["category"] for r in rows]


def load_products(conn, category="All", search=""):
    query = "SELECT category, series, title, price_inr, price_note FROM products WHERE 1=1"
    params = []
    if category != "All":
        query += " AND category = ?"
        params.append(category)
    if search.strip():
        like = f"%{search.strip()}%"
        query += " AND (title LIKE ? OR series LIKE ?)"
        params.extend([like, like])
    query += " ORDER BY category, series, title"
    return conn.execute(query, params).fetchall()


def go_to(nav_page, sub_page=None):
    st.session_state["nav_page"] = nav_page
    if sub_page is not None:
        if nav_page == "Work":
            st.session_state["work_sub"] = sub_page
        elif nav_page == "Samples":
            st.session_state["samples_sub"] = sub_page
        elif nav_page == "Business":
            st.session_state["biz_sub"] = sub_page
    st.rerun()


def render_greeting():
    hr = datetime.now().hour
    if hr < 12:
        return "Good morning"
    if hr < 17:
        return "Good afternoon"
    return "Good evening"


GENERIC_SCHOOL_TOKENS = {
    'school', 'public', 'english', 'medium', 'em', 'cbse', 'icse', 'hss',
    'high', 'higher', 'secondary', 'sr', 'sec', 'the', 'and', 'international',
    'residential', 'model', 'central', 'academy', 'vidyalaya', 'vidya',
    'vidyapeeth', 'vidyashram', 'global', 'world', 'boarding', 'memorial',
    'national', 'primary', 'wing', 'duplicate', 'calicut', 'kozhikode',
    'wayanad', 'malappuram', 'main', 'st', 'mary', 'marys', 'joseph',
    'josephs', 'thomas', 'francis', 'ann', 'anns', 'anne', 'annes', 'paul',
    'pauls', 'patrick', 'patricks', 'mes', 'km', 'cmi', 'sabs', 'msmi',
}


def normalize_school_key(name):
    cleaned = []
    for ch in (name or '').lower():
        cleaned.append(ch if ch.isalnum() else ' ')
    return ' '.join(''.join(cleaned).split()).replace('shephered', 'shepherd')


PLACE_TOKENS = {
    'nilambur', 'mananthavady', 'bathery', 'sulthan', 'sultan', 'kalpetta',
    'mukkam', 'perambra', 'vadakara', 'vatakara', 'koyilandi', 'quilandy',
    'koduvally', 'balussery', 'balusseri', 'narikkuni', 'narikuni',
    'naduvannur', 'naduvannoor', 'chelavoor', 'chelavur', 'vellimadukunnu',
    'kuttikattur', 'kuttikkattoor', 'kunnamangalam', 'mankavu', 'olavanna',
    'mavoor', 'ramanattukara', 'pulikkal', 'kaithapoyil', 'thiruvambadi',
    'vellamunda', 'vaduvanchal', 'panamaram', 'meppadi', 'agasthyamuzhi',
    'nellikkaparambu', 'nellikkaparamba', 'pookkottumpadam', 'pookottumpadam',
    'pookkottum', 'pookottum', 'padam', 'munda', 'chungathara', 'edakkara',
    'cherukattoor', 'puthuppadi', 'puduppadi', 'perumanna', 'kooriyad',
    'thenhipalam', 'thenhippalam', 'chaliyam', 'feroke', 'kovoor', 'chevayur',
    'chevarambalam', 'kundayithode', 'moonalungal', 'kalanthode', 'palangad',
    'nellikode', 'odumbra', 'puthukode', 'kerala', 'india', 'road', 'rd',
    'payyoli', 'nandi', 'karippur', 'kondotty', 'vazhayur', 'chelembra',
    'tirur', 'kuttipala', 'kohinoor', 'chulliyode', 'moolankavu', 'poomala',
    'padinjarathara', 'kuppadi', 'kambalakkad', 'makkiyad', 'chembanoda',
    'vattoly', 'kuttiyadi', 'kutiyadi', 'chethukadavu', 'koomully', 'kannoor',
    'aanakampoyil', 'anakkampoil', 'maicavu', 'kattangal', 'korangad', 'golf',
    'link', 'kaaloor', 'paroppady', 'choroad', 'chorod', 'eranhimavu',
    'kavanur', 'tana', 'vellayil', 'west', 'hill', 'malikadavu', 'malikkadavu',
}


def school_brand_tokens(name):
    base = (name or '').split(',')[0]
    toks = [t for t in normalize_school_key(base).split() if len(t) >= 3 and t not in GENERIC_SCHOOL_TOKENS and t not in PLACE_TOKENS]
    return set(toks)


def school_brand_compact(name):
    base = (name or '').split(',')[0]
    toks = [t for t in normalize_school_key(base).split() if t not in GENERIC_SCHOOL_TOKENS and t not in PLACE_TOKENS and len(t) >= 2]
    return ''.join(toks)


def names_match_school(target_name, candidate_name):
    tc = school_brand_compact(target_name)
    cc = school_brand_compact(candidate_name)
    if tc and cc and len(tc) >= 4 and len(cc) >= 4:
        if tc == cc or (len(tc) >= 5 and tc in cc) or (len(cc) >= 5 and cc in tc):
            return True
    tb = school_brand_tokens(target_name)
    cb = school_brand_tokens(candidate_name)
    if not tb or not cb:
        return False
    overlap = tb.intersection(cb)
    if not overlap:
        return False
    if len(overlap) >= 2:
        return True
    tok = next(iter(overlap))
    return len(tok) >= 5 and (len(tb) == 1 or len(cb) == 1)


def build_school_dossier(conn, school_name):
    s_key = normalize_school_key(school_name)
    intel = conn.execute('SELECT * FROM school_intel WHERE school_key = ?', (s_key,)).fetchone()
    crm_rows = conn.execute(
        'SELECT sample_date_iso, customer, product, qty, cost_inr, remark FROM sampling_history ORDER BY sample_date_iso DESC'
    ).fetchall()
    crm_hits = [r for r in crm_rows if names_match_school(school_name, r['customer'])]
    crm_qty = sum((r['qty'] or 0) for r in crm_hits)
    crm_cost = sum((r['cost_inr'] or 0.0) for r in crm_hits)
    crm_last_date = crm_hits[0]['sample_date_iso'] if crm_hits else ''
    crm_remarks = []
    seen_rem = set()
    for r in crm_hits:
        rem = (r['remark'] or '').strip()
        if rem and rem not in seen_rem:
            seen_rem.add(rem)
            crm_remarks.append(rem)
    crm_products = []
    seen_prod = set()
    for r in crm_hits:
        prod = (r['product'] or '').strip()
        if prod and prod not in seen_prod:
            seen_prod.add(prod)
            crm_products.append(prod)
    visit_rows = conn.execute(
        'SELECT v.visit_date, s.name AS school_name, v.purpose, v.specimen_title, v.qty_given, v.sampling_status, v.followup_date, v.remarks '
        'FROM visits_and_sampling v JOIN schools s ON v.school_id = s.id ORDER BY v.visit_date DESC, v.id DESC'
    ).fetchall()
    visit_hits = [r for r in visit_rows if names_match_school(school_name, r['school_name'])]
    req_rows = conn.execute(
        'SELECT sr.request_date, s.name AS school_name, sr.item_title, sr.class_range, sr.requested_qty, sr.given_qty, sr.status, sr.due_date '
        'FROM sample_requests sr JOIN schools s ON sr.school_id = s.id WHERE sr.status != ? ORDER BY sr.request_date DESC',
        ('Given',),
    ).fetchall()
    req_hits = [r for r in req_rows if names_match_school(school_name, r['school_name'])]
    ord_rows = conn.execute(
        'SELECT o.record_date, s.name AS school_name, o.outcome, o.title_subject, o.value_inr, o.notes '
        'FROM orders_and_loss o JOIN schools s ON o.school_id = s.id ORDER BY o.record_date DESC'
    ).fetchall()
    ord_hits = [r for r in ord_rows if names_match_school(school_name, r['school_name'])]
    return {
        'school_key': s_key,
        'intel': intel,
        'crm_qty': crm_qty,
        'crm_cost': crm_cost,
        'crm_last_date': crm_last_date,
        'crm_remarks': crm_remarks[:3],
        'crm_products': crm_products[:10],
        'latest_visit': visit_hits[0] if visit_hits else None,
        'pending_requests': req_hits,
        'orders': ord_hits,
    }


def render_home():
    today_iso = datetime.now().strftime("%Y-%m-%d")
    today_nice = datetime.now().strftime("%A, %d %b %Y")
    in_30_iso = (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d")

    with get_connection() as conn:
        summary_rows = conn.execute(
            "SELECT s.district, "
            "COUNT(DISTINCT s.id) AS school_count, "
            "SUM(CASE WHEN o.outcome = 'Order Taken' THEN o.value_inr ELSE 0 END) AS order_val, "
            "SUM(CASE WHEN o.outcome = 'Lost' THEN o.value_inr ELSE 0 END) AS lost_val "
            "FROM schools s LEFT JOIN orders_and_loss o ON s.id = o.school_id "
            "GROUP BY s.district ORDER BY s.district"
        ).fetchall()
        samp_row = conn.execute(
            "SELECT COALESCE(SUM(qty), 0) AS qty, COALESCE(SUM(cost_inr), 0) AS cost FROM sampling_history"
        ).fetchone()
        fu30_cnt = conn.execute(
            "SELECT COUNT(*) AS cnt FROM visits_and_sampling WHERE followup_date >= ? AND followup_date <= ?",
            (today_iso, in_30_iso),
        ).fetchone()["cnt"]
        req_pending_cnt = conn.execute(
            "SELECT COUNT(*) AS cnt FROM sample_requests WHERE status != 'Given'"
        ).fetchone()["cnt"]
        tour_upcoming_cnt = conn.execute(
            "SELECT COUNT(*) AS cnt FROM tour_plans WHERE status = 'Planned' AND plan_date >= ?",
            (today_iso,),
        ).fetchone()["cnt"]
        adopt_str = conn.execute(
            "SELECT COALESCE(SUM(student_strength), 0) AS tot FROM adoption_reports WHERE status != 'Dropped'"
        ).fetchone()["tot"]
        today_tours = conn.execute(
            "SELECT area, school_name, objective, status FROM tour_plans WHERE plan_date = ? ORDER BY id",
            (today_iso,),
        ).fetchall()
        route_gap = conn.execute(
            "SELECT COALESCE(SUM(actual_km), 0) AS act, COALESCE(SUM(gap_km), 0) AS gap FROM route_km_proofs"
        ).fetchone()
        today_visits = conn.execute(
            "SELECT v.visit_date, s.district, s.area, s.name AS school_name, v.purpose, "
            "v.specimen_title, v.qty_given, v.sampling_status, v.followup_date, v.remarks "
            "FROM visits_and_sampling v JOIN schools s ON v.school_id = s.id "
            "WHERE v.visit_date = ? ORDER BY v.id DESC",
            (today_iso,),
        ).fetchall()

    total_orders = sum((r["order_val"] or 0.0) for r in summary_rows)
    total_lost = sum((r["lost_val"] or 0.0) for r in summary_rows)
    total_schools = sum((r["school_count"] or 0) for r in summary_rows)
    crm_qty = samp_row["qty"] or 0
    crm_cost = samp_row["cost"] or 0.0

    hero_html = (
        "<div class='gbp-hero'>"
        "<div class='gbp-hero-sub'>Goyal Brothers Prakashan • RHTG-GBP</div>"
        f"<div class='gbp-hero-title'>{render_greeting()}, Abhayanand</div>"
        f"<div class='gbp-hero-meta'>{today_nice} &nbsp;|&nbsp; Kozhikode • Wayanad • Malappuram</div>"
        "</div>"
    )
    st.markdown(hero_html, unsafe_allow_html=True)

    kpi_html = (
        "<div class='gbp-kpi-grid'>"
        f"<div class='gbp-kpi'><div class='gbp-kpi-label'>Total Orders</div><div class='gbp-kpi-val'>₹{total_orders:,.0f}</div><div class='gbp-kpi-note'>{total_schools} active schools</div></div>"
        f"<div class='gbp-kpi gbp-kpi-rose'><div class='gbp-kpi-label'>Business Lost</div><div class='gbp-kpi-val'>₹{total_lost:,.0f}</div><div class='gbp-kpi-note'>Track recovery in Business</div></div>"
        f"<div class='gbp-kpi gbp-kpi-teal'><div class='gbp-kpi-label'>CRM Samples Given</div><div class='gbp-kpi-val'>{crm_qty} copies</div><div class='gbp-kpi-note'>Value ₹{crm_cost:,.0f}</div></div>"
        f"<div class='gbp-kpi gbp-kpi-amber'><div class='gbp-kpi-label'>Pending Actions</div><div class='gbp-kpi-val'>{req_pending_cnt} Req • {fu30_cnt} FU</div><div class='gbp-kpi-note'>{tour_upcoming_cnt} tour plans • {adopt_str} strength</div></div>"
        "</div>"
    )
    st.markdown(kpi_html, unsafe_allow_html=True)

    st.markdown("<div class='gbp-sec-title'>Quick Actions</div>", unsafe_allow_html=True)
    qa1, qa2 = st.columns(2)
    if qa1.button("📝 Log Visit & Sampling", use_container_width=True):
        go_to("Work", "Log Visit")
    if qa2.button("🗺️ Plan Tour", use_container_width=True):
        go_to("Work", "Tour Plan")
    qa3, qa4 = st.columns(2)
    if qa3.button("📌 Sample Requests", use_container_width=True):
        go_to("Samples", "Requests (Req vs Given)")
    if qa4.button("🛣️ Route & KM Proof", use_container_width=True):
        go_to("Work", "Route & KM Proof")
    qa5, qa6 = st.columns(2)
    if qa5.button("📅 Next 30-Day Follow-ups", use_container_width=True):
        go_to("Work", "Follow-ups")
    if qa6.button("📚 Search Catalog (797)", use_container_width=True):
        go_to("Business", "Products Catalog")

    with get_connection() as conn:
        avail_dates = [r['plan_date'] for r in conn.execute('SELECT DISTINCT plan_date FROM tour_plans ORDER BY plan_date ASC').fetchall()]
    if avail_dates:
        st.markdown("<div class='gbp-sec-title'>Today's Plan & School Dossiers</div>", unsafe_allow_html=True)
        if today_iso in avail_dates:
            default_idx = avail_dates.index(today_iso)
        else:
            upcoming = [d for d in avail_dates if d >= today_iso]
            default_idx = avail_dates.index(upcoming[0]) if upcoming else len(avail_dates) - 1
        picked_date = st.selectbox(
            'Field Plan Date',
            avail_dates,
            index=default_idx,
            format_func=lambda d: datetime.strptime(d, '%Y-%m-%d').strftime('%a, %d %b %Y') + (' (Today)' if d == today_iso else ''),
            key='home_plan_date',
        )
        with get_connection() as conn:
            day_plans = conn.execute(
                'SELECT id, plan_date, district, area, school_name, objective, status, notes FROM tour_plans WHERE plan_date = ? ORDER BY id ASC',
                (picked_date,),
            ).fetchall()
            dossiers = [(t, build_school_dossier(conn, t['school_name'] or t['area'])) for t in day_plans]
        done_cnt = sum(1 for t, _ in dossiers if t['status'] == 'Completed')
        target_sum = sum((d['intel']['target_value_inr'] if d['intel'] else 0.0) for _, d in dossiers)
        route_name = day_plans[0]['area'] if day_plans else ''
        st.caption(f"Route: **{route_name}** &nbsp;|&nbsp; **{len(day_plans)} schools** &nbsp;|&nbsp; Done: **{done_cnt}/{len(day_plans)}** &nbsp;|&nbsp; Target: **₹{target_sum:,.0f}**")
        for idx, (t, ds) in enumerate(dossiers, 1):
            intel = ds['intel']
            t_status = intel['target_status'] if intel else 'Warm'
            st_icon = '✅' if t['status'] == 'Completed' else ('🔁' if t['status'] == 'Rescheduled' else '🎯')
            exp_title = f"{idx}. {st_icon} {t['school_name'] or t['area']} — {t['objective']} [{t['status']}]"
            with st.expander(exp_title, expanded=(idx == 1)):
                dc1, dc2 = st.columns(2)
                dc1.markdown(f"**District:** {t['district']}")
                dc2.markdown(f"**Target Stage:** {t_status}")
                if ds['latest_visit']:
                    lv = ds['latest_visit']
                    st.markdown(f"**Last Logged Visit ({lv['visit_date']}):** {lv['purpose']} — {lv['specimen_title'] or '-'} ({lv['qty_given']} copies)")
                    if lv['remarks']:
                        st.caption(f"Last Remark: {lv['remarks']}")
                if ds['crm_last_date']:
                    st.markdown(f"**CRM Sampling History:** Last **{ds['crm_last_date']}** | **{ds['crm_qty']} copies** (₹{ds['crm_cost']:,.0f})")
                    if ds['crm_remarks']:
                        for rm in ds['crm_remarks']:
                            st.caption(f"CRM Remark: {rm}")
                    if ds['crm_products']:
                        st.caption('Sampled Titles: ' + ', '.join(ds['crm_products'][:6]))
                elif not ds['latest_visit']:
                    st.caption('No prior CRM sampling matched yet — check remarks or add first visit details below.')
                if t['notes']:
                    st.info(f"Plan Focus: {t['notes']}")
                if ds['pending_requests']:
                    st.markdown('**Pending Sample Requests (Req vs Given):**')
                    for pr in ds['pending_requests']:
                        st.caption(f"- {pr['item_title']} ({pr['class_range'] or 'All'}): Req {pr['requested_qty']} | Given {pr['given_qty']} [{pr['status']}]")
                if ds['orders']:
                    ord_txt = ' | '.join([f"{o['outcome']}: ₹{(o['value_inr'] or 0):,.0f} ({o['record_date']})" for o in ds['orders'][:3]])
                    st.markdown(f"**Past Business:** {ord_txt}")
                nf_val = (intel['next_followup_date'] if intel and intel['next_followup_date'] else (ds['latest_visit']['followup_date'] if ds['latest_visit'] and ds['latest_visit']['followup_date'] else ''))
                eo_val = (intel['expected_order_date'] if intel else '')
                ex_val = (intel['existing_titles'] if intel else '')
                co_val = (intel['competitors'] if intel else '')
                ns_val = (intel['new_samples_planned'] if intel else '')
                tv_val = float(intel['target_value_inr']) if intel else 0.0
                disc_val = float(intel['discount_pct']) if intel and 'discount_pct' in intel.keys() and intel['discount_pct'] is not None else 0.0
                pay_st_val = (intel['payment_status'] if intel and 'payment_status' in intel.keys() and intel['payment_status'] else 'N/A')
                pay_bal_val = float(intel['payment_balance_inr']) if intel and 'payment_balance_inr' in intel.keys() and intel['payment_balance_inr'] is not None else 0.0
                pay_note_val = (intel['payment_notes'] if intel and 'payment_notes' in intel.keys() and intel['payment_notes'] else '')
                if nf_val or eo_val or ex_val or co_val:
                    st.markdown(f"**Next Follow-up:** {nf_val or '-'} &nbsp;|&nbsp; **Expected Order:** {eo_val or '-'}")
                    if ex_val or co_val:
                        st.markdown(f"**Existing Titles / Competitor:** {ex_val or '-'} ({co_val or 'Competitor not logged'})")
                if disc_val > 0 or pay_st_val != 'N/A' or pay_bal_val > 0:
                    bal_flag = f"₹{pay_bal_val:,.0f}" if pay_bal_val > 0 else '₹0'
                    st.markdown(f"**Discount Given:** {disc_val:g}% &nbsp;|&nbsp; **Payment:** {pay_st_val} &nbsp;|&nbsp; **Balance:** {bal_flag}")
                    if pay_note_val:
                        st.caption(f"Payment Note: {pay_note_val}")
                with st.form(f"intel_form_{t['id']}"):
                    st.caption('Update School Intel & Target Plan')
                    i_ex = st.text_input('Existing Titles Currently Used', value=ex_val, key=f"ix_{t['id']}")
                    i_co = st.text_input('Competitor Publisher(s)', value=co_val, key=f"ic_{t['id']}")
                    i_ns = st.text_input('New Samples Planned / Requested', value=ns_val, key=f"ins_{t['id']}")
                    ic1, ic2 = st.columns(2)
                    i_nf = ic1.text_input('Next Follow-up (YYYY-MM-DD)', value=nf_val, key=f"inf_{t['id']}")
                    i_eo = ic2.text_input('Expected Order Date', value=eo_val, key=f"ieo_{t['id']}")
                    ic3, ic4 = st.columns(2)
                    t_opts = ['Hot', 'Warm', 'Cold', 'Order Won', 'Lost']
                    t_idx = t_opts.index(t_status) if t_status in t_opts else 1
                    i_st = ic3.selectbox('Target Stage', t_opts, index=t_idx, key=f"ist_{t['id']}")
                    i_tv = ic4.number_input('Target Value (₹)', min_value=0.0, step=5000.0, value=tv_val, key=f"itv_{t['id']}")
                    st.caption('Existing Business & Payment Tracking')
                    pc1, pc2, pc3 = st.columns(3)
                    i_disc = pc1.number_input('Discount (%)', min_value=0.0, max_value=100.0, step=1.0, value=disc_val, key=f"idisc_{t['id']}")
                    p_opts = ['N/A', 'Pending', 'Partial', 'Paid']
                    p_idx = p_opts.index(pay_st_val) if pay_st_val in p_opts else 0
                    i_pst = pc2.selectbox('Payment Status', p_opts, index=p_idx, key=f"ipst_{t['id']}")
                    i_pbal = pc3.number_input('Balance (₹)', min_value=0.0, step=1000.0, value=pay_bal_val, key=f"ipbal_{t['id']}")
                    i_pnote = st.text_input('Payment / Discount Note (e.g. cheque date, bill ref)', value=pay_note_val, key=f"ipn_{t['id']}")
                    if st.form_submit_button('Save School Intel', use_container_width=True):
                        with get_connection() as conn:
                            conn.execute(
                                'INSERT INTO school_intel (school_key, school_name, existing_titles, competitors, new_samples_planned, next_followup_date, expected_order_date, target_status, target_value_inr, discount_pct, payment_status, payment_balance_inr, payment_notes, updated_at) '
                                'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) '
                                'ON CONFLICT(school_key) DO UPDATE SET school_name=excluded.school_name, existing_titles=excluded.existing_titles, competitors=excluded.competitors, new_samples_planned=excluded.new_samples_planned, next_followup_date=excluded.next_followup_date, expected_order_date=excluded.expected_order_date, target_status=excluded.target_status, target_value_inr=excluded.target_value_inr, discount_pct=excluded.discount_pct, payment_status=excluded.payment_status, payment_balance_inr=excluded.payment_balance_inr, payment_notes=excluded.payment_notes, updated_at=excluded.updated_at',
                                (ds['school_key'], t['school_name'] or t['area'], i_ex.strip(), i_co.strip(), i_ns.strip(), i_nf.strip(), i_eo.strip(), i_st, float(i_tv), float(i_disc), i_pst, float(i_pbal), i_pnote.strip(), datetime.now().strftime('%Y-%m-%d %H:%M')),
                            )
                        st.success('School intel saved!')
                        st.rerun()
                if t['status'] == 'Planned':
                    ab1, ab2 = st.columns(2)
                    if ab1.button('Mark Completed', key=f"h_done_{t['id']}", use_container_width=True):
                        with get_connection() as conn:
                            conn.execute("UPDATE tour_plans SET status = 'Completed' WHERE id = ?", (t['id'],))
                        st.rerun()
                    if ab2.button('Reschedule', key=f"h_res_{t['id']}", use_container_width=True):
                        with get_connection() as conn:
                            conn.execute("UPDATE tour_plans SET status = 'Rescheduled' WHERE id = ?", (t['id'],))
                        st.rerun()

    if route_gap["act"] > 0:
        st.markdown("<div class='gbp-sec-title'>Logged Travel Proof</div>", unsafe_allow_html=True)
        st.caption(f"Actual logged: **{route_gap['act']:.1f} km** | CRM gap recorded: **{route_gap['gap']:.1f} km**")

    st.markdown("<div class='gbp-sec-title'>District Performance</div>", unsafe_allow_html=True)
    if summary_rows:
        table_data = []
        for r in summary_rows:
            ov = r["order_val"] or 0.0
            lv = r["lost_val"] or 0.0
            tot = ov + lv
            ret = f"{(ov / tot * 100):.1f}%" if tot > 0 else "0.0%"
            table_data.append(
                {
                    "District": r["district"],
                    "Schools": r["school_count"],
                    "Orders (₹)": f"₹{ov:,.0f}",
                    "Lost (₹)": f"₹{lv:,.0f}",
                    "Retention": ret,
                }
            )
        st.table(table_data)
    else:
        st.info("Add schools and orders in Business tab to view district totals.")

    if today_visits:
        headers = [
            "visit_date", "district", "area", "school_name", "purpose",
            "specimen_title", "qty_given", "sampling_status", "followup_date", "remarks",
        ]
        st.download_button(
            label=f"⬇️ Download Today's Report ({today_iso}.csv)",
            data=rows_to_csv_bytes(headers, today_visits),
            file_name=f"SALES_DAILY_REPORT_{today_iso}.csv",
            mime="text/csv",
            use_container_width=True,
        )


def render_log_visit():
    st.subheader("Log School Visit & Specimen Sampling")
    filter_dist = st.selectbox("Filter District", ["All"] + list(VALID_DISTRICTS), key="lv_dist")
    spec_source = st.radio(
        "Choose Specimen From",
        ["Specimen Inventory", "GBP Products Catalog"],
        horizontal=True,
        key="lv_src",
    )
    with get_connection() as conn:
        if filter_dist == "All":
            schools = conn.execute(
                "SELECT id, name, area, district FROM schools ORDER BY district, area, name"
            ).fetchall()
        else:
            schools = conn.execute(
                "SELECT id, name, area, district FROM schools WHERE district = ? ORDER BY area, name",
                (filter_dist,),
            ).fetchall()
        inv_specimens = conn.execute("SELECT title FROM specimen_inventory ORDER BY title").fetchall()
        categories = load_categories(conn)
        if spec_source == "GBP Products Catalog":
            cat_filter = st.selectbox("Product Category", ["All"] + categories, key="visit_cat")
            cat_products = load_products(conn, category=cat_filter)
        else:
            cat_products = []

    if not schools:
        st.warning("No schools found yet. Add or import schools in the Business tab.")
        return

    school_labels = {f"{s['name']} — {s['area']} ({s['district']})": s["id"] for s in schools}
    if spec_source == "GBP Products Catalog":
        prod_map = {format_product_label(p): p["title"] for p in cat_products}
        specimen_options = ["(None)"] + list(prod_map.keys())
    else:
        prod_map = {sp["title"]: sp["title"] for sp in inv_specimens}
        specimen_options = ["(None)"] + [sp["title"] for sp in inv_specimens]

    with st.form("visit_form", clear_on_submit=True):
        selected_school = st.selectbox("School", list(school_labels.keys()))
        visit_date = st.date_input("Visit Date", value=datetime.now().date())
        purpose = st.selectbox(
            "Visit Purpose",
            ["Sampling", "Follow-up", "After-Sales Support", "Order Collection", "Distributor Visit"],
        )
        specimen_choice = st.selectbox("Specimen Title Given", specimen_options)
        qty_given = st.number_input("Specimen Copies Given", min_value=0, step=1, value=0)
        sampling_status = st.radio("Sampling Status", ["Pending", "Done"], horizontal=True)
        has_followup = st.checkbox("Schedule Next Follow-up?")
        followup_date = st.date_input("Follow-up Date", value=datetime.now().date())
        remarks = st.text_area("Remarks / Person Contacted")
        if st.form_submit_button("Save Visit", use_container_width=True, type="primary"):
            chosen_title = "" if specimen_choice == "(None)" else prod_map[specimen_choice]
            f_date_str = followup_date.strftime("%Y-%m-%d") if has_followup else ""
            with get_connection() as conn:
                conn.execute(
                    "INSERT INTO visits_and_sampling (visit_date, school_id, purpose, specimen_title, qty_given, sampling_status, followup_date, remarks) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        visit_date.strftime("%Y-%m-%d"),
                        school_labels[selected_school],
                        purpose,
                        chosen_title,
                        int(qty_given),
                        sampling_status,
                        f_date_str,
                        remarks.strip(),
                    ),
                )
                if chosen_title and qty_given > 0:
                    existing_inv = conn.execute(
                        "SELECT id FROM specimen_inventory WHERE title = ?",
                        (chosen_title,),
                    ).fetchone()
                    if existing_inv:
                        conn.execute(
                            "UPDATE specimen_inventory SET total_issued = total_issued + ? WHERE id = ?",
                            (int(qty_given), existing_inv["id"]),
                        )
            st.success("Visit saved and specimen stock updated!")


def render_followups():
    st.subheader("Area-Wise Work Plan & 30-Day Follow-ups")
    filter_mode = st.radio(
        "Filter View",
        ["Next 30 Days Follow-ups", "Pending Sampling", "By District", "Scheduled Follow-ups", "Browse All Schools"],
        horizontal=True,
        key="fu_filter_mode",
    )
    with get_connection() as conn:
        if filter_mode == "Next 30 Days Follow-ups":
            today_iso = datetime.now().strftime("%Y-%m-%d")
            in_30_iso = (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d")
            rows = conn.execute(
                "SELECT v.id, v.visit_date, s.district, s.area, s.name, v.purpose, v.specimen_title, v.sampling_status, v.followup_date, v.remarks "
                "FROM visits_and_sampling v JOIN schools s ON v.school_id = s.id "
                "WHERE v.followup_date >= ? AND v.followup_date <= ? ORDER BY v.followup_date ASC, s.district, s.area",
                (today_iso, in_30_iso),
            ).fetchall()
            st.caption(f"Follow-ups from **{today_iso}** to **{in_30_iso}** ({len(rows)} found)")
        elif filter_mode == "Pending Sampling":
            rows = conn.execute(
                "SELECT v.id, v.visit_date, s.district, s.area, s.name, v.purpose, v.specimen_title, v.sampling_status, v.followup_date, v.remarks "
                "FROM visits_and_sampling v JOIN schools s ON v.school_id = s.id "
                "WHERE v.sampling_status = 'Pending' ORDER BY s.district, s.area"
            ).fetchall()
        elif filter_mode == "By District":
            dist = st.selectbox("Select District", VALID_DISTRICTS, key="wp_dist")
            rows = conn.execute(
                "SELECT v.id, v.visit_date, s.district, s.area, s.name, v.purpose, v.specimen_title, v.sampling_status, v.followup_date, v.remarks "
                "FROM visits_and_sampling v JOIN schools s ON v.school_id = s.id "
                "WHERE s.district = ? ORDER BY s.area, v.visit_date DESC",
                (dist,),
            ).fetchall()
        elif filter_mode == "Scheduled Follow-ups":
            rows = conn.execute(
                "SELECT v.id, v.visit_date, s.district, s.area, s.name, v.purpose, v.specimen_title, v.sampling_status, v.followup_date, v.remarks "
                "FROM visits_and_sampling v JOIN schools s ON v.school_id = s.id "
                "WHERE v.followup_date != '' ORDER BY v.followup_date ASC"
            ).fetchall()
        else:
            rows = None
            b_dist = st.selectbox("District", VALID_DISTRICTS, key="browse_dist")
            b_search = st.text_input("Search School or Area", key="browse_search")
            school_rows = conn.execute(
                "SELECT name, area, board, contact FROM schools "
                "WHERE district = ? AND (name LIKE ? OR area LIKE ?) ORDER BY area, name",
                (b_dist, f"%{b_search}%", f"%{b_search}%"),
            ).fetchall()
            st.write(f"Showing **{len(school_rows)}** schools in {b_dist}:")
            if school_rows:
                st.table([{"School": r["name"], "Area": r["area"], "Board": r["board"], "Contact": r["contact"]} for r in school_rows])

    if filter_mode != "Browse All Schools":
        if not rows:
            st.info("No matching items found for this filter.")
        else:
            for r in rows:
                with st.container(border=True):
                    st.markdown(f"**{r['name']}** — {r['area']} ({r['district']})")
                    st.write(
                        f"Date: {r['visit_date']} | Purpose: {r['purpose']} | "
                        f"Sampling: **{r['sampling_status']}** | Follow-up: {r['followup_date'] or '—'}"
                    )
                    if r["specimen_title"]:
                        st.caption(f"Specimen: {r['specimen_title']}")
                    if r["remarks"]:
                        st.caption(f"Remarks: {r['remarks']}")
                    if r["sampling_status"] == "Pending":
                        if st.button("Mark Sampling Done", key=f"done_{r['id']}"):
                            with get_connection() as conn:
                                conn.execute("UPDATE visits_and_sampling SET sampling_status = 'Done' WHERE id = ?", (r["id"],))
                            st.rerun()


def build_company_week_export(conn, week_start_date):
    week_end_date = week_start_date + timedelta(days=5)
    ws_iso = week_start_date.strftime('%Y-%m-%d')
    we_iso = week_end_date.strftime('%Y-%m-%d')
    plans = conn.execute(
        'SELECT id, plan_date, district, area, school_name, objective, status, notes '
        'FROM tour_plans WHERE plan_date >= ? AND plan_date <= ? ORDER BY plan_date ASC, id ASC',
        (ws_iso, we_iso),
    ).fetchall()
    crm_all = conn.execute(
        'SELECT sample_date_iso, customer, remark, SUM(qty) AS qty '
        'FROM sampling_history GROUP BY sample_date_iso, customer, remark '
        'ORDER BY sample_date_iso DESC'
    ).fetchall()
    vis_all = conn.execute(
        'SELECT v.visit_date, s.name AS school_name, v.purpose, v.remarks '
        'FROM visits_and_sampling v JOIN schools s ON v.school_id = s.id '
        'ORDER BY v.visit_date DESC, v.id DESC'
    ).fetchall()
    headers = [
        'Date/Day',
        'Station',
        'Name of School/Bookseller/Teacher with full address/mobile no',
        'Purpose of Visit',
        'LAST VISIT-1 DATE',
        'Last Visit 1/Purpose/ Outcome/Productive/ Non Productive',
        'LAST VISIT-2 DATE',
        'Last Visit 2/Purpose/ Outcome/Productive/ Non Productive',
    ]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([f'TOUR PLAN OF ABHAYANAND K S (RHTG-GBP) - PERIOD FROM {week_start_date.strftime("%d/%m/%Y")} To {week_end_date.strftime("%d/%m/%Y")}'])
    writer.writerow(headers)
    msg_lines = [
        'Sir/Madam,',
        f'Please find my advance Tour Plan for {week_start_date.strftime("%d %b")} - {week_end_date.strftime("%d %b %Y")} (Mon-Sat):',
        '',
    ]
    last_dt_seen = None
    preview_rows = []
    for pl in plans:
        s_name = pl['school_name'] or pl['area']
        hist = []
        for v in vis_all:
            if names_match_school(s_name, v['school_name']):
                hist.append((v['visit_date'].replace('-', '/'), f"{v['purpose']} - {v['remarks'] or 'Logged'}".strip(' -')))
        for c in crm_all:
            if names_match_school(s_name, c['customer']):
                rm = (c['remark'] or 'Sampling').strip()
                hist.append((c['sample_date_iso'], f"Sampling ({c['qty']} copies) - {rm[:100]}"))
        # Deduplicate by date keeping richest note
        by_date = {}
        for dt_s, note_s in hist:
            if dt_s not in by_date or len(note_s) > len(by_date[dt_s]):
                by_date[dt_s] = note_s
        sorted_hist = sorted(by_date.items(), key=lambda x: x[0], reverse=True)
        lv1_d, lv1_n = sorted_hist[0] if len(sorted_hist) >= 1 else ('', '')
        lv2_d, lv2_n = sorted_hist[1] if len(sorted_hist) >= 2 else ('', '')
        try:
            dt_obj = datetime.strptime(pl['plan_date'], '%Y-%m-%d')
            dt_label = dt_obj.strftime('%d/%m/%Y (%a)')
        except ValueError:
            dt_label = pl['plan_date']
        dt_cell = dt_label if pl['plan_date'] != last_dt_seen else ''
        if pl['plan_date'] != last_dt_seen:
            last_dt_seen = pl['plan_date']
            msg_lines.append(f"*{dt_label} — {pl['area']}*")
        msg_lines.append(f"- {s_name} ({pl['objective']})")
        purpose_full = pl['objective'] + (f" | {pl['notes']}" if pl['notes'] else '')
        row_out = [dt_cell, pl['district'], s_name, purpose_full, lv1_d, lv1_n, lv2_d, lv2_n]
        writer.writerow(row_out)
        preview_rows.append({
            'Date': dt_label,
            'Station': pl['district'],
            'School': s_name,
            'Purpose': pl['objective'],
            'Last Visit 1': lv1_d,
        })
    msg_lines.append('')
    msg_lines.append('Regards, Abhayanand K S (RHTG-GBP)')
    csv_bytes = ('\ufeff' + buf.getvalue()).encode('utf-8')
    return csv_bytes, '\n'.join(msg_lines), preview_rows, len(plans)


def render_tour_plan():
    st.subheader("Tour Plan")
    tab_tp_new, tab_tp_view, tab_tp_send = st.tabs(["Create Tour Plan", "View Tour Plan", "Saturday Send Pack"])

    with tab_tp_new:
        with get_connection() as conn:
            tp_schools = conn.execute(
                "SELECT name, area, district FROM schools ORDER BY district, area, name"
            ).fetchall()
        school_opts = ["(Multiple / Area Visit)"] + [f"{s['name']} — {s['area']} ({s['district']})" for s in tp_schools]
        with st.form("tour_plan_form", clear_on_submit=True):
            plan_date = st.date_input("Plan Date", value=datetime.now().date())
            tp_dist = st.selectbox("District", VALID_DISTRICTS, key="tp_dist")
            tp_area = st.text_input("Area / Station (e.g. Nilambur, Vadakara, Mananthavady)")
            tp_school_pick = st.selectbox("School (Optional)", school_opts, key="tp_school_pick")
            tp_school_custom = st.text_input("Or Type School Name (Optional)")
            tp_obj = st.selectbox(
                "Objective",
                ["Sampling", "Follow-up", "Order Collection", "Adoption Check", "New School Visit", "After-Sales Support"],
            )
            tp_notes = st.text_area("Plan Notes / Target Series")
            if st.form_submit_button("Save Tour Plan", use_container_width=True, type="primary"):
                final_school = tp_school_custom.strip()
                if not final_school and tp_school_pick != "(Multiple / Area Visit)":
                    final_school = tp_school_pick.split(" — ")[0].strip()
                if not tp_area.strip():
                    st.error("Please enter Area / Station.")
                else:
                    with get_connection() as conn:
                        conn.execute(
                            "INSERT INTO tour_plans (plan_date, district, area, school_name, objective, status, notes) VALUES (?, ?, ?, ?, ?, 'Planned', ?)",
                            (plan_date.strftime("%Y-%m-%d"), tp_dist, tp_area.strip(), final_school, tp_obj, tp_notes.strip()),
                        )
                    st.success("Tour plan saved!")

    with tab_tp_view:
        if st.button("Load Reopening Week Plan (Dec 28 - Jan 2)", key="tp_load_reopen", use_container_width=True):
            added = seed_reopening_week_tour_plan()
            if added > 0:
                st.success(f"Loaded {added} planned school visits (Dec 28 - Jan 2).")
                st.rerun()
            else:
                st.info("Reopening week plan is already loaded.")
        st.caption("Note: Jan 1, 2027 (Fri) is New Year's Day — kept open for phone follow-ups & specimen sorting.")
        f1, f2 = st.columns(2)
        with f1:
            tp_status_f = st.selectbox("Status", ["All", "Planned", "Completed", "Rescheduled"], key="tp_st_f")
        with f2:
            tp_dist_f = st.selectbox("District", ["All"] + list(VALID_DISTRICTS), key="tp_dt_f")
        with get_connection() as conn:
            q = "SELECT id, plan_date, district, area, school_name, objective, status, notes FROM tour_plans WHERE 1=1"
            p = []
            if tp_status_f != "All":
                q += " AND status = ?"
                p.append(tp_status_f)
            if tp_dist_f != "All":
                q += " AND district = ?"
                p.append(tp_dist_f)
            q += " ORDER BY plan_date ASC, id ASC"
            tp_rows = conn.execute(q, p).fetchall()
        if not tp_rows:
            st.info("No tour plans found for this filter.")
        else:
            day_counts = {}
            for r in tp_rows:
                day_counts[r["plan_date"]] = day_counts.get(r["plan_date"], 0) + 1
            last_date = None
            for r in tp_rows:
                if r["plan_date"] != last_date:
                    last_date = r["plan_date"]
                    try:
                        day_lbl = datetime.strptime(last_date, "%Y-%m-%d").strftime("%a, %d %b %Y")
                    except ValueError:
                        day_lbl = last_date
                    st.markdown(f"#### {day_lbl} — {r['area']} ({day_counts[last_date]} schools)")
                with st.container(border=True):
                    st.markdown(f"**{r['school_name'] or 'Area Visit'}**")
                    st.write(f"{r['district']} | {r['objective']} | Status: **{r['status']}**")
                    if r["notes"]:
                        st.caption(r["notes"])
                    if r["status"] == "Planned":
                        bc1, bc2 = st.columns(2)
                        if bc1.button("Mark Completed", key=f"tp_done_{r['id']}", use_container_width=True):
                            with get_connection() as conn:
                                conn.execute("UPDATE tour_plans SET status = 'Completed' WHERE id = ?", (r["id"],))
                            st.rerun()
                        if bc2.button("Rescheduled", key=f"tp_resch_{r['id']}", use_container_width=True):
                            with get_connection() as conn:
                                conn.execute("UPDATE tour_plans SET status = 'Rescheduled' WHERE id = ?", (r["id"],))
                            st.rerun()
            tp_headers = ["plan_date", "district", "area", "school_name", "objective", "status", "notes"]
            st.download_button(
                label="⬇️ Download Tour Plan (.csv)",
                data=rows_to_csv_bytes(tp_headers, tp_rows),
                file_name="gbp_tour_plan.csv",
                mime="text/csv",
                use_container_width=True,
            )

    with tab_tp_send:
        st.markdown('**Saturday Advance Tour Plan Export (Mon-Sat)**')
        st.caption('Exports the exact 8-column company format with auto-filled Last Visit 1 & Last Visit 2 dates from CRM sampling & visit logs.')
        today_dt = datetime.now().date()
        days_to_mon = (7 - today_dt.weekday()) if today_dt.weekday() >= 5 else (0 if today_dt.weekday() == 0 else (7 - today_dt.weekday()))
        default_mon = today_dt + timedelta(days=days_to_mon)
        if default_mon < datetime(2026, 12, 28).date():
            default_mon = datetime(2026, 12, 28).date()
        week_mon = st.date_input('Week Starting (Monday)', value=default_mon, key='tp_send_mon')
        with get_connection() as conn:
            csv_bytes, wa_text, prev_rows, total_cnt = build_company_week_export(conn, week_mon)
        if total_cnt == 0:
            st.info('No planned visits in this Mon-Sat window. Add plans in Create Tour Plan or load the Reopening Week plan.')
        else:
            week_end = week_mon + timedelta(days=5)
            st.success(f"Ready to forward: **{total_cnt} planned visits** ({week_mon.strftime('%d %b')} - {week_end.strftime('%d %b %Y')})")
            st.download_button(
                label=f"⬇️ Download Company Tour Plan ({week_mon.strftime('%d%b')}_{week_end.strftime('%d%b')}.csv)",
                data=csv_bytes,
                file_name=f"Tour_Plan_{week_mon.strftime('%Y-%m-%d')}_to_{week_end.strftime('%Y-%m-%d')}.csv",
                mime='text/csv',
                use_container_width=True,
                type='primary',
            )
            st.markdown('**Copy-Paste Summary (WhatsApp / Email):**')
            st.code(wa_text, language=None)
            st.dataframe(prev_rows, use_container_width=True, hide_index=True)


def render_route_proof():
    st.subheader("Route & KM Proof")
    st.caption("Upload a .gpx file recorded in background (Geo Tracker, Strava, OsmAnd) or log Odometer / Google Maps KM to prove actual driving distance.")
    tab_rp_new, tab_rp_hist = st.tabs(["Upload GPX / Log Trip", "Proof History & Export"])

    with tab_rp_new:
        gpx_file = st.file_uploader("Upload .gpx Route File (Optional)", type=["gpx"], key="gpx_uploader")
        parsed_gpx = None
        if gpx_file is not None:
            try:
                parsed_gpx = parse_gpx_bytes(gpx_file.getvalue())
                if parsed_gpx["point_count"] < 2:
                    st.warning("GPX file loaded, but fewer than 2 track points were found.")
                    parsed_gpx = None
                else:
                    gc1, gc2, gc3 = st.columns(3)
                    gc1.metric("GPX Road KM", f"{parsed_gpx['total_km']:.2f}")
                    gc2.metric("Track Points", parsed_gpx["point_count"])
                    gc3.metric("Duration (min)", f"{parsed_gpx['duration_min']:.0f}")
                    pts = parsed_gpx["points"]
                    step = max(1, len(pts) // 1000)
                    sampled = pts[::step]
                    if pts[-1] != sampled[-1]:
                        sampled.append(pts[-1])
                    st.map({"lat": [p[0] for p in sampled], "lon": [p[1] for p in sampled]})
            except Exception:
                st.error("Could not parse this GPX file. Please check that it is a valid .gpx export.")
                parsed_gpx = None

        default_date = datetime.now().date()
        default_km = 0.0
        default_source = "Odometer / Maps"
        default_pts = 0
        default_dur = 0.0
        if parsed_gpx is not None:
            default_km = round(parsed_gpx["total_km"], 2)
            default_source = f"GPX ({gpx_file.name})"
            default_pts = parsed_gpx["point_count"]
            default_dur = round(parsed_gpx["duration_min"], 1)
            if parsed_gpx["trip_date"]:
                try:
                    default_date = datetime.strptime(parsed_gpx["trip_date"], "%Y-%m-%d").date()
                except ValueError:
                    pass

        with st.form("route_proof_form", clear_on_submit=True):
            rp_date = st.date_input("Trip Date", value=default_date)
            rp_label = st.text_input("Route / Area Label (e.g. Kunnamangalam - Mananthavady - Bathery - Meppadi)")
            rc1, rc2 = st.columns(2)
            actual_km = rc1.number_input("Actual Road / GPX / Odometer KM", min_value=0.0, step=1.0, value=float(default_km))
            crm_km = rc2.number_input("CRM GPS Recorded KM", min_value=0.0, step=1.0, value=0.0)
            rate_km = st.number_input("Rate per KM (₹, optional)", min_value=0.0, step=0.5, value=0.0)
            rp_notes = st.text_area("Notes / Stops Covered")
            if st.form_submit_button("Save Route Proof", use_container_width=True, type="primary"):
                gap_km = round(float(actual_km) - float(crm_km), 2)
                gap_amt = round(max(0.0, gap_km) * float(rate_km), 2)
                with get_connection() as conn:
                    conn.execute(
                        "INSERT INTO route_km_proofs "
                        "(trip_date, source_name, route_label, actual_km, crm_gps_km, gap_km, rate_per_km, gap_amount_inr, track_points, duration_min, notes) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            rp_date.strftime("%Y-%m-%d"),
                            default_source,
                            rp_label.strip(),
                            round(float(actual_km), 2),
                            round(float(crm_km), 2),
                            gap_km,
                            round(float(rate_km), 2),
                            gap_amt,
                            int(default_pts),
                            float(default_dur),
                            rp_notes.strip(),
                        ),
                    )
                if crm_km > 0:
                    pct = (gap_km / actual_km * 100.0) if actual_km > 0 else 0.0
                    st.success(f"Saved! Gap: {gap_km:.2f} km ({pct:.1f}% under-recorded by CRM)" + (f" — ₹{gap_amt:,.0f}" if gap_amt > 0 else ""))
                else:
                    st.success(f"Saved route proof of {actual_km:.2f} km!")

    with tab_rp_hist:
        with get_connection() as conn:
            rp_rows = conn.execute(
                "SELECT trip_date, source_name, route_label, actual_km, crm_gps_km, gap_km, rate_per_km, gap_amount_inr, track_points, duration_min, notes "
                "FROM route_km_proofs ORDER BY trip_date DESC, id DESC"
            ).fetchall()
        if not rp_rows:
            st.info("No route KM proofs saved yet.")
        else:
            sum_act = sum((r["actual_km"] or 0.0) for r in rp_rows)
            sum_crm = sum((r["crm_gps_km"] or 0.0) for r in rp_rows)
            sum_gap = sum((r["gap_km"] or 0.0) for r in rp_rows)
            sum_amt = sum((r["gap_amount_inr"] or 0.0) for r in rp_rows)
            pm1, pm2 = st.columns(2)
            pm1.metric("Total Actual KM", f"{sum_act:,.1f}")
            pm2.metric("Total CRM GPS KM", f"{sum_crm:,.1f}")
            pm3, pm4 = st.columns(2)
            pm3.metric("Total Gap KM", f"{sum_gap:,.1f}")
            pm4.metric("Est. Gap Value (₹)", f"₹{sum_amt:,.0f}")
            st.table(
                [
                    {
                        "Date": r["trip_date"],
                        "Route": r["route_label"] or "—",
                        "Actual KM": f"{r['actual_km']:.1f}",
                        "CRM KM": f"{r['crm_gps_km']:.1f}",
                        "Gap KM": f"{r['gap_km']:.1f}",
                        "Gap %": f"{(r['gap_km'] / r['actual_km'] * 100):.1f}%" if r["actual_km"] > 0 else "0.0%",
                    }
                    for r in rp_rows
                ]
            )
            rp_headers = [
                "trip_date", "source_name", "route_label", "actual_km", "crm_gps_km",
                "gap_km", "rate_per_km", "gap_amount_inr", "track_points", "duration_min", "notes",
            ]
            st.download_button(
                label="⬇️ Download Route KM Proof (.csv)",
                data=rows_to_csv_bytes(rp_headers, rp_rows),
                file_name="gbp_route_km_proof.csv",
                mime="text/csv",
                use_container_width=True,
            )


def render_sample_requests():
    st.subheader("Sample Item Requests (Requested vs Given)")
    tab_sr_new, tab_sr_view = st.tabs(["Log Request / Commitment", "View Requests & Give Status"])

    with tab_sr_new:
        with get_connection() as conn:
            sr_schools = conn.execute(
                "SELECT id, name, area, district FROM schools ORDER BY district, area, name"
            ).fetchall()
            categories = load_categories(conn)
            sr_cat = st.selectbox("Filter GBP Catalog Category (Optional)", ["All"] + categories, key="sr_cat")
            sr_prods = load_products(conn, category=sr_cat)
        if not sr_schools:
            st.warning("Add a school first in the Business tab.")
        else:
            sr_school_map = {f"{s['name']} — {s['area']} ({s['district']})": s["id"] for s in sr_schools}
            sr_prod_map = {format_product_label(p): p["title"] for p in sr_prods}
            sr_pick = st.selectbox("Quick-Pick GBP Title (Optional)", ["(Type manually below)"] + list(sr_prod_map.keys()), key="sr_pick")
            sr_default_title = sr_prod_map[sr_pick] if sr_pick != "(Type manually below)" else ""

            with st.form("sample_req_form", clear_on_submit=True):
                sel_school = st.selectbox("School", list(sr_school_map.keys()), key="sr_school")
                req_date = st.date_input("Request / Commitment Date", value=datetime.now().date())
                item_title = st.text_input("Requested Book / Series Title", value=sr_default_title)
                class_range = st.text_input("Class Range (e.g. 6-8 or 1-8)")
                qc1, qc2 = st.columns(2)
                requested_qty = qc1.number_input("Qty Requested / Committed", min_value=1, step=1, value=1)
                given_qty = qc2.number_input("Qty Already Given", min_value=0, step=1, value=0)
                has_due = st.checkbox("Set Committed Delivery Date?")
                due_date = st.date_input("Committed Due Date", value=datetime.now().date())
                req_notes = st.text_area("Remarks / Person Requested")
                if st.form_submit_button("Save Sample Request", use_container_width=True, type="primary"):
                    clean_item = item_title.strip()
                    if not clean_item:
                        st.error("Please enter the requested book/series title.")
                    else:
                        g_qty = int(given_qty)
                        r_qty = int(requested_qty)
                        if g_qty >= r_qty:
                            st_val = "Given"
                        elif g_qty > 0:
                            st_val = "Partial"
                        else:
                            st_val = "Pending"
                        due_str = due_date.strftime("%Y-%m-%d") if has_due else ""
                        with get_connection() as conn:
                            conn.execute(
                                "INSERT INTO sample_requests (request_date, school_id, item_title, class_range, requested_qty, given_qty, status, due_date, notes) "
                                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                (req_date.strftime("%Y-%m-%d"), sr_school_map[sel_school], clean_item, class_range.strip(), r_qty, g_qty, st_val, due_str, req_notes.strip()),
                            )
                        st.success(f"Saved request for '{clean_item}' ({st_val}).")

    with tab_sr_view:
        sf1, sf2 = st.columns(2)
        with sf1:
            sr_status_f = st.selectbox("Status", ["All", "Pending", "Partial", "Given"], key="sr_st_f")
        with sf2:
            sr_dist_f = st.selectbox("District", ["All"] + list(VALID_DISTRICTS), key="sr_dt_f")
        with get_connection() as conn:
            q = (
                "SELECT r.id, r.request_date, s.district, s.area, s.name AS school_name, "
                "r.item_title, r.class_range, r.requested_qty, r.given_qty, r.status, r.due_date, r.notes "
                "FROM sample_requests r JOIN schools s ON r.school_id = s.id WHERE 1=1"
            )
            p = []
            if sr_status_f != "All":
                q += " AND r.status = ?"
                p.append(sr_status_f)
            if sr_dist_f != "All":
                q += " AND s.district = ?"
                p.append(sr_dist_f)
            q += " ORDER BY CASE WHEN r.status = 'Given' THEN 1 ELSE 0 END, r.due_date ASC, r.request_date DESC"
            sr_rows = conn.execute(q, p).fetchall()

        tot_req = sum((r["requested_qty"] or 0) for r in sr_rows)
        tot_giv = sum((r["given_qty"] or 0) for r in sr_rows)
        tot_bal = max(0, tot_req - tot_giv)
        rc1, rc2, rc3 = st.columns(3)
        rc1.metric("Requested", tot_req)
        rc2.metric("Given", tot_giv)
        rc3.metric("Pending", tot_bal)

        if not sr_rows:
            st.info("No sample item requests logged yet.")
        else:
            st.table(
                [
                    {
                        "School": r["school_name"],
                        "Item": r["item_title"] + (f" ({r['class_range']})" if r["class_range"] else ""),
                        "Requested": r["requested_qty"],
                        "Given": r["given_qty"],
                        "Status": r["status"],
                        "Due": r["due_date"] or "—",
                    }
                    for r in sr_rows
                ]
            )
            pending_items = [r for r in sr_rows if r["status"] != "Given"]
            if pending_items:
                st.subheader("Update Given Quantity")
                for r in pending_items:
                    with st.container(border=True):
                        st.markdown(f"**{r['school_name']}** ({r['district']}) — {r['item_title']}")
                        st.write(f"Requested: **{r['requested_qty']}** | Given: **{r['given_qty']}** | Remaining: **{max(0, r['requested_qty'] - r['given_qty'])}** | Status: **{r['status']}**")
                        if r["notes"]:
                            st.caption(f"Notes: {r['notes']}")
                        uc1, uc2, uc3 = st.columns([2, 1, 1])
                        new_g = uc1.number_input(
                            "Total Given Qty",
                            min_value=0,
                            max_value=int(r["requested_qty"]),
                            value=int(r["given_qty"]),
                            step=1,
                            key=f"sr_gval_{r['id']}",
                        )
                        if uc2.button("Save Given", key=f"sr_save_{r['id']}", use_container_width=True):
                            new_st = "Given" if new_g >= r["requested_qty"] else ("Partial" if new_g > 0 else "Pending")
                            with get_connection() as conn:
                                conn.execute(
                                    "UPDATE sample_requests SET given_qty = ?, status = ? WHERE id = ?",
                                    (int(new_g), new_st, r["id"]),
                                )
                            st.rerun()
                        if uc3.button("Mark All", key=f"sr_all_{r['id']}", use_container_width=True):
                            with get_connection() as conn:
                                conn.execute(
                                    "UPDATE sample_requests SET given_qty = requested_qty, status = 'Given' WHERE id = ?",
                                    (r["id"],),
                                )
                            st.rerun()
            sr_headers = [
                "request_date", "district", "area", "school_name", "item_title",
                "class_range", "requested_qty", "given_qty", "status", "due_date", "notes",
            ]
            st.download_button(
                label="⬇️ Download Sample Requests (.csv)",
                data=rows_to_csv_bytes(sr_headers, sr_rows),
                file_name="gbp_sample_requests.csv",
                mime="text/csv",
                use_container_width=True,
            )


def render_sampling_history():
    st.subheader("CRM Submitted Specimen Sampling")
    with get_connection() as conn:
        lead_rows = conn.execute(
            "SELECT DISTINCT lead_title FROM sampling_history WHERE lead_title != '' ORDER BY lead_title DESC"
        ).fetchall()
        cust_rows = conn.execute(
            "SELECT DISTINCT customer FROM sampling_history ORDER BY customer"
        ).fetchall()
        lead_pick = st.selectbox("Lead Title / Academic Year", ["All"] + [r["lead_title"] for r in lead_rows], key="samp_lead")
        cust_pick = st.selectbox("School / Customer", ["All"] + [r["customer"] for r in cust_rows], key="samp_cust")
        samp_search = st.text_input("Search Product, School, or Remark", key="samp_search")

        query = (
            "SELECT sample_date_iso, sample_date_display, lead_title, customer, product, "
            "price_version, qty, price_inr, cost_inr, remark, employee, bu "
            "FROM sampling_history WHERE 1=1"
        )
        params = []
        if lead_pick != "All":
            query += " AND lead_title = ?"
            params.append(lead_pick)
        if cust_pick != "All":
            query += " AND customer = ?"
            params.append(cust_pick)
        if samp_search.strip():
            like = f"%{samp_search.strip()}%"
            query += " AND (product LIKE ? OR customer LIKE ? OR remark LIKE ?)"
            params.extend([like, like, like])
        query += " ORDER BY sample_date_iso DESC, customer, product"
        samp_rows = conn.execute(query, params).fetchall()

    total_entries = len(samp_rows)
    total_copies = sum((r["qty"] or 0) for r in samp_rows)
    total_cost = sum((r["cost_inr"] or 0.0) for r in samp_rows)
    unique_schools = len(set(r["customer"] for r in samp_rows))

    m1, m2 = st.columns(2)
    m1.metric("Entries", total_entries)
    m2.metric("Copies Submitted", total_copies)
    m3, m4 = st.columns(2)
    m3.metric("Specimen Value (₹)", f"₹{total_cost:,.0f}")
    m4.metric("Schools Covered", unique_schools)

    if not samp_rows:
        st.info("No sampling records found. Make sure existing_sampling_history.csv is uploaded to GitHub.")
    else:
        tab_summary, tab_entries = st.tabs(["School-Wise Summary", "All Sample Entries"])
        with tab_summary:
            school_agg = {}
            for r in samp_rows:
                c = r["customer"]
                if c not in school_agg:
                    school_agg[c] = {
                        "School": c,
                        "Latest Date": r["sample_date_display"] or r["sample_date_iso"],
                        "Copies": 0,
                        "Value_num": 0.0,
                    }
                school_agg[c]["Copies"] += int(r["qty"] or 0)
                school_agg[c]["Value_num"] += float(r["cost_inr"] or 0.0)
            summary_list = sorted(school_agg.values(), key=lambda x: x["Value_num"], reverse=True)
            st.table(
                [
                    {
                        "School": x["School"],
                        "Latest Date": x["Latest Date"],
                        "Copies": x["Copies"],
                        "Value (₹)": f"₹{x['Value_num']:,.0f}",
                    }
                    for x in summary_list
                ]
            )
        with tab_entries:
            st.table(
                [
                    {
                        "Date": r["sample_date_display"] or r["sample_date_iso"],
                        "School": r["customer"],
                        "Product": r["product"],
                        "Qty": r["qty"],
                        "Cost (₹)": f"₹{r['cost_inr']:,.0f}",
                        "Lead Title": r["lead_title"],
                    }
                    for r in samp_rows
                ]
            )
            dl_headers = [
                "sample_date_iso", "sample_date_display", "lead_title", "customer",
                "product", "price_version", "qty", "price_inr", "cost_inr", "remark", "employee", "bu",
            ]
            st.download_button(
                label="⬇️ Download Filtered Sampling History (.csv)",
                data=rows_to_csv_bytes(dl_headers, samp_rows),
                file_name="gbp_filtered_sampling_history.csv",
                mime="text/csv",
                use_container_width=True,
            )


def render_inventory():
    st.subheader("Specimen Inventory")
    input_mode = st.radio(
        "Title Input Mode",
        ["Pick from GBP Catalog", "Type Custom Title"],
        horizontal=True,
        key="inv_mode",
    )
    with get_connection() as conn:
        categories = load_categories(conn)
        if input_mode == "Pick from GBP Catalog":
            cat_filter = st.selectbox("Category", ["All"] + categories, key="inv_cat")
            prod_rows = load_products(conn, category=cat_filter)
        else:
            prod_rows = []

    with st.form("specimen_form", clear_on_submit=True):
        if input_mode == "Pick from GBP Catalog" and prod_rows:
            prod_map = {format_product_label(p): p["title"] for p in prod_rows}
            selected_prod = st.selectbox("Select GBP Product", list(prod_map.keys()))
            title_val = prod_map[selected_prod]
        else:
            title_val = st.text_input("Book / Series Title (e.g. Know Your Aptitude)")
        class_range = st.text_input("Class Range (e.g. 1-8)")
        qty = st.number_input("Quantity Received", min_value=1, step=1, value=10)
        if st.form_submit_button("Save Specimen Stock", use_container_width=True, type="primary"):
            clean_title = title_val.strip()
            if not clean_title:
                st.error("Please enter a book title.")
            else:
                with get_connection() as conn:
                    existing = conn.execute("SELECT id FROM specimen_inventory WHERE title = ?", (clean_title,)).fetchone()
                    if existing:
                        conn.execute(
                            "UPDATE specimen_inventory SET total_received = total_received + ? WHERE id = ?",
                            (int(qty), existing["id"]),
                        )
                    else:
                        conn.execute(
                            "INSERT INTO specimen_inventory (title, class_range, total_received) VALUES (?, ?, ?)",
                            (clean_title, class_range.strip(), int(qty)),
                        )
                st.success(f"Updated stock for '{clean_title}'.")

    st.subheader("Current Stock")
    with get_connection() as conn:
        inv_rows = conn.execute(
            "SELECT title, class_range, total_received, total_issued FROM specimen_inventory ORDER BY title"
        ).fetchall()
    if inv_rows:
        st.table(
            [
                {
                    "Title": r["title"],
                    "Class": r["class_range"],
                    "Received": r["total_received"],
                    "Issued": r["total_issued"],
                    "Remaining": r["total_received"] - r["total_issued"],
                }
                for r in inv_rows
            ]
        )
    else:
        st.info("No specimen titles added yet.")


def render_orders_schools():
    st.subheader("Orders, Loss & Schools")
    tab_order, tab_history, tab_school, tab_csv = st.tabs(
        ["Record Order / Loss", "All Orders & Loss", "Add School", "Import CSV"]
    )

    with tab_order:
        with get_connection() as conn:
            schools = conn.execute(
                "SELECT id, name, area, district FROM schools ORDER BY district, area, name"
            ).fetchall()
            categories = load_categories(conn)
            order_cat = st.selectbox("Filter Product Category (optional)", ["All"] + categories, key="order_cat")
            order_prods = load_products(conn, category=order_cat)
        if not schools:
            st.warning("Add a school first in the 'Add School' or 'Import CSV' tab.")
        else:
            school_labels = {f"{s['name']} — {s['area']} ({s['district']})": s["id"] for s in schools}
            prod_lookup = {format_product_label(p): p for p in order_prods}
            picked_label = st.selectbox(
                "Quick-Pick GBP Title (shows MRP)",
                ["(Type manually below)"] + list(prod_lookup.keys()),
                key="order_prod_pick",
            )
            default_title = ""
            default_mrp = 0.0
            if picked_label != "(Type manually below)":
                picked_row = prod_lookup[picked_label]
                default_title = picked_row["title"]
                default_mrp = float(picked_row["price_inr"] or 0.0)
                st.caption(f"Catalog MRP: ₹{default_mrp:,.2f}" + (f" ({picked_row['price_note']})" if picked_row["price_note"] else ""))

            with st.form("order_form", clear_on_submit=True):
                selected_school = st.selectbox("School", list(school_labels.keys()))
                record_date = st.date_input("Date", value=datetime.now().date())
                outcome = st.radio("Outcome", ["Order Taken", "Lost"], horizontal=True)
                title_subject = st.text_input("Book / Subject Title", value=default_title)
                value_inr = st.number_input("Value (₹)", min_value=0.0, step=500.0, value=default_mrp)
                notes = st.text_input("Notes (Distributor / Reason)")
                if st.form_submit_button("Save Entry", use_container_width=True, type="primary"):
                    with get_connection() as conn:
                        conn.execute(
                            "INSERT INTO orders_and_loss (record_date, school_id, outcome, title_subject, value_inr, notes) VALUES (?, ?, ?, ?, ?, ?)",
                            (
                                record_date.strftime("%Y-%m-%d"),
                                school_labels[selected_school],
                                outcome,
                                title_subject.strip(),
                                float(value_inr),
                                notes.strip(),
                            ),
                        )
                    st.success(f"Saved {outcome} of ₹{value_inr:,.0f}.")

    with tab_history:
        with get_connection() as conn:
            hist = conn.execute(
                "SELECT o.record_date, s.district, s.name, o.outcome, o.value_inr, o.notes "
                "FROM orders_and_loss o JOIN schools s ON o.school_id = s.id "
                "ORDER BY o.outcome ASC, o.value_inr DESC"
            ).fetchall()
        if hist:
            st.table(
                [
                    {
                        "Date": r["record_date"],
                        "District": r["district"],
                        "School": r["name"],
                        "Outcome": r["outcome"],
                        "Value (₹)": f"₹{r['value_inr']:,.0f}",
                        "Notes": r["notes"],
                    }
                    for r in hist
                ]
            )
        else:
            st.info("No order or loss records yet.")

    with tab_school:
        with st.form("add_school_form", clear_on_submit=True):
            name = st.text_input("School Name")
            area = st.text_input("Area / Station (e.g. Koyilandy, Bathery)")
            district = st.selectbox("District", VALID_DISTRICTS)
            board = st.selectbox("Board", ["CBSE", "ICSE", "State"])
            contact = st.text_input("Contact / Phone")
            if st.form_submit_button("Add School", use_container_width=True, type="primary"):
                if not name.strip() or not area.strip():
                    st.error("School Name and Area are required.")
                else:
                    with get_connection() as conn:
                        conn.execute(
                            "INSERT OR IGNORE INTO schools (name, area, district, board, contact) VALUES (?, ?, ?, ?, ?)",
                            (name.strip(), area.strip(), district, board, contact.strip()),
                        )
                    st.success(f"Added {name.strip()} ({district}).")

    with tab_csv:
        st.write("Upload a CSV with columns: `School Name, Area, District, Board, Contact`")
        uploaded = st.file_uploader("Choose CSV file", type=["csv"])
        if uploaded is not None:
            text_stream = io.StringIO(uploaded.getvalue().decode("utf-8-sig"))
            reader = csv.DictReader(text_stream)
            count = 0
            with get_connection() as conn:
                for row in reader:
                    s_name = (row.get("School Name") or "").strip()
                    s_area = (row.get("Area") or "").strip()
                    s_dist = (row.get("District") or "").strip()
                    s_board = (row.get("Board") or "CBSE").strip()
                    s_contact = (row.get("Contact") or "").strip()
                    if s_name and s_dist:
                        conn.execute(
                            "INSERT OR IGNORE INTO schools (name, area, district, board, contact) VALUES (?, ?, ?, ?, ?)",
                            (s_name, s_area, s_dist, s_board, s_contact),
                        )
                        count += 1
            st.success(f"Imported {count} rows!")


def render_adoption():
    st.subheader("Adoption Report")
    tab_ad_new, tab_ad_view = st.tabs(["Create Adoption Report", "View Adoption Reports"])

    with tab_ad_new:
        with get_connection() as conn:
            ad_schools = conn.execute(
                "SELECT id, name, area, district FROM schools ORDER BY district, area, name"
            ).fetchall()
            categories = load_categories(conn)
            ad_cat = st.selectbox("Filter GBP Catalog Category (Optional)", ["All"] + categories, key="ad_cat")
            ad_prods = load_products(conn, category=ad_cat)
        if not ad_schools:
            st.warning("Add a school first in the Business tab.")
        else:
            ad_school_map = {f"{s['name']} — {s['area']} ({s['district']})": s["id"] for s in ad_schools}
            ad_prod_map = {format_product_label(p): p["title"] for p in ad_prods}
            ad_pick = st.selectbox("Quick-Pick GBP Title (Optional)", ["(Type manually below)"] + list(ad_prod_map.keys()), key="ad_pick")
            ad_default_title = ad_prod_map[ad_pick] if ad_pick != "(Type manually below)" else ""

            with st.form("adoption_form", clear_on_submit=True):
                sel_ad_school = st.selectbox("School", list(ad_school_map.keys()), key="ad_school")
                ad_date = st.date_input("Report Date", value=datetime.now().date())
                ad_year = st.selectbox("Academic Year", ["2027-28", "2026-27", "2025-26"])
                ad_title = st.text_input("Adopted Book / Series Title", value=ad_default_title)
                ad_classes = st.text_input("Classes (e.g. 1-8 or 6-10)")
                ad_strength = st.number_input("Student Strength / Expected Copies", min_value=0, step=10, value=0)
                ad_status = st.selectbox("Status", ["Committed", "Confirmed", "Tentative", "Dropped"])
                ad_notes = st.text_area("Notes / Distributor / Decision Maker")
                if st.form_submit_button("Save Adoption Report", use_container_width=True, type="primary"):
                    if not ad_title.strip():
                        st.error("Please enter the book/series title.")
                    else:
                        with get_connection() as conn:
                            conn.execute(
                                "INSERT INTO adoption_reports (report_date, academic_year, school_id, title, classes, student_strength, status, notes) "
                                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                (
                                    ad_date.strftime("%Y-%m-%d"),
                                    ad_year,
                                    ad_school_map[sel_ad_school],
                                    ad_title.strip(),
                                    ad_classes.strip(),
                                    int(ad_strength),
                                    ad_status,
                                    ad_notes.strip(),
                                ),
                            )
                        st.success(f"Saved adoption report for '{ad_title.strip()}'.")

    with tab_ad_view:
        af1, af2, af3 = st.columns(3)
        with af1:
            ad_yr_f = st.selectbox("Year", ["All", "2027-28", "2026-27", "2025-26"], key="ad_yr_f")
        with af2:
            ad_st_f = st.selectbox("Status", ["All", "Committed", "Confirmed", "Tentative", "Dropped"], key="ad_st_f")
        with af3:
            ad_dt_f = st.selectbox("District", ["All"] + list(VALID_DISTRICTS), key="ad_dt_f")
        with get_connection() as conn:
            q = (
                "SELECT a.id, a.report_date, a.academic_year, s.district, s.area, s.name AS school_name, "
                "a.title, a.classes, a.student_strength, a.status, a.notes "
                "FROM adoption_reports a JOIN schools s ON a.school_id = s.id WHERE 1=1"
            )
            p = []
            if ad_yr_f != "All":
                q += " AND a.academic_year = ?"
                p.append(ad_yr_f)
            if ad_st_f != "All":
                q += " AND a.status = ?"
                p.append(ad_st_f)
            if ad_dt_f != "All":
                q += " AND s.district = ?"
                p.append(ad_dt_f)
            q += " ORDER BY a.report_date DESC, s.district, s.name"
            ad_rows = conn.execute(q, p).fetchall()

        am1, am2 = st.columns(2)
        am1.metric("Adoption Entries", len(ad_rows))
        am2.metric("Total Strength / Copies", sum((r["student_strength"] or 0) for r in ad_rows))

        if not ad_rows:
            st.info("No adoption reports logged yet.")
        else:
            st.table(
                [
                    {
                        "Year": r["academic_year"],
                        "School": r["school_name"],
                        "Title": r["title"],
                        "Classes": r["classes"] or "—",
                        "Strength": r["student_strength"],
                        "Status": r["status"],
                    }
                    for r in ad_rows
                ]
            )
            ad_headers = [
                "report_date", "academic_year", "district", "area", "school_name",
                "title", "classes", "student_strength", "status", "notes",
            ]
            st.download_button(
                label="⬇️ Download Adoption Report (.csv)",
                data=rows_to_csv_bytes(ad_headers, ad_rows),
                file_name="gbp_adoption_report.csv",
                mime="text/csv",
                use_container_width=True,
            )


def render_catalog():
    st.subheader("GBP Products Catalog & Price List")
    with get_connection() as conn:
        categories = load_categories(conn)
        c1, c2 = st.columns(2)
        with c1:
            cat_pick = st.selectbox("Category", ["All"] + categories, key="catalog_cat")
        with c2:
            search_text = st.text_input("Search Title or Series", key="catalog_search")
        prod_rows = load_products(conn, category=cat_pick, search=search_text)

    st.write(f"Showing **{len(prod_rows)}** products:")
    if prod_rows:
        st.table(
            [
                {
                    "Category": r["category"],
                    "Series": r["series"],
                    "Title": r["title"],
                    "MRP (₹)": f"₹{r['price_inr']:,.0f}",
                    "Note": r["price_note"],
                }
                for r in prod_rows
            ]
        )
        headers = ["category", "series", "title", "price_inr", "price_note"]
        st.download_button(
            label="⬇️ Download Filtered Price List (.csv)",
            data=rows_to_csv_bytes(headers, prod_rows),
            file_name="gbp_filtered_products.csv",
            mime="text/csv",
            use_container_width=True,
        )
    else:
        st.info("No matching products found. Make sure existing_products.csv is uploaded to GitHub.")


def render_profile():
    st.markdown(
        "<div class='gbp-card'>"
        "<div class='gbp-profile-head'>"
        "<div class='gbp-avatar'>AK</div>"
        "<div>"
        "<div class='gbp-profile-name'>Abhayanand K S</div>"
        "<div class='gbp-profile-role'>Sales Representative • Goyal Brothers Prakashan</div>"
        "<span class='gbp-badge'>BU: RHTG-GBP &nbsp;|&nbsp; Kozhikode • Wayanad • Malappuram</span>"
        "</div>"
        "</div>"
        "</div>",
        unsafe_allow_html=True,
    )

    with get_connection() as conn:
        counts = {
            "Schools Master": conn.execute("SELECT COUNT(*) FROM schools").fetchone()[0],
            "GBP Catalog Titles": conn.execute("SELECT COUNT(*) FROM products").fetchone()[0],
            "CRM Sampling Entries": conn.execute("SELECT COUNT(*) FROM sampling_history").fetchone()[0],
            "Orders & Loss Records": conn.execute("SELECT COUNT(*) FROM orders_and_loss").fetchone()[0],
            "Field Visits Logged": conn.execute("SELECT COUNT(*) FROM visits_and_sampling").fetchone()[0],
            "Tour Plans": conn.execute("SELECT COUNT(*) FROM tour_plans").fetchone()[0],
            "School Intel": conn.execute("SELECT COUNT(*) FROM school_intel").fetchone()[0],
            "Sample Requests": conn.execute("SELECT COUNT(*) FROM sample_requests").fetchone()[0],
            "Adoption Reports": conn.execute("SELECT COUNT(*) FROM adoption_reports").fetchone()[0],
            "Route KM Proofs": conn.execute("SELECT COUNT(*) FROM route_km_proofs").fetchone()[0],
        }
        route_tot = conn.execute(
            "SELECT COALESCE(SUM(actual_km), 0) AS act, COALESCE(SUM(crm_gps_km), 0) AS crm, COALESCE(SUM(gap_km), 0) AS gap FROM route_km_proofs"
        ).fetchone()

    st.markdown("<div class='gbp-sec-title'>Travel Proof Summary</div>", unsafe_allow_html=True)
    tc1, tc2, tc3 = st.columns(3)
    tc1.metric("Actual KM", f"{route_tot['act']:.1f}")
    tc2.metric("CRM GPS KM", f"{route_tot['crm']:.1f}")
    tc3.metric("Gap KM", f"{route_tot['gap']:.1f}")
    if st.button("Open Route & KM Proof (GPX)", use_container_width=True):
        go_to("Work", "Route & KM Proof")

    st.markdown("<div class='gbp-sec-title'>Database Status</div>", unsafe_allow_html=True)
    st.table([{"Module": k, "Records": v} for k, v in counts.items()])

    st.markdown("<div class='gbp-sec-title'>Workspace Exports</div>", unsafe_allow_html=True)
    with get_connection() as conn:
        visit_rows = conn.execute(
            "SELECT v.visit_date, s.district, s.area, s.name AS school_name, v.purpose, "
            "v.specimen_title, v.qty_given, v.sampling_status, v.followup_date, v.remarks "
            "FROM visits_and_sampling v JOIN schools s ON v.school_id = s.id ORDER BY v.visit_date DESC"
        ).fetchall()
        order_rows = conn.execute(
            "SELECT o.record_date, s.district, s.area, s.name AS school_name, o.outcome, o.title_subject, o.value_inr, o.notes "
            "FROM orders_and_loss o JOIN schools s ON o.school_id = s.id ORDER BY o.record_date DESC"
        ).fetchall()
    ec1, ec2 = st.columns(2)
    if visit_rows:
        ec1.download_button(
            "⬇️ All Visits (.csv)",
            data=rows_to_csv_bytes(
                ["visit_date", "district", "area", "school_name", "purpose", "specimen_title", "qty_given", "sampling_status", "followup_date", "remarks"],
                visit_rows,
            ),
            file_name="gbp_all_visits_backup.csv",
            mime="text/csv",
            use_container_width=True,
        )
    else:
        ec1.caption("No new visits logged yet.")
    if order_rows:
        ec2.download_button(
            "⬇️ Orders & Loss (.csv)",
            data=rows_to_csv_bytes(
                ["record_date", "district", "area", "school_name", "outcome", "title_subject", "value_inr", "notes"],
                order_rows,
            ),
            file_name="gbp_orders_loss_backup.csv",
            mime="text/csv",
            use_container_width=True,
        )
    else:
        ec2.caption("No orders saved yet.")


def render_top_nav():
    nav_items = [
        ("Home", "🏠 Home"),
        ("Work", "📝 Work"),
        ("Samples", "📦 Samples"),
        ("Business", "📊 Business"),
        ("Profile", "👤 Profile"),
    ]
    cols = st.columns(5)
    current = st.session_state["nav_page"]
    for idx, (key, label) in enumerate(nav_items):
        btn_type = "primary" if current == key else "secondary"
        if cols[idx].button(label, key=f"topnav_{key}", type=btn_type, use_container_width=True):
            st.session_state["nav_page"] = key
            st.rerun()


init_db()
seed_existing_data()
inject_app_css()

if "nav_page" not in st.session_state:
    st.session_state["nav_page"] = "Home"
if "work_sub" not in st.session_state:
    st.session_state["work_sub"] = "Log Visit"
if "samples_sub" not in st.session_state:
    st.session_state["samples_sub"] = "Requests (Req vs Given)"
if "biz_sub" not in st.session_state:
    st.session_state["biz_sub"] = "Orders & Schools"

render_top_nav()

active = st.session_state["nav_page"]
if active == "Home":
    render_home()
elif active == "Work":
    work_opts = ["Log Visit", "Follow-ups", "Tour Plan", "Route & KM Proof"]
    if st.session_state["work_sub"] not in work_opts:
        st.session_state["work_sub"] = work_opts[0]
    sub = st.radio("Work Section", work_opts, horizontal=True, label_visibility="collapsed", key="work_sub")
    if sub == "Log Visit":
        render_log_visit()
    elif sub == "Follow-ups":
        render_followups()
    elif sub == "Tour Plan":
        render_tour_plan()
    elif sub == "Route & KM Proof":
        render_route_proof()
elif active == "Samples":
    samp_opts = ["Requests (Req vs Given)", "CRM History (394)", "Inventory"]
    if st.session_state["samples_sub"] not in samp_opts:
        st.session_state["samples_sub"] = samp_opts[0]
    sub = st.radio("Samples Section", samp_opts, horizontal=True, label_visibility="collapsed", key="samples_sub")
    if sub == "Requests (Req vs Given)":
        render_sample_requests()
    elif sub == "CRM History (394)":
        render_sampling_history()
    elif sub == "Inventory":
        render_inventory()
elif active == "Business":
    biz_opts = ["Orders & Schools", "Adoption Report", "Products Catalog"]
    if st.session_state["biz_sub"] not in biz_opts:
        st.session_state["biz_sub"] = biz_opts[0]
    sub = st.radio("Business Section", biz_opts, horizontal=True, label_visibility="collapsed", key="biz_sub")
    if sub == "Orders & Schools":
        render_orders_schools()
    elif sub == "Adoption Report":
        render_adoption()
    elif sub == "Products Catalog":
        render_catalog()
elif active == "Profile":
    render_profile()

st.markdown(
    "<div class='gbp-footer-note'>GBP Field Tracker • Personal Workspace for Abhayanand K S</div>",
    unsafe_allow_html=True,
)