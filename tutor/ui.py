"""Shared interface pieces used by all screens."""
import re

import streamlit as st

from . import config
from .engine import Tutor, web_query
from .llm import GroqLLM
from .progress import Progress
from .sources import NoteLibrary, Source, WebSearcher
from .syllabus import CUSTOM_UNIT

CSS = """
<style>
.block-container {max-width: 960px; padding-top: 3rem;}
.hero {background: linear-gradient(120deg, #0F172A, #4338CA); border-radius: 14px;
       padding: 22px 26px; margin-bottom: 20px;}
.hero h1 {color: #FFFFFF; font-size: 1.7rem; margin: 0; padding: 0;}
.hero p {color: #E0E7FF; margin: 6px 0 0 0;}
</style>
"""


def init_state() -> None:
    config.load_keys()
    st.session_state.setdefault("library", NoteLibrary())
    st.session_state.setdefault("progress", Progress())
    st.session_state.setdefault("chat", [])
    st.session_state.setdefault("syllabus", {})      # filled only by the user
    st.session_state.setdefault("subject", "")


def get_tutor() -> Tutor:
    # Tests can place fake services in session_state to run without internet.
    llm = st.session_state.get("fake_llm") or GroqLLM(
        config.get_setting("GROQ_API_KEY"),
        config.get_setting("MAIN_MODEL", config.DEFAULT_MAIN_MODEL),
        config.get_setting("CHECKER_MODEL", config.DEFAULT_CHECKER_MODEL))
    searcher = st.session_state.get("fake_searcher") or WebSearcher(config.get_setting("TAVILY_API_KEY"))
    return Tutor(llm, searcher, st.session_state.library)


def header(title: str, subtitle: str) -> None:
    st.html(CSS)
    st.html(f'<div class="hero"><h1>{title}</h1><p>{subtitle}</p></div>')


def safe(text: str) -> str:
    """Show AI and web text as plain text, so it cannot inject links or images."""
    return re.sub(r"([\\`*_\[\]<>#|~$!])", r"\\\1", " ".join(str(text).split()))


def source_link(source: Source) -> str:
    if source.kind == "web":
        url = source.url.replace("(", "%28").replace(")", "%29").replace(" ", "%20")
        return f"🌐 [{safe(source.label)}]({url})"
    return f"📄 {safe(source.label)}"


def show_claims(claims, sources: list[Source]) -> None:
    """List verified points, numbering only the sources that were actually used."""
    by_id = {s.id: s for s in sources}
    order: dict[str, int] = {}
    for claim in claims:
        marks = []
        for source_id in claim.sources:
            order.setdefault(source_id, len(order) + 1)
            marks.append(f"**\\[{order[source_id]}\\]**")
        st.markdown(f"- {safe(claim.text)} {' '.join(marks)}")
    if order:
        st.markdown("**Sources**")
        for source_id, number in order.items():
            st.markdown(f"\\[{number}\\] {source_link(by_id[source_id])}")


def show_evidence(claims, sources: list[Source]) -> None:
    by_id = {s.id: s for s in sources}
    with st.expander("Show evidence (exact text used to check each point)"):
        for claim in claims:
            source = by_id[claim.evidence_id]
            st.markdown(f"**{safe(claim.text)}**")
            st.markdown(f"> {safe(claim.quote)}")
            st.markdown(source_link(source))


def save_syllabus(syllabus: dict, subject: str) -> None:
    st.session_state.syllabus = syllabus
    st.session_state.subject = subject.strip()
    # Forget old menu choices and results that belong to the previous syllabus.
    for key in list(st.session_state):
        if str(key).startswith(("summary_unit", "summary_topic_", "quiz_unit", "quiz_topic_")):
            del st.session_state[key]
    for key in ("summary", "quiz", "advice"):
        st.session_state.pop(key, None)


def search_query(topic: str, unit: str) -> str:
    return web_query(topic, st.session_state.subject if unit != CUSTOM_UNIT else "")


def topic_picker(key: str) -> tuple[str, str]:
    """Pick a topic from the user's syllabus or type one. Returns (topic, unit)."""
    syllabus = st.session_state.syllabus
    target = st.session_state.pop(f"{key}_target", None)
    if target:                                   # set by "Study this next"
        unit = next((u for u, names in syllabus.items() if target in names), CUSTOM_UNIT)
        st.session_state[f"{key}_unit"] = unit
        st.session_state[f"{key}_custom" if unit == CUSTOM_UNIT else f"{key}_topic_{unit}"] = target
    if not syllabus:
        st.info("Add your syllabus on the Upload screen to pick topics here, or type a topic.")
    left, right = st.columns([1, 2])
    unit = left.selectbox("Unit", [*syllabus, CUSTOM_UNIT], key=f"{key}_unit")
    if unit == CUSTOM_UNIT:
        topic = right.text_input("Your topic", key=f"{key}_custom", max_chars=120,
                                 placeholder="Type any topic").strip()
    else:
        topic = right.selectbox("Topic", syllabus[unit], key=f"{key}_topic_{unit}")
    return topic, unit


def sidebar_keys() -> None:
    with st.sidebar:
        groq_ok = bool(config.get_setting("GROQ_API_KEY"))
        tavily_ok = bool(config.get_setting("TAVILY_API_KEY"))
        st.markdown(f"{'✅' if groq_ok else '⚠️'} Groq (AI)  \n{'✅' if tavily_ok else '⚠️'} Tavily (web search)")
        with st.expander("API keys", expanded=not (groq_ok and tavily_ok)):
            with st.form("keys", clear_on_submit=True, border=False):
                groq = st.text_input("Groq API key", type="password",
                                     placeholder="saved" if groq_ok else "gsk_...")
                tavily = st.text_input("Tavily API key", type="password",
                                       placeholder="saved" if tavily_ok else "tvly-...")
                if st.form_submit_button("Save keys", type="primary", width="stretch"):
                    if groq.strip():
                        config.save_key("GROQ_API_KEY", groq)
                    if tavily.strip():
                        config.save_key("TAVILY_API_KEY", tavily)
                    st.rerun()
            if st.button("Test connection", width="stretch"):
                test_connection()


def test_connection() -> None:
    tutor = get_tutor()
    with st.spinner("Testing..."):
        try:
            for role in ("main", "checker"):
                tutor.llm.json(role, 'Reply with JSON only: {"ok":true}', "Say ok.")
            st.success("Groq connected")
        except Exception as exc:
            st.error(str(exc))
        try:
            tutor.searcher.search("generative AI", k=1)
            st.success("Tavily connected")
        except Exception as exc:
            st.error(str(exc))
