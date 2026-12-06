# GenAI Personalized Intelligent Tutoring System. Start with run.bat.
import streamlit as st

from tutor import ui

st.set_page_config(page_title="GenAI Tutor", page_icon="🎓", layout="centered")
ui.init_state()

pages = [
    st.Page("views/upload.py", title="Upload", icon="📤", default=True),
    st.Page("views/ask.py", title="Ask Tutor", icon="💬"),
    st.Page("views/summarise.py", title="Summarise", icon="📝"),
    st.Page("views/quiz.py", title="Quiz", icon="🧠"),
    st.Page("views/progress.py", title="My Progress", icon="📈"),
]
navigation = st.navigation(pages)
ui.sidebar_keys()
navigation.run()
