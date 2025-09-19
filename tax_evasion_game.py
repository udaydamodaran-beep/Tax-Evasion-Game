import streamlit as st
import pandas as pd
import os
import json
import random
from datetime import datetime

# ---------- Configuration / files ----------
HISTORY_CSV = "game_history.csv"
PARAMS_FILE = "game_params.json"

# --- Admin password setup (safe) ---
def get_admin_pw():
    # 1. Environment variable has top priority
    if os.environ.get("ADMIN_PW"):
        return os.environ.get("ADMIN_PW")
    # 2. Streamlit secrets (if running on Streamlit Cloud)
    try:
        if "admin_password" in st.secrets:
            return st.secrets["admin_password"]
    except Exception:
        # No secrets.toml locally, that's fine
        return None
    return None

ADMIN_PW = get_admin_pw()

# ---------- Utilities ----------
def load_params():
    if os.path.exists(PARAMS_FILE):
        with open(PARAMS_FILE, "r") as f:
            return json.load(f)
    # defaults
    params = {
        "initial_income": 10,
        "tax_rate": 30.0,           # percent
        "audit_prob": 0.20,         # fraction (hidden from students)
        "penalty_multiplier": 2.0
    }
    save_params(params)
    return params

def save_params(params):
    with open(PARAMS_FILE, "w") as f:
        json.dump(params, f)

def ensure_history():
    if not os.path.exists(HISTORY_CSV):
        df = pd.DataFrame(columns=[
            "Student", "Round", "ReportedIncome", "ReportedTax",
            "TrueTax", "EvadedTax", "Audited", "Penalty",
            "FinalTokens", "Timestamp"
        ])
        df.to_csv(HISTORY_CSV, index=False)

def append_history(record: dict):
    ensure_history()
    df = pd.read_csv(HISTORY_CSV)
    df = pd.concat([df, pd.DataFrame([record])], ignore_index=True)
    df.to_csv(HISTORY_CSV, index=False)

def read_history():
    ensure_history()
    return pd.read_csv(HISTORY_CSV)

# ---------- Page styling ----------
st.set_page_config(page_title="Tax Evasion: Pains & Gains", layout="centered")
st.markdown(
    """
    <style>
    .stApp {
      font-family: "Segoe UI", Roboto, "Helvetica Neue", Arial;
      color: #111827;
      background-color: #FAFBFC;
    }
    .title { font-size:34px; font-weight:600; color:#0f172a; }
    .muted { color: #475569; font-size:14px; }
    .card { padding: 14px; border-radius: 12px; background: white; box-shadow: 0 1px 3px rgba(15,23,42,0.06); margin-bottom: 12px; }
    .small-credit { color:#6b7280; font-size:12px; margin-top:20px; text-align:center; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------- Header ----------
st.markdown('<div class="title">Tax Evasion: Pains & Gains</div>', unsafe_allow_html=True)
st.write("")

# ---------- Load params ----------
params = load_params()
ensure_history()

# ---------- Admin area (password protected) ----------
if "admin_authenticated" not in st.session_state:
    st.session_state.admin_authenticated = False

with st.expander("Instructor / Admin (password protected)", expanded=False):
    if not st.session_state.admin_authenticated:
        st.write("Instructor login")
        input_pw = st.text_input("Admin password", type="password", key="admin_pw_input")
        if st.button("Login as instructor"):
            if ADMIN_PW:
                if input_pw == ADMIN_PW:
                    st.session_state.admin_authenticated = True
                    st.success("Logged in as instructor.")
                else:
                    st.error("Incorrect password.")
            else:
                if st.checkbox("I understand this is insecure (local demo only)"):
                    st.session_state.admin_authenticated = True
                    st.success("Instructor session authenticated for this run (no persistent password).")
                else:
                    st.error("No password configured. Set ADMIN_PW env var or secrets for secure mode.")

    if st.session_state.admin_authenticated:
        st.subheader("Instructor controls")
        c1, c2 = st.columns(2)
        with c1:
            initial_income = st.number_input("Income per student (tokens)", 1, 100, int(params["initial_income"]))
            tax_rate = st.slider("Tax rate (%)", 0, 100, int(params["tax_rate"]))
        with c2:
            audit_prob_pct = st.slider("Audit probability (%) — hidden from students", 0, 100, int(params["audit_prob"]*100))
            penalty_multiplier = st.number_input("Penalty multiplier (on evaded tax)", 1.0, 10.0, float(params["penalty_multiplier"]))

        if st.button("Save parameters"):
            params["initial_income"] = int(initial_income)
            params["tax_rate"] = float(tax_rate)
            params["audit_prob"] = float(audit_prob_pct)/100
            params["penalty_multiplier"] = float(penalty_multiplier)
            save_params(params)
            st.success("Parameters saved.")

        st.write("---")
        hist_df = read_history()
        st.dataframe(hist_df, use_container_width=True)
        st.download_button("Download full history (CSV)", hist_df.to_csv(index=False).encode(), file_name="tax_game_history.csv", mime="text/csv")

# ---------- Student area ----------
st.subheader("Student Play Area")

initial_income = int(params["initial_income"])
tax_rate = float(params["tax_rate"])
penalty_multiplier = float(params["penalty_multiplier"])
audit_prob = float(params["audit_prob"])

st.write(f"You are given {initial_income} tokens as representation of your income. You must report your income each round. The tax rate is {tax_rate:.0f}%. If caught cheating you must pay the evaded tax × {penalty_multiplier}.")
st.markdown("<div class='muted'>You will now play three rounds.</div>", unsafe_allow_html=True)

student_name = st.text_input("Your name")
hist = read_history()
rounds_played = hist[hist["Student"]==student_name]["Round"].max() if student_name in hist["Student"].values else 0
st.markdown(f"**Round:** {rounds_played+1 if student_name else '-'} / 3")

reported_income = st.slider("Reported income", 0, initial_income, initial_income)

if st.button("Submit report"):
    if not student_name:
        st.warning("Please enter your name.")
    elif rounds_played >= 3:
        st.error("You already played 3 rounds.")
    else:
        true_tax = (tax_rate/100)*initial_income
        reported_tax = (tax_rate/100)*reported_income
        evaded_tax = true_tax - reported_tax
        audited = random.random() < audit_prob
        penalty = penalty_multiplier * evaded_tax if audited and evaded_tax>0 else 0
        final_tokens = initial_income - reported_tax - penalty
        record = {
            "Student": student_name,
            "Round": rounds_played+1,
            "ReportedIncome": reported_income,
            "ReportedTax": round(reported_tax,2),
            "TrueTax": round(true_tax,2),
            "EvadedTax": round(evaded_tax,2),
            "Audited": "Yes" if audited else "No",
            "Penalty": round(penalty,2),
            "FinalTokens": round(final_tokens,2),
            "Timestamp": datetime.utcnow().isoformat()
        }
        append_history(record)
        st.success(f"Round {rounds_played+1} recorded. You kept {final_tokens} tokens.")

# ---------- Game history for this student ----------
if student_name:
    st.subheader("Your Game History")
    hist_df = read_history()
    user_df = hist_df[hist_df["Student"]==student_name]
    if user_df.empty:
        st.info("No plays yet.")
    else:
        display_df = user_df[["Timestamp","Round","ReportedIncome","ReportedTax","Audited","Penalty","FinalTokens"]].copy()
        st.dataframe(display_df, use_container_width=True)

# ---------- Footer ----------
st.markdown('<div class="small-credit">Developed by Uday Damodaran solely for pedagogical purposes</div>', unsafe_allow_html=True)
