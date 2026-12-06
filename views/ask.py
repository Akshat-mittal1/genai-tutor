import re

import streamlit as st

from tutor import ui
from tutor.engine import LEVELS, MODES, REFUSAL
from tutor.errors import TutorError

ui.header("Ask Tutor", "Answers from your notes and the web, fact-checked before you see them")

left, right = st.columns(2)
level = left.radio("Explanation level", list(LEVELS), index=1, horizontal=True)
mode = right.selectbox("Where to search", MODES)


def show(answer):
    for warning in answer.warnings:
        st.warning(warning)
    if not answer.claims:
        st.info(f"{REFUSAL} Try rewording the question, adding notes or using web search.")
        return
    st.caption("🌐 Web search used" if answer.used_web else "📄 Answered from your notes")
    ui.show_claims(answer.claims, answer.sources)
    if answer.removed:
        st.caption(f"{answer.removed} unsupported point(s) were removed by the fact check.")
    ui.show_evidence(answer.claims, answer.sources)


for past in st.session_state.chat:
    with st.chat_message("user"):
        st.markdown(ui.safe(past.question))
    with st.chat_message("assistant", avatar="🎓"):
        show(past)

if st.session_state.chat and st.button("Clear chat"):
    st.session_state.chat = []
    st.rerun()

question = st.chat_input("Ask about any topic from your syllabus or notes", max_chars=600)
if question:
    with st.chat_message("user"):
        st.markdown(ui.safe(question))
    # A follow-up like "how does it work?" needs the earlier question for searching.
    hint = ""
    if st.session_state.chat and re.search(r"\b(it|its|this|that|they|them|these|those)\b",
                                           question, re.IGNORECASE):
        hint = st.session_state.chat[-1].question
    with st.chat_message("assistant", avatar="🎓"):
        try:
            with st.spinner("Searching, answering and checking facts..."):
                answer = ui.get_tutor().ask(question, level, mode, previous=hint)
            answer.question = question
            st.session_state.chat.append(answer)
            show(answer)
        except TutorError as exc:
            st.error(str(exc))

st.caption("The fact check reduces mistakes but cannot remove them all. Verify important facts.")
