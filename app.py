"""MoneyMind AI — Streamlit interface. Run: streamlit run app.py"""

import pandas as pd
import streamlit as st

from moneymind import CATEGORIES, tools
from moneymind.agent import MoneyAgent
from moneymind.categorize import categorize
from moneymind.llm import get_model, has_key
from moneymind.loader import LoaderError, load_expenses

st.set_page_config(page_title="MoneyMind AI", page_icon="💸", layout="wide")
st.title("💸 MoneyMind AI")
st.caption("Personal finance assistant for students: categories, month-end forecast, questions about your money.")

with st.sidebar:
    st.header("1. Upload expenses")
    file = st.file_uploader("CSV or Excel (date, description, amount)", type=["csv", "xlsx", "xls"])
    use_sample = st.checkbox("Use sample data (data/november_2026.csv)", value=file is None)
    use_llm = st.toggle("Categorize with AI", value=has_key(), disabled=not has_key(),
                        help="Without OPENROUTER_API_KEY, keyword rules are used.")
    st.caption(f"Model: `{get_model()}`" if has_key() else "⚠️ OPENROUTER_API_KEY not set: AI chat is off.")


@st.cache_data(show_spinner="Categorizing…")
def prepare(data: bytes | None, name: str | None, sample: bool, llm: bool) -> pd.DataFrame:
    df = load_expenses("data/november_2026.csv") if sample else load_expenses(data, filename=name)
    return categorize(df, use_llm=llm)


if file is None and not use_sample:
    st.info("Upload a file or tick «Use sample data» in the sidebar.")
    st.stop()

try:
    df = prepare(file.getvalue() if file and not use_sample else None,
                 file.name if file and not use_sample else None, use_sample, use_llm)
except LoaderError as e:
    st.error(str(e))
    st.stop()

# reset the agent when the data changes
key = (file.name if file else "sample", use_sample, use_llm, len(df))
if st.session_state.get("data_key") != key:
    st.session_state.data_key = key
    st.session_state.agent = MoneyAgent(df) if has_key() else None
    st.session_state.chat = []

tab_dash, tab_chat, tab_data = st.tabs(["📊 Dashboard", "💬 Ask the agent", "🧾 Transactions"])

with tab_dash:
    p = tools.period(df)
    fc = tools.forecast_month_end(df)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Spent", f"{tools.total_spent(df):,.0f} ₸")
    c2.metric("Per day", f"{tools.daily_average(df):,.0f} ₸")
    c3.metric(f"Forecast for {fc['month']}", f"{fc['forecast_total']:,.0f} ₸")
    c4.metric("Days left in month", fc["days_left"])
    st.caption(f"Period: {p['first']} – {p['last']} ({p['days']} days)")

    by_cat = pd.Series(tools.spending_by_category(df), name="₸")
    left, right = st.columns([3, 2])
    left.subheader("Spending by category")
    left.bar_chart(by_cat)
    right.subheader("Largest expenses")
    right.dataframe(pd.DataFrame(tools.top_expenses(df, 7)), hide_index=True)

    st.subheader("Spending per day")
    st.line_chart(df.groupby(df["date"].dt.date)["amount"].sum())

    st.subheader("Savings plan")
    target = st.number_input("How much do you want to save per month (₸)?", min_value=0, value=20000, step=5000)
    plan = tools.savings_plan(df, target)
    if plan["cuts"]:
        st.dataframe(pd.DataFrame({"category": list(plan["cuts"]), "cut per month, ₸": list(plan["cuts"].values())}),
                     hide_index=True)
        if not plan["reachable"]:
            st.warning(f"Only {plan['achieved']:,.0f} ₸ can be saved by cutting non-essential spending by at most half.")

with tab_chat:
    agent = st.session_state.agent
    if agent is None:
        st.warning("Set OPENROUTER_API_KEY in .env to talk to the agent.")
    else:
        st.caption("Examples: «If I spend 3,000 tenge per day, how much will I have left from 50,000?» · "
                   "«На что я трачу больше всего?» · «Ай соңына дейін қанша жұмсаймын?»")
        for role, text, calls in st.session_state.chat:
            with st.chat_message(role):
                st.markdown(text)
                if calls:
                    with st.expander(f"🔧 {len(calls)} tool call(s)"):
                        st.json(calls)
        if q := st.chat_input("Ask about your money"):
            st.session_state.chat.append(("user", q, None))
            with st.chat_message("user"):
                st.markdown(q)
            with st.chat_message("assistant"), st.spinner("Thinking…"):
                try:
                    res = agent.ask(q)
                    text, calls = res.answer, res.tool_calls
                except Exception as e:  # rate limit, network, bad model
                    text, calls = f"⚠️ Error from the model: {e}", []
                st.markdown(text)
                if calls:
                    with st.expander(f"🔧 {len(calls)} tool call(s)"):
                        st.json(calls)
            st.session_state.chat.append(("assistant", text, calls))

with tab_data:
    st.caption("You can correct a category here and download the corrected table (the dashboard uses the original).")
    edited = st.data_editor(df, hide_index=True, column_config={
        "category": st.column_config.SelectboxColumn(options=CATEGORIES)}, disabled=["date", "description", "amount"])
    st.download_button("Download categorized CSV", edited.to_csv(index=False).encode("utf-8"), "categorized.csv")
