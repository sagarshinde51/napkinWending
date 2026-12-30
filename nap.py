import streamlit as st
import mysql.connector
import pandas as pd
import requests

# Page Configuration
st.set_page_config(
    page_title="Sanitary Napkin Dispensing & Disposing System",
    page_icon="🌸",
    layout="wide"
)

# Database Connection Helper
def get_db_connection():
    return mysql.connector.connect(
        host="82.180.143.66",
        user="u263681140_students",
        password="testStudents@123",
        database="u263681140_students"
    )

@st.cache_data(ttl=3600, show_spinner=False)
    def fetch_razorpay_details(payment_id: str) -> dict:
        if not payment_id or not payment_id.startswith("pay_"):
            return {}
        try:
            resp = requests.get(
                "https://aeprojecthub.in/vending/fetch_payment.php",
                params={"payment_id": payment_id},
                timeout=10
            )
            if resp.status_code == 200:
                return resp.json()
        except Exception:
            pass
        return {}

    def extract_upi_id(payload) -> str:
        """Recursively find a UPI VPA (string containing '@') in the API JSON response."""
        if isinstance(payload, dict):
            # Prioritize standard Razorpay VPA / UPI keys first
            for key in ("vpa", "upi_id", "upi", "payer_account", "virtual_payment_address"):
                val = payload.get(key)
                if isinstance(val, str) and "@" in val:
                    return val.strip()
            # Otherwise search nested dicts/lists
            for val in payload.values():
                found = extract_upi_id(val)
                if found:
                    return found
        elif isinstance(payload, list):
            for item in payload:
                found = extract_upi_id(item)
                if found:
                    return found
        elif isinstance(payload, str) and "@" in payload and " " not in payload.strip():
            return payload.strip()
        return ""
# Session State for Authentication
if "role" not in st.session_state:
    st.session_state.role = None  # 'admin' or 'user'
if "user_data" not in st.session_state:
    st.session_state.user_data = None

# -------------------------------------------------------------
# LOGIN SECTION
# -------------------------------------------------------------
if st.session_state.role is None:
    st.title("Sanitary Napkin Dispensing and Disposing System")
    st.subheader("Login Portal")

    login_type = st.radio("Select Login Type", ["User Login", "Admin Login"], horizontal=True)

    with st.form("login_form"):
        if login_type == "Admin Login":
            admin_user = st.text_input("Admin Username")
            admin_pass = st.text_input("Admin Password", type="password")
            btn_login = st.form_submit_button("Login as Admin")

            if btn_login:
                if admin_user == "admin" and admin_pass == "admin":
                    st.session_state.role = "admin"
                    st.success("Admin login successful!")
                    st.rerun()
                else:
                    st.error("Invalid admin credentials.")

        else:
            identifier = st.text_input("RFID Number or Mobile Number")
            user_pass = st.text_input("Password", type="password")
            btn_login = st.form_submit_button("Login as User")

            if btn_login:
                if not identifier.strip() or not user_pass.strip():
                    st.warning("Please enter your RFID/Mobile and Password.")
                else:
                    try:
                        conn = get_db_connection()
                        cursor = conn.cursor(dictionary=True)
                        query = """
                            SELECT id, Name, RFIDNo, Mobile, Email, Balance, password 
                            FROM NapkinUsers 
                            WHERE (RFIDNo = %s OR Mobile = %s) AND password = %s
                            LIMIT 1
                        """
                        cursor.execute(query, (identifier.strip(), identifier.strip(), user_pass.strip()))
                        matched_user = cursor.fetchone()
                        cursor.close()
                        conn.close()

                        if matched_user:
                            st.session_state.role = "user"
                            st.session_state.user_data = matched_user
                            st.success(f"Welcome, {matched_user['Name']}!")
                            st.rerun()
                        else:
                            st.error("Invalid RFID/Mobile number or password.")
                    except Exception as err:
                        st.error(f"Database error: {err}")

    st.stop()

# -------------------------------------------------------------
# HEADER & LOGOUT
# -------------------------------------------------------------
col_title, col_logout = st.columns([5, 1])
with col_title:
    st.title("Sanitary Napkin Dispensing and Disposing System")
with col_logout:
    if st.button("Logout"):
        st.session_state.role = None
        st.session_state.user_data = None
        st.rerun()

# -------------------------------------------------------------
# USER DASHBOARD
# -------------------------------------------------------------
if st.session_state.role == "user":
    u = st.session_state.user_data
    st.subheader(f"Welcome, {u['Name']}")
    
    col_u1, col_u2, col_u3, col_u4 = st.columns(4)
    col_u1.metric("Name", u["Name"])
    col_u2.metric("RFID Number", u["RFIDNo"])
    col_u3.metric("Mobile", u["Mobile"])
    col_u4.metric("Current Balance", f"₹ {u['Balance']}")

    st.write("---")
    st.subheader("Your Dispense & Disposal History")

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        query_history = """
            SELECT DateTime, Name, RFIDNo, Mobile 
            FROM napkinHistory 
            WHERE RFIDNo = %s OR Mobile = %s 
            ORDER BY id DESC
        """
        cursor.execute(query_history, (u["RFIDNo"], u["Mobile"]))
        my_history = cursor.fetchall()
        cursor.close()
        conn.close()

        if my_history:
            st.dataframe(pd.DataFrame(my_history), use_container_width=True)
        else:
            st.info("No usage history found for your account.")
    except Exception as err:
        st.error(f"Database error: {err}")

# -------------------------------------------------------------
# ADMIN DASHBOARD
# -------------------------------------------------------------
elif st.session_state.role == "admin":
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📜 Dispense History", 
        "➕ Register New User", 
        "💳 Update Balance", 
        "👥 Users Directory & Edit",
        "💰 Vending Payments"
    ])
# TAB 1: HISTORY (RFID + DISPENSED UPI Records via fetch_payment.php)
    with tab1:
        st.subheader("All Dispense & Disposal History")

        if st.button("🔄 Refresh History"):
            st.cache_data.clear()
            st.rerun()

        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            # 1. Fetch standard RFID dispense history
            cursor.execute("SELECT id, DateTime, Name, RFIDNo, Mobile FROM napkinHistory ORDER BY id DESC")
            rfid_rows = cursor.fetchall()
            for r in rfid_rows:
                r["Source"] = "RFID"

            # 2. Fetch DISPENSED records from VendingPayment (Tab 5)
            cursor.execute("""
                SELECT id, DateTime, status, payId 
                FROM VendingPayment 
                WHERE UPPER(TRIM(status)) = 'DISPENSED' 
                ORDER BY id DESC
            """)
            vending_rows = cursor.fetchall()

            cursor.close()
            conn.close()

            combined_rows = list(rfid_rows)

            for v in vending_rows:
                pay_id_val = str(v.get("payId") or "").strip()
                status_val = str(v.get("status") or "").strip()

                # Fallback if older rows stored pay_... in status instead of payId
                if not pay_id_val or pay_id_val == "0":
                    pay_id_val = status_val if status_val.startswith("pay_") else ""

                # Call fetch_payment.php to get the UPI ID for this payment_id
                api_data = fetch_razorpay_details(pay_id_val)
                upi_id = extract_upi_id(api_data)

                # Extract text before '@' as Name (e.g., 9665278681@ybl -> 9665278681)
                if "@" in upi_id:
                    display_name = upi_id.split("@")[0]
                else:
                    display_name = pay_id_val if pay_id_val else f"UPI-{v['id']}"

                combined_rows.append({
                    "id": v["id"],
                    "DateTime": v.get("DateTime", ""),
                    "Name": display_name,
                    "RFIDNo": pay_id_val if pay_id_val else f"UPI-{v['id']}",
                    "Mobile": upi_id if upi_id else "—",
                    "Source": "UPI / Vending"
                })

            if combined_rows:
                df = pd.DataFrame(combined_rows)

                # Sort strictly by Date only (newest date first)
                df["_sort_date"] = pd.to_datetime(
                    df["DateTime"],
                    format="mixed",
                    dayfirst=True,
                    errors="coerce"
                ).dt.normalize()

                df = (
                    df.sort_values(by="_sort_date", ascending=False, kind="mergesort")
                    .drop(columns=["_sort_date"])
                    .reset_index(drop=True)
                )

                st.dataframe(df[["DateTime", "Name", "RFIDNo", "Mobile", "Source"]], use_container_width=True)
                st.caption(f"Total entries: {len(df)} (RFID: {len(rfid_rows)} | Vending UPI: {len(vending_rows)})")
            else:
                st.info("No history records found.")
        except Exception as err:
            st.error(f"Database error: {err}")
    # TAB 2: REGISTER USER
    with tab2:
        st.subheader("Register New User")

        with st.form("create_user_form", clear_on_submit=True):
            col_u1, col_u2 = st.columns(2)
            with col_u1:
                name = st.text_input("Full Name")
                rfid_no = st.text_input("RFID Number")
                password = st.text_input("Account Password", type="password")
            with col_u2:
                mobile = st.text_input("Mobile Number")
                email = st.text_input("Email (Optional)")
                balance = st.number_input("Initial Balance", min_value=0, value=100, step=10)

            submit_user = st.form_submit_button("Save User")

            if submit_user:
                if not name.strip() or not rfid_no.strip() or not mobile.strip() or not password.strip():
                    st.warning("Please fill in all mandatory fields: Name, RFID Number, Mobile, and Password.")
                else:
                    try:
                        conn = get_db_connection()
                        cursor = conn.cursor(dictionary=True)
                        cursor.execute(
                            "SELECT id FROM NapkinUsers WHERE RFIDNo = %s OR Mobile = %s",
                            (rfid_no.strip(), mobile.strip())
                        )
                        existing = cursor.fetchone()

                        if existing:
                            st.error("A user with this RFID Number or Mobile already exists!")
                        else:
                            sql = """
                                INSERT INTO NapkinUsers (Name, RFIDNo, Mobile, Email, Balance, password)
                                VALUES (%s, %s, %s, %s, %s, %s)
                            """
                            cursor.execute(sql, (
                                name.strip(),
                                rfid_no.strip(),
                                mobile.strip(),
                                email.strip() if email else "",
                                str(balance),
                                password.strip()
                            ))
                            conn.commit()
                            st.success(f"User '{name}' registered successfully!")
                        cursor.close()
                        conn.close()
                    except Exception as err:
                        st.error(f"Database error: {err}")

    # TAB 3: UPDATE BALANCE
    with tab3:
        st.subheader("Update User Balance")

        search_type = st.radio("Search By", ["Mobile Number", "RFID Number"], horizontal=True, key="bal_search_type")
        search_query = st.text_input(f"Enter {search_type}", key="bal_search_query")

        if search_query.strip():
            try:
                conn = get_db_connection()
                cursor = conn.cursor(dictionary=True)

                if search_type == "Mobile Number":
                    cursor.execute(
                        "SELECT id, Name, RFIDNo, Mobile, Balance FROM NapkinUsers WHERE Mobile = %s",
                        (search_query.strip(),)
                    )
                else:
                    cursor.execute(
                        "SELECT id, Name, RFIDNo, Mobile, Balance FROM NapkinUsers WHERE RFIDNo = %s",
                        (search_query.strip(),)
                    )
                user = cursor.fetchone()

                if user:
                    st.markdown("#### User Details Found")
                    col_i1, col_i2, col_i3, col_i4 = st.columns(4)
                    col_i1.metric("Name", user["Name"])
                    col_i2.metric("RFID", user["RFIDNo"])
                    col_i3.metric("Mobile", user["Mobile"])
                    col_i4.metric("Current Balance", user["Balance"])

                    st.write("---")
                    update_mode = st.radio("Balance Action", ["Add to Current Balance", "Set Direct Balance"], horizontal=True)
                    amount = st.number_input("Amount", min_value=1, value=50, step=10)

                    if st.button("Update Balance"):
                        try:
                            current_bal = int(user["Balance"]) if str(user["Balance"]).isdigit() else 0
                        except ValueError:
                            current_bal = 0

                        new_bal = (current_bal + amount) if update_mode == "Add to Current Balance" else amount

                        cursor.execute(
                            "UPDATE NapkinUsers SET Balance = %s WHERE id = %s",
                            (str(new_bal), user["id"])
                        )
                        conn.commit()
                        st.success(f"Balance updated successfully! New Balance: {new_bal}")
                        cursor.close()
                        conn.close()
                        st.rerun()
                else:
                    st.warning("No user found with the provided details.")
                    cursor.close()
                    conn.close()
            except Exception as err:
                st.error(f"Database error: {err}")

    # ---------------------------------------------------------
    # TAB 4: USERS DIRECTORY & UPDATE USER INFORMATION
    # ---------------------------------------------------------
    with tab4:
        st.subheader("Users Directory")

        if st.button("🔄 Refresh Users List"):
            st.rerun()

        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            select_all_sql = """
                SELECT id, Name, RFIDNo, Mobile, Email, Balance, password 
                FROM NapkinUsers 
                ORDER BY id DESC
            """
            cursor.execute(select_all_sql)
            all_users = cursor.fetchall()
            cursor.close()
            conn.close()

            if all_users:
                st.dataframe(pd.DataFrame(all_users), use_container_width=True)
            else:
                st.info("No records found in `NapkinUsers`.")
        except Exception as err:
            st.error(f"Database error: {err}")

        st.write("---")
        st.subheader("Edit User Information")

        edit_search_type = st.radio("Lookup By", ["Mobile Number", "RFID Number"], horizontal=True, key="edit_search_type")
        edit_search_query = st.text_input(f"Enter {edit_search_type} to Edit", key="edit_search_query")

        if edit_search_query.strip():
            try:
                conn = get_db_connection()
                cursor = conn.cursor(dictionary=True)

                if edit_search_type == "Mobile Number":
                    lookup_sql = """
                        SELECT id, Name, RFIDNo, Mobile, Email, Balance, password 
                        FROM NapkinUsers 
                        WHERE Mobile = %s
                    """
                else:
                    lookup_sql = """
                        SELECT id, Name, RFIDNo, Mobile, Email, Balance, password 
                        FROM NapkinUsers 
                        WHERE RFIDNo = %s
                    """
                cursor.execute(lookup_sql, (edit_search_query.strip(),))
                record = cursor.fetchone()
                cursor.close()
                conn.close()

                if record:
                    with st.form("edit_user_form"):
                        col_e1, col_e2 = st.columns(2)
                        with col_e1:
                            new_name = st.text_input("Name", value=record["Name"])
                            new_rfid = st.text_input("RFID Number", value=record["RFIDNo"])
                            new_password = st.text_input("Password", value=record["password"] or "")
                        with col_e2:
                            new_mobile = st.text_input("Mobile Number", value=record["Mobile"])
                            new_email = st.text_input("Email", value=record["Email"] or "")
                            new_balance = st.text_input("Balance", value=record["Balance"])

                        save_changes = st.form_submit_button("Update Information")

                        if save_changes:
                            if not new_name.strip() or not new_rfid.strip() or not new_mobile.strip():
                                st.warning("Name, RFID Number, and Mobile Number cannot be blank.")
                            else:
                                try:
                                    conn = get_db_connection()
                                    cursor = conn.cursor(dictionary=True)
                                    dup_sql = """
                                        SELECT id FROM NapkinUsers 
                                        WHERE (RFIDNo = %s OR Mobile = %s) AND id != %s
                                    """
                                    cursor.execute(dup_sql, (new_rfid.strip(), new_mobile.strip(), record["id"]))
                                    duplicate = cursor.fetchone()

                                    if duplicate:
                                        st.error("Another user already exists with this RFID Number or Mobile.")
                                        cursor.close()
                                        conn.close()
                                    else:
                                        update_sql = """
                                            UPDATE NapkinUsers 
                                            SET Name = %s, RFIDNo = %s, Mobile = %s, Email = %s, Balance = %s, password = %s
                                            WHERE id = %s
                                        """
                                        cursor.execute(update_sql, (
                                            new_name.strip(),
                                            new_rfid.strip(),
                                            new_mobile.strip(),
                                            new_email.strip(),
                                            new_balance.strip(),
                                            new_password.strip(),
                                            record["id"]
                                        ))
                                        conn.commit()
                                        st.success("User information updated successfully!")
                                        cursor.close()
                                        conn.close()
                                        st.rerun()
                                except Exception as err:
                                    st.error(f"Database error: {err}")
                else:
                    st.warning("No user found with the provided details.")
            except Exception as err:
                st.error(f"Database error: {err}")

# ---------------------------------------------------------
    # TAB 5: VENDING PAYMENTS & REFUNDS
    # ---------------------------------------------------------
    with tab5:
        st.subheader("Vending Payment Logs")

        if st.button("🔄 Refresh Payments"):
            st.rerun()

        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT id, DateTime, status FROM VendingPayment ORDER BY id DESC")
            payments = cursor.fetchall()
            cursor.close()
            conn.close()

            if payments:
                filter_choice = st.selectbox(
                    "Filter by Status",
                    ["All", "Refunded", "Dispensed", "Payment ID"]
                )

                if filter_choice == "Refunded":
                    filtered_payments = [
                        p for p in payments
                        if str(p.get("status", "")).strip().upper() == "REFUNDED"
                    ]
                elif filter_choice == "Dispensed":
                    filtered_payments = [
                        p for p in payments
                        if str(p.get("status", "")).strip().upper() == "DISPENSED"
                    ]
                elif filter_choice == "Payment ID":
                    filtered_payments = [
                        p for p in payments
                        if str(p.get("status", "")).strip().upper() not in ("DISPENSED", "REFUNDED", "", "0")
                    ]
                else:
                    filtered_payments = payments

                st.caption(f"Total payment records shown: {len(filtered_payments)}")
                st.write("---")

                # Table Headers
                h1, h2, h3, h4 = st.columns([1, 3, 3, 2])
                h1.markdown("**ID**")
                h2.markdown("**Date & Time**")
                h3.markdown("**Status / Payment ID**")
                h4.markdown("**Action**")
                st.divider()

                # Table Rows with Conditional Refund Button
                for idx, row in enumerate(filtered_payments):
                    row_id = row["id"]
                    status_val = str(row["status"]).strip() if row["status"] is not None else ""
                    status_upper = status_val.upper()

                    c1, c2, c3, c4 = st.columns([1, 3, 3, 2])
                    c1.write(row_id)
                    c2.write(row["DateTime"])
                    c3.write(status_val)

                    with c4:
                        if status_upper not in ("DISPENSED", "REFUNDED", "", "0"):
                            if st.button("Refund", key=f"refund_btn_{row_id}_{idx}"):
                                refund_url = "https://aeprojecthub.in/vending/refund.php"
                                try:
                                    resp = requests.get(
                                        refund_url,
                                        params={"payment_id": status_val},
                                        timeout=15
                                    )
                                    if resp.status_code == 200:
                                        st.success(f"Refund triggered for `{status_val}`: {resp.text}")
                                    else:
                                        st.error(f"Refund API returned HTTP {resp.status_code}: {resp.text}")
                                except Exception as req_err:
                                    st.error(f"Request failed: {req_err}")
                        else:
                            st.write("—")
            else:
                st.info("No records found in `VendingPayment`.")
        except Exception as err:
            st.error(f"Database error: {err}")
