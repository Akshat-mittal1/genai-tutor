import streamlit as st

from tutor import ui
from tutor.engine import REFUSAL
from tutor.errors import TutorError

ui.header("Summarise", "Key points, important terms and a short recap")

library = st.session_state.library
choice = st.radio("Summarise from", ["A topic", "Pages of my notes"], horizontal=True)

if choice == "Pages of my notes":
    if not library.files:
        st.info("Upload a PDF on the Upload screen first.")
        st.stop()
    name = st.selectbox("File", list(library.files))
    numbers = [page for page, _ in library.files[name]]
    left, right = st.columns(2)
    first = left.number_input("From page", numbers[0], numbers[-1], numbers[0], key=f"first_{name}")
    last = right.number_input("To page", numbers[0], numbers[-1], min(numbers[-1], numbers[0] + 3),
                              key=f"last_{name}")
    ready = first <= last
    if not ready:
        st.warning("'From page' must not be after 'To page'.")
else:
    topic, unit = ui.topic_picker("summary")
    ready = bool(topic)

if st.button("Summarise", type="primary", disabled=not ready):
    st.session_state.pop("summary", None)
    try:
        with st.spinner("Summarising and checking facts..."):
            tutor = ui.get_tutor()
            warnings = []
            if choice == "Pages of my notes":
                sources, skipped = library.page_sources(name, first, last)
                subject = f"{name}, pages {first} to {last}"
                if skipped:
                    warnings.append(f"Size limit reached: pages {skipped[0]} to {skipped[-1]} were not "
                                    "included. Summarise them separately.")
                elif sources and sum(len(s.text) for s in sources) >= 10_000:
                    warnings.append("A very long page was shortened to fit the free limit.")
            else:
                sources, warnings = tutor.topic_sources(topic, ui.search_query(topic, unit))
                subject = topic
            result = tutor.summarise(sources, subject)
            st.session_state.summary = {**result, "subject": subject, "warnings": warnings}
    except TutorError as exc:
        st.error(str(exc))

summary = st.session_state.get("summary")
if summary:
    st.subheader(ui.safe(summary["subject"]))
    for warning in summary["warnings"]:
        st.warning(warning)
    if not summary["claims"]:
        st.info(f"{REFUSAL} Try another topic or page range.")
    else:
        headings = {"key_points": "Key points", "terms": "Important terms", "recap": "Quick recap"}
        for section, heading in headings.items():
            claims = [c for c in summary["claims"] if c.section == section]
            if claims:
                with st.container(border=True):
                    st.markdown(f"#### {heading}")
                    ui.show_claims(claims, summary["sources"])
        if summary["removed"]:
            st.caption(f"{summary['removed']} unsupported point(s) were removed by the fact check.")
        ui.show_evidence(summary["claims"], summary["sources"])
        text = "\n".join([summary["subject"], ""] + [
            f"- [{headings[c.section]}] {c.text}" for c in summary["claims"]])
        st.download_button("Download summary", text, "summary.txt")
