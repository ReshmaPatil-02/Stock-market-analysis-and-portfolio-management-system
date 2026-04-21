import streamlit as st
import mysql.connector
import pandas as pd
import matplotlib.pyplot as plt

# ---------------- DB ----------------
def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="1234567890",
        database="stock_price",
        autocommit=True
    )

# ---------------- AUTH ----------------
def signup(username, password, age, phone, experience):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO users (username, password) VALUES (%s, %s)",
        (username, password)
    )
    user_id = cursor.lastrowid

    cursor.execute("""
        INSERT INTO user_profile (user_id, age, phone, experience)
        VALUES (%s, %s, %s, %s)
    """, (user_id, age, phone, experience))

    conn.commit()
    conn.close()


def login(username, password):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT user_id FROM users WHERE username=%s AND password=%s",
        (username, password)
    )

    result = cursor.fetchone()
    conn.close()

    return result[0] if result else None


# ---------------- APP ----------------
st.set_page_config(layout="wide")

if "user" not in st.session_state:
    st.session_state.user = None


# ---------------- LOGIN ----------------
if st.session_state.user is None:

    st.title("🔐 Stock App")

    choice = st.radio("Select", ["Login", "Signup"])

    if choice == "Signup":
        u = st.text_input("Username")
        p = st.text_input("Password", type="password")
        age = st.number_input("Age", 18, 100)
        phone = st.text_input("Phone")
        exp = st.selectbox("Experience", ["Beginner", "Intermediate", "Expert"])

        if st.button("Signup"):
            signup(u, p, age, phone, exp)
            st.success("Account Created")

    else:
        u = st.text_input("Username")
        p = st.text_input("Password", type="password")

        if st.button("Login"):
            uid = login(u, p)

            if uid:
                st.session_state.user = uid
                st.rerun()
            else:
                st.error("Invalid Login")


# ---------------- MAIN ----------------
else:

    conn = get_connection()
    stocks_df = pd.read_sql("SELECT * FROM stocks", conn)

    page = st.sidebar.radio("Navigation", ["Dashboard", "Portfolio", "Analysis", "Logout"])

    # FIX USER_ID 🔥
    user_id = st.session_state.user
    if isinstance(user_id, tuple):
        user_id = user_id[0]

    # ---------------- LOGOUT ----------------
    if page == "Logout":
        st.session_state.user = None
        st.rerun()

    # ---------------- DASHBOARD ----------------
    if page == "Dashboard":
        st.title("📊 Market Overview")

        stock = st.selectbox("Select Stock", stocks_df["stock_name"], key="dashboard_stock")
        stock_id = int(stocks_df[stocks_df["stock_name"] == stock]["stock_id"].values[0])

        category = stocks_df[stocks_df["stock_name"] == stock]["category"].values[0]
        st.info(f"Category: {category}")

        df = pd.read_sql(
            "SELECT date, close_price FROM stock_prices WHERE stock_id=%s ORDER BY date",
            conn, params=[stock_id]
        )

        ind = pd.read_sql(
            "SELECT moving_avg FROM indicators WHERE stock_id=%s",
            conn, params=[stock_id]
        )

        if not df.empty:
            st.success(f"Live Price: ₹ {df['close_price'].iloc[-1]}")

            fig, ax = plt.subplots()
            ax.plot(df["date"], df["close_price"], label="Price")

            if not ind.empty:
                ma = ind["moving_avg"].values[0]
                ax.plot(df["date"], [ma]*len(df), linestyle="--", label="Moving Avg")

            ax.legend()
            plt.xticks(rotation=30)
            st.pyplot(fig)

    # ---------------- PORTFOLIO (FIXED) ----------------
    elif page == "Portfolio":
        st.title("💼 Portfolio")

        # ADD STOCK
        st.subheader("➕ Add Stock")

        stock_choice = st.selectbox(
            "Select Stock",
            stocks_df["stock_name"],
            key="portfolio_stock"
        )

        qty = st.number_input("Quantity", min_value=1)

        if st.button("Add to Portfolio"):
            stock_id = int(
                stocks_df[stocks_df["stock_name"] == stock_choice]["stock_id"].values[0]
            )

            cursor = conn.cursor()
            try:
                cursor.execute("""
                    INSERT INTO portfolio (user_id, stock_id, quantity)
                    VALUES (%s, %s, %s)
                """, (int(user_id), int(stock_id), int(qty)))

                st.success("Stock Added ✅")

            except Exception as e:
                st.error(f"Error: {e}")

        # TOTAL VALUE (FIXED)
        cursor = conn.cursor()
        cursor.execute("SELECT get_total_value(%s)", [int(user_id)])
        total = cursor.fetchone()[0] or 0

        st.success(f"Total: ₹ {total}")

        # PORTFOLIO TABLE (FIXED)
        df = pd.read_sql("""
            SELECT s.stock_name, p.quantity, p.investment_amount
            FROM portfolio p
            JOIN stocks s ON p.stock_id = s.stock_id
            WHERE p.user_id=%s
        """, conn, params=[int(user_id)])

        st.dataframe(df)

    # ---------------- ANALYSIS (UNCHANGED) ----------------
    elif page == "Analysis":
        st.title("📈 Analysis")

        stock = st.selectbox("Select Stock", stocks_df["stock_name"], key="analysis_stock")
        stock_id = int(stocks_df[stocks_df["stock_name"] == stock]["stock_id"].values[0])

        cursor = conn.cursor()

        cursor.callproc("stock_analysis", [stock_id])
        for r in cursor.stored_results():
            data = r.fetchone()
            st.success(f"High: {data[0]}")
            st.error(f"Low: {data[1]}")
            st.info(f"Average: {data[2]}")

        prices = pd.read_sql(
            "SELECT date, close_price FROM stock_prices WHERE stock_id=%s ORDER BY date",
            conn, params=[stock_id]
        )

        ind = pd.read_sql(
            "SELECT moving_avg FROM indicators WHERE stock_id=%s",
            conn, params=[stock_id]
        )

        if not prices.empty and not ind.empty:
            ma = ind["moving_avg"].values[0]

            prices["Signal"] = prices["close_price"].apply(
                lambda x: "BUY" if x > ma else "SELL"
            )

            st.subheader("📌 Buy/Sell Signals")
            st.dataframe(prices[["date", "close_price", "Signal"]])

    conn.close()