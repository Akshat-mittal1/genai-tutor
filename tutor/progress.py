"""Personalization: tracks mastery per topic and decides what to study next."""


class Progress:
    def __init__(self):
        self.attempts: list[dict] = []
        self.topics: dict[str, dict] = {}

    def record(self, topic: str, unit: str, score: int, total: int, difficulty: str) -> None:
        if total <= 0:
            return
        percent = 100 * score / total
        old = self.topics.get(topic)
        # Recent quizzes count more: 60% new score, 40% earlier mastery.
        mastery = percent if old is None else 0.6 * percent + 0.4 * old["mastery"]
        self.topics[topic] = {"unit": unit, "mastery": mastery,
                              "attempts": (old["attempts"] if old else 0) + 1}
        self.attempts.append({"Topic": topic, "Unit": unit, "Level": difficulty,
                              "Score": f"{score}/{total}"})

    def mastery(self, topic: str) -> float | None:
        item = self.topics.get(topic)
        return None if item is None else item["mastery"]

    def difficulty_for(self, topic: str) -> str:
        score = self.mastery(topic)
        if score is None:
            return "Medium"
        return "Easy" if score < 50 else "Medium" if score < 80 else "Hard"

    def unit_summary(self, syllabus: dict) -> dict[str, tuple[int, int, float]]:
        """unit -> (topics attempted, topics in unit, average mastery of attempted)"""
        summary = {}
        for unit, names in syllabus.items():
            scores = [self.topics[n]["mastery"] for n in names if n in self.topics]
            summary[unit] = (len(scores), len(names), sum(scores) / len(scores) if scores else 0.0)
        return summary

    def recommendation(self, syllabus: dict) -> tuple[str, str] | None:
        """(topic, reason), or None when there is nothing to go on yet."""
        if self.topics:
            topic, item = min(self.topics.items(), key=lambda kv: kv[1]["mastery"])
            if item["mastery"] < 60:
                return topic, f"it is your weakest topic, with {item['mastery']:.0f}% mastery."
        for unit, names in syllabus.items():
            for name in names:
                if name not in self.topics:
                    return name, f"it is the next topic in {unit} that you have not been quizzed on."
        if not self.topics:
            return None
        topic, item = min(self.topics.items(), key=lambda kv: kv[1]["mastery"])
        return topic, f"this is your lowest score so far ({item['mastery']:.0f}%)."

    def report(self, syllabus: dict) -> str:
        lines = [f"- {name} ({item['unit']}): mastery {item['mastery']:.0f}%, "
                 f"{item['attempts']} quiz(zes)" for name, item in self.topics.items()]
        topic, reason = self.recommendation(syllabus)
        return "Quiz record:\n" + "\n".join(lines) + f"\nSuggested next topic: {topic}, because {reason}"


def level_name(mastery: float) -> str:
    return "Needs work" if mastery < 50 else "Improving" if mastery < 80 else "Strong"
