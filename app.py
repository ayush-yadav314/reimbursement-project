import json
import streamlit as st
from agent_core import BY_ID, evaluate, submit_claim

def signature(c):
    items = sorted((i["category"], i["amount"]) for i in c["items"])
    return (c["employee"].strip().lower(), c["start"], c["end"], items)

def find_duplicate(cid):
    for old_id, old in BY_ID.items():
        if old_id == cid:          # sirf pehle aaye claims se compare
            return None
        if signature(old) == signature(BY_ID[cid]):
            return old_id

def apply_duplicate_check(result):
    result["tools_used"].append("check_duplicate")
    old_id = find_duplicate(result["claim_id"])
    if old_id:
        result.update(decision="MANUAL_REVIEW", approved_amount=0,
                      deducted_amount=0, confidence=0.5,
                      explanation=f"MANUAL_REVIEW: possible duplicate of {old_id}.")
    return result

st.title("Travel Reimbursement Agent")

cid = st.selectbox("Claim chuno", list(BY_ID))
if st.button("Evaluate"):
    st.json(apply_duplicate_check(evaluate(cid)))

example = json.dumps(dict(BY_ID["CLM-003"], claim_id="CLM-NEW"), indent=2)
text = st.text_area("Naya claim (JSON)", value=example, height=300)
if st.button("Submit claim"):
    try:
        st.json(apply_duplicate_check(submit_claim(text)))
    except Exception as e:
        st.error(f"Invalid claim: {e}")