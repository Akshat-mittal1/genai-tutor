import streamlit as st

from tutor import ui
from tutor.errors import TutorError

ui.header("Quiz", "Test yourself. The difficulty follows your progress")

progress = st.session_state.progress
topic, unit = ui.topic_picker("quiz")

levels = ["Easy", "Medium", "Hard"]
suggested = progress.difficulty_for(topic)
left, right = st.columns(2)
# The key changes with topic and suggestion, so the suggested level is preselected.
difficulty = left.radio("Difficulty", levels, index=levels.index(suggested), horizontal=True,
                        key=f"level_{topic}_{suggested}")
count = right.slider("Questions", 3, 5, 5)
score = progress.mastery(topic)
st.caption(f"Suggested: {suggested}, because your mastery is {score:.0f}%." if score is not None
           else "Suggested: Medium, because this is your first quiz on this topic.")

if st.button("Create quiz", type="primary", disabled=not topic):
    try:
        with st.spinner("Writing questions and checking the answers..."):
            quiz = ui.get_tutor().quiz(topic, ui.search_query(topic, unit), difficulty, count)
        st.session_state.quiz_number = st.session_state.get("quiz_number", 0) + 1
        st.session_state.quiz = {**quiz, "unit": unit, "id": st.session_state.quiz_number, "result": None}
    except TutorError as exc:
        st.error(str(exc))

quiz = st.session_state.get("quiz")
if not quiz:
    st.stop()

st.divider()
st.subheader(f"{ui.safe(quiz['topic'])} ({quiz['difficulty']})")
for warning in quiz["warnings"]:
    st.warning(warning)
total = len(quiz["questions"])
if total < quiz["requested"]:
    st.caption(f"{total} of {quiz['requested']} questions passed the fact check.")

done = quiz["result"] is not None
with st.form(f"quiz_form_{quiz['id']}"):
    picks = [st.radio(f"**{n}. {ui.safe(q['question'])}**", range(4), index=None, disabled=done,
                      format_func=lambda i, q=q: ui.safe(q["options"][i]), key=f"q_{quiz['id']}_{n}")
             for n, q in enumerate(quiz["questions"], start=1)]
    submitted = st.form_submit_button("Submit answers", type="primary", disabled=done)

if submitted and not done:
    if None in picks:
        st.warning("Answer every question before submitting.")
    else:
        correct = sum(p == q["answer"] for p, q in zip(picks, quiz["questions"]))
        progress.record(quiz["topic"], quiz["unit"], correct, total, quiz["difficulty"])
        quiz["result"] = {"correct": correct, "picks": picks}
        st.rerun()

if done:
    result = quiz["result"]
    st.success(f"You scored {result['correct']} out of {total}. My Progress has been updated.")
    by_id = {s.id: s for s in quiz["sources"]}
    for n, (q, pick) in enumerate(zip(quiz["questions"], result["picks"]), start=1):
        right_answer = pick == q["answer"]
        with st.expander(f"Question {n}: {'Correct' if right_answer else 'Incorrect'}",
                         icon="✅" if right_answer else "❌", expanded=not right_answer):
            st.markdown(f"**{ui.safe(q['question'])}**")
            st.markdown(f"Your answer: {ui.safe(q['options'][pick])}")
            st.markdown(f"Correct answer: **{ui.safe(q['options'][q['answer']])}**")
            if q["explanation"]:
                st.markdown(ui.safe(q["explanation"]))
            st.markdown(f"> {ui.safe(q['quote'])}")
            st.markdown(ui.source_link(by_id[q["evidence_id"]]))
