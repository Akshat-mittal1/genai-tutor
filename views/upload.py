import streamlit as st

from tutor import ui
from tutor.errors import TutorError
from tutor.sources import open_pdf, read_pdf
from tutor.syllabus import extract_syllabus, parse_outline, to_outline

ui.header("GenAI Personalized Tutor", "Add your own syllabus and notes to start learning")

# ---------- 1. Syllabus ----------
st.subheader("1. Your syllabus")
st.session_state.setdefault("outline_box", to_outline(st.session_state.syllabus))
st.session_state.setdefault("subject_box", st.session_state.subject)

pdf = st.file_uploader("Syllabus PDF (optional: you can type the topics instead)", type="pdf")
if pdf:
    try:
        total = len(open_pdf(pdf.getvalue()).pages)
        st.caption(f"This PDF has {total} pages. Choose only the pages with your subject's syllabus, "
                   "using the page numbers shown by your PDF viewer.")
        left, right = st.columns(2)
        first = left.number_input("From page", 1, total, 1, key=f"syl_first_{pdf.file_id}")
        last = right.number_input("To page", 1, total, min(total, 3), key=f"syl_last_{pdf.file_id}")
        if st.button("Extract topics", disabled=first > last):
            if last - first >= 15:
                raise TutorError("Choose 15 pages or fewer.")
            with st.spinner("Reading your syllabus..."):
                text = "\n".join(t for _, t in read_pdf(pdf.getvalue(), first, last))
                found, dropped = extract_syllabus(ui.get_tutor().llm, text)
            st.session_state.outline_box = to_outline(found)
            st.success("Topics extracted. Check them below, then click Save syllabus.")
            if dropped:
                st.caption(f"{dropped} item(s) not found word for word in your PDF were left out.")
    except TutorError as exc:
        st.error(str(exc))

st.text_input("Subject name (improves web search)", key="subject_box", max_chars=80,
              placeholder="Your subject's name")
st.text_area("Topics: one unit per line (check and edit)", key="outline_box", height=180,
             placeholder="Unit 1: first topic, second topic\nUnit 2: third topic, fourth topic")
if st.button("Save syllabus", type="primary"):
    parsed = parse_outline(st.session_state.outline_box)
    if parsed:
        ui.save_syllabus(parsed, st.session_state.subject_box)
        st.success("Syllabus saved.")
    else:
        st.warning("Type at least one topic first.")

if st.session_state.syllabus:
    units = st.session_state.syllabus
    st.markdown(f"**Saved:** {len(units)} unit(s), {sum(map(len, units.values()))} topic(s)")
    for unit, names in units.items():
        with st.expander(ui.safe(unit)):
            for name in names:
                st.markdown(f"- {ui.safe(name)}")
    if st.button("Remove syllabus"):
        ui.save_syllabus({}, "")
        del st.session_state["outline_box"], st.session_state["subject_box"]
        st.rerun()

# ---------- 2. Notes ----------
st.subheader("2. Your notes (optional)")
library = st.session_state.library
files = st.file_uploader("Notes PDFs with selectable text (up to 50 MB each)", type="pdf",
                         accept_multiple_files=True)
if st.button("Add to my library", disabled=not files):
    for file in files:
        try:
            with st.spinner(f"Reading {file.name}..."):
                count = library.add_pdf(file.name, file.getvalue())
            st.success(f"Added {ui.safe(file.name)} ({count} pages with text)")
        except TutorError as exc:
            st.error(f"{ui.safe(file.name)}: {exc}")

if library.files:
    st.markdown("**In your library**")
    for name, pages in library.files.items():
        st.markdown(f"📄 {ui.safe(name)}: {len(pages)} pages")
    if st.button("Remove all files"):
        library.clear()
        st.rerun()
else:
    st.info("No notes yet. You can still use Smart mode, which searches the web.")

st.caption("Parts of your syllabus and notes are sent to the Groq AI service. "
           "Do not upload private or sensitive documents.")
