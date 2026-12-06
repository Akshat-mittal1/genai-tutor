import streamlit as st

from tutor import ui
from tutor.errors import TutorError
from tutor.progress import level_name

ui.header("My Progress", "Your mastery by topic and what to study next")

progress = st.session_state.progress
syllabus = st.session_state.syllabus
suggestion = progress.recommendation(syllabus)

if suggestion:
    topic, reason = suggestion
    with st.container(border=True):
        st.markdown(f"#### Study next: {ui.safe(topic)}")
        st.markdown(f"**Why:** {ui.safe(reason)}")
        left, right = st.columns(2)
        if left.button("Summarise this topic", width="stretch"):
            st.session_state.summary_target = topic
            st.switch_page("views/summarise.py")
        if right.button("Take a quiz on it", type="primary", width="stretch"):
            st.session_state.quiz_target = topic
            st.session_state.pop("quiz", None)
            st.switch_page("views/quiz.py")
else:
    st.info("Add your syllabus on the Upload screen to get a suggested topic.")

if not progress.topics:
    st.info("Complete a quiz to see your scores here.")
    st.stop()

scores = [item["mastery"] for item in progress.topics.values()]
a, b, c = st.columns(3)
a.metric("Quizzes taken", len(progress.attempts), border=True)
b.metric("Topics covered", len(progress.topics), border=True)
c.metric("Average mastery", f"{sum(scores) / len(scores):.0f}%", border=True)

if syllabus:
    st.subheader("Units")
for unit, (done, total, average) in progress.unit_summary(syllabus).items():
    detail = f"{done}/{total} topics tried" + (f", average mastery {average:.0f}%" if done else "")
    st.progress(done / total, text=f"{ui.safe(unit)}: {detail}")

st.subheader("Topic mastery")
for name, item in sorted(progress.topics.items(), key=lambda kv: kv[1]["mastery"]):
    st.progress(item["mastery"] / 100,
                text=f"{ui.safe(name)}: {item['mastery']:.0f}% ({level_name(item['mastery'])})")

st.subheader("Quiz history")
st.dataframe(progress.attempts[::-1], hide_index=True, width="stretch")

if st.button("Get AI study advice"):
    try:
        with st.spinner("Thinking..."):
            st.session_state.advice = (len(progress.attempts), ui.get_tutor().study_advice(progress.report(syllabus)))
    except TutorError as exc:
        st.error(str(exc))

count, tips = st.session_state.get("advice", (0, []))
if tips and count == len(progress.attempts):
    for tip in tips:
        st.markdown(f"- {ui.safe(tip)}")
    st.caption("AI suggestions based on your quiz scores.")

st.caption("Progress is kept only while this browser tab stays open.")
