import json
from datetime import date
from html import escape

import altair as alt
import pandas as pd
import streamlit as st

from agent_core import AUDIT, BY_ID, POLICY, evaluate, rules_decision, submit_claim

st.set_page_config(page_title="Claim Desk", page_icon="🧾", layout="wide")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@500;800&display=swap');
h1, h2, h3, .hero, .slip {font-family: 'Bricolage Grotesque', sans-serif;}
.hero {background: #12355B; color: #fff; padding: 28px 32px; border-radius: 6px 6px 24px 6px;}
.hero b {font-size: 2.4rem; display: block;}
.slip {background: #FFFDF5; color: #1b1b1b; padding: 24px; margin: 12px 0;
       border-top: 6px dashed #12355B; border-bottom: 6px dashed #12355B;}
.stamp {display: inline-block; border: 4px double; padding: 6px 16px; font-size: 1.5rem;
        font-weight: 800; transform: rotate(-3deg);}
.row {display: flex; gap: 32px; flex-wrap: wrap; margin-top: 18px;}
.row span {font-size: 1.8rem; font-weight: 800; display: block;}
.stButton button {background: #12355B; color: #fff; font-weight: 700; padding: .5rem 1.4rem;}
.hero {background: linear-gradient(120deg, #0B2341, #1D5C7A 60%, #137A4B);
       box-shadow: 0 12px 30px rgba(18,53,91,.35);}
.stamp {animation: slam .45s cubic-bezier(.2,1.4,.4,1) both;}
@keyframes slam {from {opacity: 0; transform: scale(2.6) rotate(-18deg);}
                 to {opacity: 1; transform: scale(1) rotate(-3deg);}}
.chip {display: inline-block; border: 2px solid #137A4B; border-radius: 4px;
       padding: 4px 10px; margin: 4px 6px 4px 0; font-weight: 700;}
@media (prefers-reduced-motion: reduce) {.stamp {animation: none;}}
</style>""", unsafe_allow_html=True)

LOOK = {"APPROVE": ("#137A4B", "Approved"), "PARTIAL_APPROVE": ("#A85D00", "Partly approved"),
        "REJECT": ("#B3261E", "Rejected"), "MANUAL_REVIEW": ("#5B3FA8", "Needs review")}


def check_duplicate(result):
    def signature(c):
        items = sorted((i["category"], i["amount"]) for i in c["items"])
        return (c["employee"].strip().lower(), c["start"], c["end"], items)

    cid = result["claim_id"]
    result["tools_used"].append("check_duplicate")
    for old_id, old in BY_ID.items():
        if old_id == cid:
            break
        if signature(old) == signature(BY_ID[cid]):
            result.update(decision="MANUAL_REVIEW", approved_amount=0, deducted_amount=0,
                          confidence=0.5, explanation=f"Possible duplicate of {old_id}.")
            break
    return result


def show(r):
    color, label = LOOK[r["decision"]]
    st.markdown(f"""<div class="slip">
<div class="stamp" style="color:{color}">{label}</div>
<div class="row"><div>Claim<span>{escape(r['claim_id'])}</span></div>
<div>Approved<span>${r['approved_amount']:,.2f}</span></div>
<div>Deducted<span>${r['deducted_amount']:,.2f}</span></div>
<div>Confidence<span>{r['confidence']:.0%}</span></div></div></div>""", unsafe_allow_html=True)
    if r["decision"] == "APPROVE":
        st.balloons()
    st.subheader("How the agent got here")
    st.markdown("".join(f'<span class="chip">{i}. {escape(t)}</span>'
                        for i, t in enumerate(r["tools_used"], 1)), unsafe_allow_html=True)
    trail = AUDIT.get(r["claim_id"], {})
    st.write("**Gemini review:**", trail.get("llm", "not used"))
    with st.expander("Policy rules retrieved by RAG"):
        for ref in trail.get("retrieved", []):
            st.write(f"**{ref}**: {POLICY[ref]}")
    st.info(r["explanation"].replace("$", "\\$"))
    st.write("**Policy rules:**", ", ".join(r["policy_refs"]) or "None")
    if r["missing_docs"]:
        st.warning("Missing receipts: " + ", ".join(r["missing_docs"]))
    with st.expander("Tools used and full JSON"):
        st.json(r)


with st.sidebar:
    st.header("How it works")
    st.write("Python checks receipts, limits and dates. RAG finds the matching rules. "
             "Gemini reviews and explains, and can only send a claim to a person.")
    st.header("Daily limits")
    st.write("Meals: 75 USD\n\nLodging: 200 USD a night\n\nTransport: 50 USD")

st.markdown('<div class="hero"><b>Claim Desk</b>Check travel claims against company policy.</div>',
            unsafe_allow_html=True)
check, new, board = st.tabs(["Check a claim", "New claim", "Dashboard"])

with check:
    cid = st.selectbox("Claim", list(BY_ID), format_func=lambda x: f"{x}: {BY_ID[x]['purpose']}")
    st.dataframe(pd.DataFrame(BY_ID[cid]["items"]), hide_index=True, use_container_width=True)
    if st.button("Check claim"):
        with st.spinner("Checking policy..."):
            show(check_duplicate(evaluate(cid)))

with new:
    left, right = st.columns(2)
    claim_id = left.text_input("Claim ID", "CLM-NEW")
    employee = right.text_input("Employee", "R. Sharma")
    purpose = st.text_input("Business purpose", "Client site visit")
    a, b, c = st.columns(3)
    start = a.date_input("Trip start", date(2026, 6, 8))
    end = b.date_input("Trip end", date(2026, 6, 10))
    submitted = c.date_input("Submitted on", date(2026, 6, 22))
    st.caption("Units means nights for lodging, days for meals and transport.")
    blank = pd.DataFrame([{"category": "meals", "description": "Meals",
                           "amount": 140.0, "receipt": True, "units": 2}])
    items = st.data_editor(blank, num_rows="dynamic", use_container_width=True, column_config={
        "category": st.column_config.SelectboxColumn(options=[
            "airfare", "lodging", "meals", "ground_transport", "conference_fees",
            "alcohol", "minibar", "spa", "entertainment"]),
        "receipt": st.column_config.CheckboxColumn(default=False),
        "units": st.column_config.NumberColumn(min_value=1, step=1, default=1)})
    if st.button("Submit claim"):
        claim = dict(claim_id=claim_id.strip(), employee=employee, purpose=purpose,
                     start=str(start), end=str(end), submitted=str(submitted),
                     items=json.loads(items.to_json(orient="records")))
        try:
            with st.spinner("Checking policy..."):
                show(check_duplicate(submit_claim(json.dumps(claim))))
        except Exception as e:
            st.error(f"Fix the claim and submit again. {e}")

with board:
    df = pd.DataFrame([check_duplicate(rules_decision(x)) for x in BY_ID])
    m = st.columns(4)
    m[0].metric("Claims", len(df))
    m[1].metric("Approved", f"${df.approved_amount.sum():,.0f}")
    m[2].metric("Deducted", f"${df.deducted_amount.sum():,.0f}")
    m[3].metric("Need review", int((df.decision == "MANUAL_REVIEW").sum()))
    st.subheader("Decisions")
    counts = df.decision.value_counts().rename_axis("decision").reset_index(name="claims")
    st.altair_chart(alt.Chart(counts).mark_arc(innerRadius=70).encode(
        theta="claims", tooltip=["decision", "claims"],
        color=alt.Color("decision", scale=alt.Scale(
            domain=list(LOOK), range=[v[0] for v in LOOK.values()]))),
        use_container_width=True)
    st.subheader("Amounts by claim")
    st.bar_chart(df.set_index("claim_id")[["approved_amount", "deducted_amount"]])
    st.caption("Dashboard uses the Python rules only, so it does not use your Gemini quota.")