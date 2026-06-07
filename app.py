from __future__ import annotations

import re

import streamlit as st

from evidence_onepager.identity import IdentityAmbiguousError
from evidence_onepager.pipeline import generate_company_profile
from evidence_onepager.renderers import render_json, render_markdown, render_pdf


st.set_page_config(
    page_title="Evidence-First Company One-Pager",
    layout="wide",
)

st.title("Evidence-First Company One-Pager")
st.caption(
    "A deterministic, no-LLM baseline. Every displayed claim carries a public citation; "
    "unsupported information stays unsupported."
)


@st.cache_data(ttl=3600, show_spinner=False)
def generate(name: str, website: str | None):
    return generate_company_profile(name, website)


with st.form("company_form"):
    company = st.text_input("Company name", placeholder="Microsoft")
    website = st.text_input(
        "Official website (optional)",
        placeholder="https://www.microsoft.com/",
        help="Supplying the official URL is the safest way to disambiguate names.",
    )
    submitted = st.form_submit_button("Generate cited one-pager", type="primary")

if submitted:
    if not company.strip():
        st.error("Company name is required.")
        st.stop()
    with st.spinner("Collecting and reconciling public evidence..."):
        try:
            profile = generate(company.strip(), website.strip() or None)
        except IdentityAmbiguousError as exc:
            st.error(str(exc))
            st.stop()
        except Exception as exc:
            st.error(f"Generation failed safely: {exc}")
            st.stop()

    st.success(f"Resolved identity: {profile.resolved_name}")
    metric_a, metric_b, metric_c = st.columns(3)
    metric_a.metric("Core evidence coverage", f"{profile.coverage_score}%")
    metric_b.metric("Supported facts", len(profile.facts))
    metric_c.metric("Sources retained", len(profile.sources))

    overview = profile.fact("overview") or profile.fact("official_description")
    if overview:
        st.subheader("Overview")
        st.write(overview.value)

    st.subheader("Evidence table")
    rows = [
        {
            "Field": fact.label,
            "Value": fact.value,
            "Confidence": f"{fact.confidence:.2f}",
            "Status": fact.status,
            "Citations": ", ".join(fact.source_ids),
        }
        for fact in profile.facts
    ]
    st.dataframe(rows, width="stretch", hide_index=True)

    left, right = st.columns(2)
    with left:
        st.subheader("Unsupported fields")
        if profile.unsupported_fields:
            for field in profile.unsupported_fields:
                st.warning(f"{field}: Not verifiable from available sources.")
        else:
            st.info("No required fields are unsupported.")
    with right:
        st.subheader("Collection warnings")
        if profile.warnings:
            for warning in profile.warnings:
                st.info(warning)
        else:
            st.info("No collection warnings.")

    st.subheader("Sources")
    for source in profile.sources:
        st.markdown(
            f"- [{source.title}]({source.url}) "
            f"`{source.source_type}` - retrieved {source.retrieved_at}"
        )

    slug = re.sub(r"[^a-z0-9]+", "-", profile.resolved_name.casefold()).strip("-")
    pdf = render_pdf(profile)
    markdown = render_markdown(profile)
    evidence_json = render_json(profile)
    download_a, download_b, download_c = st.columns(3)
    download_a.download_button(
        "Download one-page PDF",
        data=pdf,
        file_name=f"{slug}-one-pager.pdf",
        mime="application/pdf",
        width="stretch",
    )
    download_b.download_button(
        "Download Markdown",
        data=markdown,
        file_name=f"{slug}-evidence.md",
        mime="text/markdown",
        width="stretch",
    )
    download_c.download_button(
        "Download evidence JSON",
        data=evidence_json,
        file_name=f"{slug}-evidence.json",
        mime="application/json",
        width="stretch",
    )
