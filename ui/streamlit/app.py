import os

import httpx
import streamlit as st

_default_api = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000")
API_BASE = st.sidebar.text_input("API URL", _default_api)
tab1, tab2, tab3, tab4 = st.tabs(["Patient intake", "Document OCR", "Match JSON", "HITL approve"])

with tab1:
    st.title("Healthcare Care Copilot")
    st.caption("Care navigation — not a medical diagnosis.")
    complaint = st.text_area("Care need", "Knee pain for 3 months, need orthopedist")
    pincode = st.text_input("Pincode", "411057")
    radius = st.slider("Max radius (km)", 5.0, 50.0, 15.0)
    bmin = st.number_input("Budget min (₹)", 0, 5000, 300)
    bmax = st.number_input("Budget max (₹)", 100, 10000, 800)
    insurer = st.text_input("Insurer", "STAR")
    preference = st.selectbox("Preference", ["balanced", "cheapest", "nearest"])
    relax = st.checkbox("Allow relax budget/radius if no match", value=False)
    referral = st.file_uploader("Referral PDF (optional)", type="pdf")
    if st.button("Submit care request"):
        files = {}
        data = {
            "complaint_text": complaint,
            "pincode": pincode,
            "max_radius_km": str(radius),
            "budget_consult_min_inr": str(bmin),
            "budget_consult_max_inr": str(bmax),
            "insurer_code": insurer,
            "preference": preference,
            "relax_consent": str(relax).lower(),
        }
        if referral is not None:
            files["referral_pdf"] = (referral.name, referral.getvalue(), "application/pdf")
        r = httpx.post(f"{API_BASE}/v1/care-requests", data=data, files=files or None, timeout=90.0)
        st.json(r.json() if r.status_code == 200 else {"error": r.text})

with tab2:
    st.subheader("Referral document (PDF / image)")
    doc = st.file_uploader("Upload referral", type=["pdf", "png", "jpg", "jpeg"], key="doc_ocr")
    async_proc = st.checkbox("Process in background (requires Redis + Celery)", value=False)
    if st.button("Upload & extract") and doc is not None:
        files = {"file": (doc.name, doc.getvalue(), doc.type or "application/octet-stream")}
        r = httpx.post(
            f"{API_BASE}/v1/documents",
            files=files,
            data={"async_process": str(async_proc).lower()},
            timeout=120.0,
        )
        if r.status_code == 200:
            job = r.json()
            st.session_state["last_doc_job"] = job["job_id"]
            st.json(job)
        else:
            st.error(r.text)
    job_id = st.text_input("Document job ID", value=st.session_state.get("last_doc_job", ""))
    if st.button("Refresh job") and job_id:
        r = httpx.get(f"{API_BASE}/v1/documents/{job_id}", timeout=30.0)
        st.json(r.json() if r.status_code == 200 else {"error": r.text})
    st.caption("After review, submit care request from document via API POST /v1/documents/{id}/submit-care-request")

with tab3:
    if st.button("Run sample match"):
        payload = {
            "complaint_text": "Knee pain",
            "pincode": "411057",
            "max_radius_km": 15,
            "budget_consult_min_inr": 300,
            "budget_consult_max_inr": 800,
            "insurer_code": "STAR",
            "preference": "balanced",
        }
        r = httpx.post(f"{API_BASE}/v1/match", json=payload, timeout=300.0)
        if r.status_code == 200:
            data = r.json()
            st.json(data)
            pid = data.get("proposal_id")
            if pid:
                for fmt in ("markdown", "pdf"):
                    link = f"{API_BASE}/v1/proposals/{pid}/{fmt}"
                    st.markdown(f"[Proposal {fmt}]({link})")

with tab4:
    pid = st.text_input("Proposal ID to approve")
    approver = st.text_input("Coordinator name", "coordinator")
    if st.button("Approve proposal") and pid:
        r = httpx.post(
            f"{API_BASE}/v1/proposals/{pid}/approve",
            params={"approved_by": approver},
            timeout=30.0,
        )
        st.json(r.json() if r.status_code == 200 else {"error": r.text})