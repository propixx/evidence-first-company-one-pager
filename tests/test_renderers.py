from io import BytesIO

from pypdf import PdfReader

from evidence_onepager.renderers import render_pdf, select_pdf_facts


def test_pdf_is_one_page_and_contains_all_selected_source_links(microsoft_profile):
    pdf_bytes = render_pdf(microsoft_profile)
    reader = PdfReader(BytesIO(pdf_bytes))
    assert len(reader.pages) == 1

    annotations = reader.pages[0].get("/Annots", [])
    uris = {
        annotation.get_object().get("/A", {}).get("/URI")
        for annotation in annotations
        if annotation.get_object().get("/A")
    }
    selected_ids = {
        source_id
        for fact in select_pdf_facts(microsoft_profile)
        for source_id in fact.source_ids
    }
    expected_urls = {
        source.url for source in microsoft_profile.sources if source.id in selected_ids
    }
    assert expected_urls <= uris

