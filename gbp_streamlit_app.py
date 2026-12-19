import csv
import io
import sqlite3
from datetime import datetime
from pathlib import Path
import streamlit as st

st.set_page_config(page_title="GBP Field Tracker", page_icon="📚", layout="centered")

DB_FILE = "gbp_field_tracker.db"
SCHOOLS_SEED_CSV = Path("existing_schools_master.csv")
ORDERS_SEED_CSV = Path("existing_orders_loss.csv")
PRODUCTS_SEED_CSV = Path("existing_products.csv")
VALID_DISTRICTS = ("Kozhikode", "Wayanad", "Malappuram")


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
        )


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


init_db()
seed_existing_data()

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
        "📚 Products Catalog",
    ],
)

if page == "📊 Dashboard":
    with get_connection() as conn:
        summary_rows = conn.execute(
            "SELECT s.district, "
            "COUNT(DISTINCT s.id) AS school_count, "
            "SUM(CASE WHEN o.outcome = 'Order Taken' THEN o.value_inr ELSE 0 END) AS order_val, "
            "SUM(CASE WHEN o.outcome = 'Lost' THEN o.value_inr ELSE 0 END) AS lost_val "
            "FROM schools s LEFT JOIN orders_and_loss o ON s.id = o.school_id "
            "GROUP BY s.district ORDER BY s.district"
        ).fetchall()
        pending_count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM visits_and_sampling WHERE sampling_status = 'Pending'"
        ).fetchone()["cnt"]
        stock_row = conn.execute(
            "SELECT SUM(total_received - total_issued) AS rem FROM specimen_inventory"
        ).fetchone()
        prod_count = conn.execute("SELECT COUNT(*) AS cnt FROM products").fetchone()["cnt"]
        remaining_stock = stock_row["rem"] or 0
        total_orders = sum((r["order_val"] or 0.0) for r in summary_rows)
        total_lost = sum((r["lost_val"] or 0.0) for r in summary_rows)
        total_schools = sum((r["school_count"] or 0) for r in summary_rows)

    col1, col2 = st.columns(2)
    col1.metric("Total Orders (₹)", f"₹{total_orders:,.0f}")
    col2.metric("Business Lost (₹)", f"₹{total_lost:,.0f}")
    col3, col4 = st.columns(2)
    col3.metric("Total Schools", total_schools)
    col4.metric("Pending Sampling", pending_count)
    col5, col6 = st.columns(2)
    col5.metric("Specimen Stock Left", remaining_stock)
    col6.metric("GBP Catalog Titles", prod_count)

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
                    "Schools": r["school_count"],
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
            "SELECT v.visit_date, s.district, s.area, s.name AS school_name, v.purpose, "
            "v.specimen_title, v.qty_given, v.sampling_status, v.followup_date, v.remarks "
            "FROM visits_and_sampling v JOIN schools s ON v.school_id = s.id "
            "WHERE v.visit_date = ? ORDER BY v.id DESC",
            (today_str,),
        ).fetchall()

    if today_visits:
        headers = [
            "visit_date", "district", "area", "school_name", "purpose",
            "specimen_title", "qty_given", "sampling_status", "followup_date", "remarks",
        ]
        st.download_button(
            label=f"⬇️ Download Today's Report ({today_str}.csv)",
            data=rows_to_csv_bytes(headers, today_visits),
            file_name=f"SALES_DAILY_REPORT_{today_str}.csv",
            mime="text/csv",
        )

elif page == "📝 Log Visit & Sampling":
    st.subheader("Log School Visit & Specimen Sampling")
    filter_dist = st.selectbox("Filter District", ["All"] + list(VALID_DISTRICTS))
    spec_source = st.radio(
        "Choose Specimen From",
        ["Specimen Inventory", "GBP Products Catalog"],
        horizontal=True,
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
        st.warning("No schools found yet. Go to 'Orders, Loss & Schools' to add or import schools.")
    else:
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
            if st.form_submit_button("Save Visit"):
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

elif page == "📅 Work Plan & Follow-ups":
    st.subheader("Area-Wise Work Plan & Pending Sampling")
    filter_mode = st.radio(
        "Filter View",
        ["Pending Sampling", "By District", "Scheduled Follow-ups", "Browse All Schools"],
        horizontal=True,
    )
    with get_connection() as conn:
        if filter_mode == "Pending Sampling":
            rows = conn.execute(
                "SELECT v.id, v.visit_date, s.district, s.area, s.name, v.purpose, v.specimen_title, v.sampling_status, v.followup_date, v.remarks "
                "FROM visits_and_sampling v JOIN schools s ON v.school_id = s.id "
                "WHERE v.sampling_status = 'Pending' ORDER BY s.district, s.area"
            ).fetchall()
        elif filter_mode == "By District":
            dist = st.selectbox("Select District", VALID_DISTRICTS)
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
            b_search = st.text_input("Search School or Area")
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

elif page == "📦 Specimen Inventory":
    st.subheader("Add or Restock Specimen Titles")
    input_mode = st.radio(
        "Title Input Mode",
        ["Pick from GBP Catalog", "Type Custom Title"],
        horizontal=True,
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
        if st.form_submit_button("Save Specimen Stock"):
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

    st.subheader("Current Specimen Stock")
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

elif page == "💰 Orders, Loss & Schools":
    tab_order, tab_history, tab_school, tab_csv = st.tabs(
        ["Record Order / Loss", "View All Orders & Loss", "Add School", "Import Schools CSV"]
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
            st.warning("Add a school first in the 'Add School' or 'Import Schools CSV' tab.")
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
                if st.form_submit_button("Save Entry"):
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
            if st.form_submit_button("Add School"):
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

elif page == "📚 Products Catalog":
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
        )
    else:
        st.info("No matching products found. Make sure existing_products.csv is uploaded to GitHub.")
