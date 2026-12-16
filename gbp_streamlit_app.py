import csv
import io
import sqlite3
from datetime import datetime
import streamlit as st

st.set_page_config(
    page_title="GBP Field Tracker",
    page_icon="📚",
    layout="centered",
)

DB_FILE = "gbp_field_tracker.db"
VALID_DISTRICTS = ("Kozhikode", "Wayanad", "Malappuram")


def get_connection():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS schools (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                area TEXT NOT NULL,
                district TEXT NOT NULL,
                board TEXT DEFAULT 'CBSE',
                contact TEXT DEFAULT '',
                UNIQUE(name, district)
            );

            CREATE TABLE IF NOT EXISTS specimen_inventory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL UNIQUE,
                class_range TEXT DEFAULT '',
                total_received INTEGER NOT NULL DEFAULT 0,
                total_issued INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS visits_and_sampling (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                visit_date TEXT NOT NULL,
                school_id INTEGER NOT NULL,
                purpose TEXT NOT NULL,
                specimen_title TEXT DEFAULT '',
                qty_given INTEGER NOT NULL DEFAULT 0,
                sampling_status TEXT NOT NULL DEFAULT 'Pending',
                followup_date TEXT DEFAULT '',
                remarks TEXT DEFAULT '',
                FOREIGN KEY (school_id) REFERENCES schools(id)
            );

            CREATE TABLE IF NOT EXISTS orders_and_loss (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_date TEXT NOT NULL,
                school_id INTEGER NOT NULL,
                outcome TEXT NOT NULL CHECK(outcome IN ('Order Taken', 'Lost')),
                title_subject TEXT DEFAULT '',
                value_inr REAL NOT NULL DEFAULT 0,
                notes TEXT DEFAULT '',
                FOREIGN KEY (school_id) REFERENCES schools(id)
            );
            """
        )


def rows_to_csv_bytes(headers, rows):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for r in rows:
        writer.writerow([r[h] for h in headers])
    return output.getvalue().encode("utf-8-sig")


init_db()

st.title("📚 GBP Territory & Specimen Tracker")
st.caption("Goyal Brothers Prakashan — Kozhikode, Wayanad & Malappuram")

page = st.selectbox(
    "Choose Section",
    [
        "📊 Dashboard",
        "📝 Log Visit & Sampling",
        "📅 Work Plan & Follow-ups",
        "📦 Specimen Inventory",
        "💰 Orders, Loss & Schools",
    ],
)

if page == "📊 Dashboard":
    with get_connection() as conn:
        summary_rows = conn.execute(
            """
            SELECT s.district,
                   SUM(CASE WHEN o.outcome = 'Order Taken' THEN o.value_inr ELSE 0 END) AS order_val,
                   SUM(CASE WHEN o.outcome = 'Lost' THEN o.value_inr ELSE 0 END) AS lost_val
            FROM schools s
            LEFT JOIN orders_and_loss o ON s.id = o.school_id
            GROUP BY s.district
            ORDER BY s.district
            """
        ).fetchall()

        pending_count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM visits_and_sampling WHERE sampling_status = 'Pending'"
        ).fetchone()["cnt"]

        stock_row = conn.execute(
            "SELECT SUM(total_received - total_issued) AS rem FROM specimen_inventory"
        ).fetchone()
        remaining_stock = stock_row["rem"] or 0

        total_orders = sum((r["order_val"] or 0.0) for r in summary_rows)
        total_lost = sum((r["lost_val"] or 0.0) for r in summary_rows)

    col1, col2 = st.columns(2)
    col1.metric("Total Orders (₹)", f"₹{total_orders:,.0f}")
    col2.metric("Business Lost (₹)", f"₹{total_lost:,.0f}")

    col3, col4 = st.columns(2)
    col3.metric("Pending Sampling", pending_count)
    col4.metric("Specimen Stock Left", remaining_stock)

    st.subheader("District-Wise Performance")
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
                    "Orders (₹)": f"₹{ov:,.0f}",
                    "Lost (₹)": f"₹{lv:,.0f}",
                    "Retention": ret,
                }
            )
        st.table(table_data)
    else:
        st.info("Add schools and orders in 'Orders, Loss & Schools' to see district totals.")

    today_str = datetime.now().strftime("%Y-%m-%d")
    with get_connection() as conn:
        today_visits = conn.execute(
            """
            SELECT v.visit_date, s.district, s.area, s.name AS school_name,
                   v.purpose, v
