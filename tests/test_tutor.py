"""Offline tests: fake AI and fake web search, so no keys or internet are needed.
Run:  python -m pytest -q
"""
import io
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tutor import config  # noqa: E402
from tutor.engine import MODES, Tutor, web_query  # noqa: E402
from tutor.errors import TutorError  # noqa: E402
from tutor.llm import explain_error, parse_json  # noqa: E402
from tutor.progress import Progress  # noqa: E402
from tutor.sources import NoteLibrary, Source, is_trusted, read_pdf  # noqa: E402
from tutor.syllabus import extract_syllabus, parse_outline, to_outline  # noqa: E402
from tutor.verify import Claim, quote_in_text, verify_claims  # noqa: E402

NOTE = "Self-attention lets every token in a sequence weigh the other tokens when building its representation."
WEB = "A deepfake is synthetic media in which a person is replaced with someone else using deep learning."


def make_pdf(*pages):
    from reportlab.pdfgen import canvas
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    for text in pages:
        for line, start in enumerate(range(0, len(text), 80)):
            pdf.drawString(40, 780 - 16 * line, text[start:start + 80])
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


class FakeLLM:
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def json(self, role, system, user):
        self.calls.append((role, system, user))
        return self.replies.pop(0)


class FakeSearch:
    def __init__(self, results=None, error=None):
        self.results, self.error, self.queries = results or [], error, []

    def search(self, query, k=4):
        self.queries.append(query)
        if self.error:
            raise TutorError(self.error)
        return self.results


def web_source():
    return Source("W1", "web", "Deepfake", WEB, url="https://en.wikipedia.org/wiki/Deepfake")


def library():
    lib = NoteLibrary()
    lib.files["notes.pdf"] = [(3, NOTE)]
    lib._rebuild()
    return lib


def draft(text, source, complete=True):
    return {"found": True, "complete": complete, "claims": [{"text": text, "sources": [source]}]}


def verdict(source, quote, supported=True, index=0):
    return {"id": index, "supported": supported, "source": source, "quote": quote}


# ---------- notes ----------
def test_pdf_reading_and_search_keeps_page_numbers():
    lib = NoteLibrary()
    assert lib.add_pdf("a.pdf", make_pdf("Autoencoders compress data into a latent code.", NOTE)) == 2
    assert lib.search("What is self-attention?")[0].page == 2
    assert lib.search("What is an autoencoder?")[0].page == 1
    assert lib.search("photosynthesis chlorophyll") == []


def test_bad_and_empty_pdfs_are_explained():
    with pytest.raises(TutorError):
        read_pdf(b"not a pdf")
    with pytest.raises(TutorError, match="selectable"):
        read_pdf(make_pdf(""))


def test_summary_page_limit(monkeypatch):
    monkeypatch.setattr(config, "SUMMARY_CHAR_LIMIT", 150)
    lib = NoteLibrary()
    lib.files["n.pdf"] = [(1, "a" * 100), (2, "b" * 100), (3, "c" * 10)]
    sources, skipped = lib.page_sources("n.pdf", 1, 3)
    assert [s.page for s in sources] == [1] and skipped == [2, 3]


# ---------- fact checking ----------
def test_quote_matching():
    assert quote_in_text("every token in a sequence weigh", NOTE)
    assert quote_in_text("Self attention lets every token ... building its representation", NOTE)
    assert not quote_in_text("every token ignores all other tokens", NOTE)
    assert not quote_in_text("every token", NOTE)          # too short to prove anything
    assert not quote_in_text("", NOTE)


def test_only_proven_claims_survive():
    sources = [Source("N1", "notes", "n.pdf", NOTE, page=1)]
    claims = [Claim("Tokens weigh other tokens.", ["N1"]),
              Claim("It was invented in 1850.", ["N1"]),       # number not in source
              Claim("Checker says no.", ["N1"]),
              Claim("Quote is made up.", ["N1"]),
              Claim("No verdict returned.", ["N1"])]
    good = "weigh the other tokens when building"
    llm = FakeLLM({"results": [verdict("N1", good, index=0), verdict("N1", good, index=1),
                               verdict("N1", good, False, index=2),
                               verdict("N1", "this sentence is not there at all", index=3)]})
    checked = verify_claims(llm, claims, sources)
    assert [c.text for c in checked.claims] == ["Tokens weigh other tokens."]
    assert checked.removed == 4 and llm.calls[0][0] == "checker"


# ---------- Ask Tutor ----------
def test_good_notes_answer_does_not_search_web():
    llm = FakeLLM(draft("Tokens weigh other tokens.", "N1"),
                  {"results": [verdict("N1", "weigh the other tokens when building")]})
    search = FakeSearch()
    answer = Tutor(llm, search, library()).ask("What is self-attention?")
    assert answer.claims and not answer.used_web and not search.queries


def test_thin_notes_trigger_web_search():
    llm = FakeLLM(draft("Tokens weigh other tokens.", "N1", complete=False),
                  draft("A deepfake is synthetic media.", "W1"),
                  {"results": [verdict("W1", "A deepfake is synthetic media in which")]})
    answer = Tutor(llm, FakeSearch([web_source()]), library()).ask("self-attention and deepfake")
    assert answer.used_web and answer.claims[0].evidence_id == "W1"


def test_web_failure_falls_back_to_checked_notes():
    llm = FakeLLM(draft("Tokens weigh other tokens.", "N1", complete=False),
                  {"results": [verdict("N1", "weigh the other tokens when building")]})
    answer = Tutor(llm, FakeSearch(error="Web search failed."), library()).ask("What is self-attention?")
    assert answer.claims and answer.warnings


def test_unknown_topic_is_refused():
    llm = FakeLLM({"found": False, "claims": []})
    answer = Tutor(llm, FakeSearch([web_source()]), NoteLibrary()).ask("What is a zorblatt network?")
    assert not answer.claims and len(llm.calls) == 1


def test_invented_source_is_refused_without_checker_call():
    llm = FakeLLM(draft("Invented.", "W9"))
    answer = Tutor(llm, FakeSearch([web_source()]), NoteLibrary()).ask("deepfake?")
    assert not answer.claims and answer.removed == 1 and len(llm.calls) == 1


def test_notes_only_never_searches_and_follow_up_uses_earlier_question():
    search = FakeSearch()
    llm = FakeLLM()
    assert not Tutor(llm, search, library()).ask("photosynthesis", mode=MODES[1]).claims
    assert not search.queries and not llm.calls
    llm, search = FakeLLM({"found": False}), FakeSearch([web_source()])
    Tutor(llm, search, NoteLibrary()).ask("How does it work?", previous="What is a deepfake?")
    assert "deepfake" in search.queries[0] and "follow-up" in llm.calls[0][2]


# ---------- Summarise ----------
def test_summary_is_fact_checked():
    llm = FakeLLM({"key_points": [{"text": "Synthetic media.", "sources": ["W1"]}],
                   "terms": [{"text": "Bad: unsupported", "sources": ["W1"]}], "recap": []},
                  {"results": [verdict("W1", "A deepfake is synthetic media in which"),
                               verdict("W1", "", False, 1)]})
    result = Tutor(llm, FakeSearch(), NoteLibrary()).summarise([web_source()], "DeepFake")
    assert [c.section for c in result["claims"]] == ["key_points"] and result["removed"] == 1


# ---------- Quiz ----------
def question(text="What is a deepfake?", answer=0):
    return {"question": text, "options": ["Synthetic media", "A database", "A compiler", "A router"],
            "answer": answer, "explanation": "The source calls it synthetic media.", "sources": ["W1"]}


def quiz_verdict(index, answer):
    return {"id": index, "answer": answer, "only_one_correct": True, "source": "W1",
            "quote": "A deepfake is synthetic media in which"}


def explanation_verdict(supported=True):
    return {"results": [verdict("W1", "A deepfake is synthetic media in which", supported)]}


def test_quiz_drops_disputed_and_malformed_questions():
    llm = FakeLLM({"questions": [question(), question("Disputed?"), {"question": "broken"}]},
                  {"results": [quiz_verdict(0, 0), quiz_verdict(1, 2)]}, explanation_verdict())
    quiz = Tutor(llm, FakeSearch([web_source()]), NoteLibrary()).quiz("DeepFake", "DeepFake", "Easy")
    assert len(quiz["questions"]) == 1
    q = quiz["questions"][0]
    assert q["options"][q["answer"]] == "Synthetic media"     # still right after shuffling
    assert q["explanation"]
    assert question()["explanation"] not in llm.calls[1][2]   # solver cannot see the answer


def test_quiz_hides_unsupported_explanation():
    llm = FakeLLM({"questions": [question()]}, {"results": [quiz_verdict(0, 0)]},
                  explanation_verdict(False))
    quiz = Tutor(llm, FakeSearch([web_source()]), NoteLibrary()).quiz("DeepFake", "DeepFake", "Easy")
    assert quiz["questions"][0]["explanation"] == ""


# ---------- Progress ----------
SYLLABUS = {"Unit I": ["Autoencoder", "Encoder-decoder"], "Unit IV": ["DeepFake"]}


def test_progress_personalises():
    p = Progress()
    assert p.recommendation({}) is None
    assert p.recommendation(SYLLABUS)[0] == "Autoencoder"
    p.record("DeepFake", "Unit IV", 1, 5, "Medium")
    assert p.mastery("DeepFake") == 20 and p.difficulty_for("DeepFake") == "Easy"
    assert p.recommendation(SYLLABUS)[0] == "DeepFake"
    p.record("DeepFake", "Unit IV", 5, 5, "Easy")
    assert p.mastery("DeepFake") == pytest.approx(68) and p.difficulty_for("DeepFake") == "Medium"
    assert p.recommendation(SYLLABUS)[0] != "DeepFake"
    assert p.unit_summary(SYLLABUS)["Unit IV"][0] == 1


# ---------- helpers ----------
def test_helpers():
    assert parse_json('```json\n{"a":1}\n```') == {"a": 1}
    with pytest.raises(ValueError):
        parse_json("no json")
    assert is_trusted("https://en.wikipedia.org/wiki/X") and not is_trusted("https://fakewikipedia.org/x")
    assert web_query("Hard attention", "generative AI") == "Hard attention in generative AI"
    assert web_query("Hard attention") == "Hard attention"
    limit = type("RateLimitError", (Exception,), {"status_code": 429})()
    assert "Wait" in explain_error(limit)


# ---------- screens ----------
def app_test(llm, search):
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    app.session_state["fake_llm"] = llm
    app.session_state["fake_searcher"] = search
    return app.run()


def click(app, label):
    next(b for b in app.button if b.label == label).click()
    return app.run()


def test_every_screen_opens():
    app = app_test(FakeLLM(), FakeSearch())
    assert not app.exception
    for page in ("ask", "summarise", "quiz", "progress"):
        app.switch_page(f"views/{page}.py").run()
        assert not app.exception, page


def test_ask_screen_flow():
    llm = FakeLLM(draft("A deepfake is synthetic media.", "W1"),
                  {"results": [verdict("W1", "A deepfake is synthetic media in which")]})
    app = app_test(llm, FakeSearch([web_source()]))
    app.switch_page("views/ask.py").run()
    app.chat_input[0].set_value("What is a deepfake?").run()
    assert not app.exception and any("synthetic media" in m.value for m in app.markdown)


def test_quiz_to_progress_flow():
    llm = FakeLLM({"questions": [question()]}, {"results": [quiz_verdict(0, 0)]},
                  explanation_verdict(), {"tips": ["Revise daily."]})
    app = app_test(llm, FakeSearch([web_source()]))
    app.session_state["syllabus"] = dict(SYLLABUS)
    app.switch_page("views/quiz.py").run()
    click(app, "Create quiz")
    click(app, "Submit answers")
    assert any("Answer every question" in w.value for w in app.warning)
    stored = app.session_state["quiz"]["questions"][0]
    next(r for r in app.radio if r.key.startswith("q_")).set_value(stored["answer"])
    click(app, "Submit answers")
    assert not app.exception and any("1 out of 1" in s.value for s in app.success)
    app.switch_page("views/progress.py").run()
    assert not app.exception and app.metric[0].value == "1"
    click(app, "Get AI study advice")
    assert any("Revise daily" in m.value for m in app.markdown)
    click(app, "Take a quiz on it")
    assert not app.exception


def test_study_next_buttons_preselect_topic():
    app = app_test(FakeLLM(), FakeSearch())
    app.session_state["syllabus"] = dict(SYLLABUS)
    app.switch_page("views/progress.py").run()
    click(app, "Summarise this topic")
    assert not app.exception


# ---------- syllabus comes only from the user ----------
def test_typed_and_pasted_syllabus():
    text = "Unit I: 15 Lecture Hours\nAutoencoder, GAN (basic, advanced), autoencoder\nUnit II: Attention; DeepFake,"
    parsed = parse_outline(text)
    assert parsed == {"Unit I": ["Autoencoder", "GAN (basic, advanced)"], "Unit II": ["Attention", "DeepFake"]}
    assert parse_outline(to_outline(parsed)) == parsed
    assert parse_outline("   ") == {}


def test_extraction_drops_topics_not_in_the_document():
    llm = FakeLLM({"units": [{"name": "Unit I", "topics": ["Soft attention", "Quantum computing"]}]})
    found, dropped = extract_syllabus(llm, "Unit I: Soft\nattention, Hard attention")
    assert found == {"Unit I": ["Soft attention"]} and dropped == 1
    with pytest.raises(TutorError):
        extract_syllabus(FakeLLM({"units": []}), "text")
    with pytest.raises(TutorError, match="too much"):
        extract_syllabus(FakeLLM(), "a" * 20_000)


def test_reading_only_chosen_pages():
    data = make_pdf("first page", "second page", "third page")
    assert [n for n, _ in read_pdf(data, 2, 3)] == [2, 3]


def test_app_starts_empty_and_uses_the_saved_syllabus():
    app = app_test(FakeLLM(), FakeSearch())
    assert app.session_state["syllabus"] == {}
    app.switch_page("views/quiz.py").run()
    assert app.selectbox[0].options == ["Custom topics"]
    app.switch_page("views/upload.py").run()
    click(app, "Save syllabus")
    assert app.warning
    app.text_input(key="subject_box").set_value("Biology")
    app.text_area(key="outline_box").set_value("Unit 1: Cells, Genes")
    click(app, "Save syllabus")
    assert not app.exception and app.session_state["syllabus"] == {"Unit 1": ["Cells", "Genes"]}
    app.switch_page("views/quiz.py").run()
    assert app.selectbox[1].options == ["Cells", "Genes"]
    app.selectbox[1].set_value("Genes").run()
    app.switch_page("views/upload.py").run()
    assert app.text_area(key="outline_box").value == "Unit 1: Cells, Genes"
    app.text_area(key="outline_box").set_value("Unit A: Atoms")
    click(app, "Save syllabus")
    app.switch_page("views/quiz.py").run()
    assert not app.exception and app.selectbox[1].options == ["Atoms"]
    app.switch_page("views/progress.py").run()
    click(app, "Take a quiz on it")
    assert not app.exception and app.selectbox[1].value == "Atoms"
    app.switch_page("views/upload.py").run()
    click(app, "Remove syllabus")
    assert not app.exception and app.session_state["syllabus"] == {}


def test_study_next_hidden_without_syllabus():
    app = app_test(FakeLLM(), FakeSearch())
    app.switch_page("views/progress.py").run()
    assert not app.exception and not any(b.label == "Take a quiz on it" for b in app.button)
