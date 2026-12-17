"""Generate the recreated Grade 8 Social Studies End Term 2 production script.

The questions are original recreations inspired by the source assessment's skills, not
verbatim copies. Correct answers are re-derived for the rewritten wording and every MCQ
letter is deliberately balanced.
"""
import json
from pathlib import Path
from collections import Counter

MEDIA = "data/g8social/media"
LETTERS = ["A", "B", "C", "D"]

# Correct letters are balanced exactly: A5 B5 C5 D5.
MCQ_SOURCE = [
    dict(stem="Brian wants to keep improving as a learner and as a person. Which action best shows personal growth?",
         answer="Learning from feedback and correcting mistakes", wrong=["Avoiding every difficult task", "Copying friends without thinking", "Ignoring weaknesses completely"],
         why="Personal growth means reflecting, accepting useful feedback and deliberately improving one's behaviour or skills.",
         clue="Growth is active; avoidance is not growth.", query="student reflecting learning", visual=f"{MEDIA}/personal-values.png"),
    dict(stem="Which result is LEAST likely to come from unhealthy low self-esteem?",
         answer="Greater confidence and resilience", wrong=["Fear of trying new things", "Negative self-talk", "Withdrawal from friends"],
         why="It is the opposite effect: unhealthy low self-esteem undermines confidence rather than building it.",
         clue="Choose the positive outcome.", query="student confidence classroom", visual=f"{MEDIA}/personal-values.png"),
    dict(stem="A learner studies pottery fragments, tools and ruined buildings to understand past societies. Which branch of history is this?",
         answer="Archaeology", wrong=["Anthropology", "Oral tradition", "Cartography"],
         why="Archaeology uses material remains such as tools, pottery and ruins to reconstruct past human life.",
         clue="Focus on physical remains.", query="archaeology artifacts", visual=f"{MEDIA}/historical-evidence.png"),
    dict(stem="According to Darwin's theory, organisms best adapted to their environment are most likely to survive and reproduce. What is this process called?",
         answer="Natural selection", wrong=["Migration", "Irrigation", "Cultural diffusion"],
         why="Natural selection is the survival and reproduction of organisms with advantageous traits.",
         clue="Nature selects the best-adapted organisms.", query="evolution nature wildlife"),
    dict(stem="Which lasting change did Arab contact contribute most strongly to the Swahili coast?",
         answer="The spread of Islam and cultural exchange", wrong=["The invention of African farming", "The end of all coastal trade", "The creation of the Equator"],
         why="Arab contact contributed to Islam, intermarriage, trade links and the development of Swahili culture.",
         clue="Think religion and culture on the coast.", query="swahili coast dhow", visual=f"{MEDIA}/swahili-culture.png"),
    dict(stem="Which item is normally a secondary source of historical information?",
         answer="A modern textbook interpreting past events", wrong=["An original colonial photograph", "A fossil excavated at a site", "An eyewitness audio recording"],
         why="A textbook normally interprets or summarizes earlier evidence, so it is usually a secondary source.",
         clue="Ask whether it is direct evidence or a later interpretation.", query="history textbook", visual=f"{MEDIA}/primary-secondary-sources.png"),
    dict(stem="Which of the following is the clearest example of a primary source?",
         answer="An artefact made and used during the period being studied", wrong=["A modern encyclopedia entry", "A later documentary film", "A summary in a revision book"],
         why="Primary sources are direct evidence from the period or event under investigation.",
         clue="Direct evidence beats later interpretation.", query="ancient artifact museum", visual=f"{MEDIA}/historical-evidence.png"),
    dict(stem="Which West African country was NOT colonized by France?",
         answer="Sierra Leone", wrong=["Senegal", "Ivory Coast", "Mali"],
         why="Sierra Leone was a British colony; Senegal, Ivory Coast and Mali were French colonies.",
         clue="One of these was British.", query="west africa map", visual=f"{MEDIA}/west-africa-colonies.png"),
    dict(stem="Study the instrument shown. What is it mainly used to determine?",
         answer="The direction of the wind", wrong=["The amount of rainfall", "The speed of wind", "The humidity of air"],
         why="The instrument shown is a wind vane; it points to the direction from which wind is blowing.",
         clue="The letters N, S, E and W are the giveaway.", query="wind vane weather", image=f"{MEDIA}/wind-vane.jpeg"),
    dict(stem="A youth group wants a community service project it can realistically implement in one school term. Which problem is least suitable for learners to solve directly?",
         answer="Ending terrorism across the whole country", wrong=["Cleaning a polluted stream", "Improving the school garden", "Collecting books for younger learners"],
         why="Community service projects should be realistic and local; ending national terrorism is far beyond a learner group's direct control.",
         clue="Pick the problem that is too large and unsafe for learners.", query="students community service kenya", visual=f"{MEDIA}/community-service-learning.png"),
    dict(stem="Which right is best classified as an economic right rather than a social or political right?",
         answer="The right to own property", wrong=["The right to vote", "The right to education", "The right to worship"],
         why="Property ownership is economic; voting is political, while education and worship are social or cultural rights.",
         clue="Follow the money and property.", query="property ownership kenya"),
    dict(stem="In the Trans-Saharan trade, which valuable commodity moved north from West Africa in especially large quantities?",
         answer="Gold", wrong=["Tea", "Copper wires", "Crude oil"],
         why="West African gold was a central commodity in the Trans-Saharan trade, exchanged for goods such as salt.",
         clue="Think of the commodity that made kingdoms such as Mali wealthy.", query="gold trade africa", visual=f"{MEDIA}/trans-saharan-trade.png"),
    dict(stem="Which experience does NOT belong in a healthy friendship?",
         answer="Constant hostility and unresolved conflict", wrong=["Mutual respect", "Honest communication", "Support during difficulty"],
         why="Respect, communication and support strengthen relationships; persistent hostility damages them.",
         clue="Three build people up; one tears people down.", query="students friendship school", visual=f"{MEDIA}/healthy-relationships.png"),
    dict(stem="Which movement of the Earth causes day and night?",
         answer="Rotation on its axis", wrong=["Revolution around the Sun", "Movement of tectonic plates", "Tilting of ocean currents"],
         why="Day and night occur because Earth rotates on its axis approximately once every twenty-four hours.",
         clue="A spinning top rotates; a planet travelling around the Sun revolves.", query="earth rotation space", visual=f"{MEDIA}/earth-rotation.png"),
    dict(stem="At the Berlin Conference, European powers agreed that which river should remain open for navigation by all nations?",
         answer="The River Congo", wrong=["The River Nile", "The River Tana", "The River Zambezi"],
         why="The Berlin Conference decisions included freedom of navigation on the Congo and Niger rivers; the Congo is the key exam example.",
         clue="The conference is closely associated with the Congo basin.", query="congo river africa", visual=f"{MEDIA}/congo-berlin.png"),
    dict(stem="A class wants to start a community service-learning project. What should the learners do first?",
         answer="Identify a real community problem or need", wrong=["Celebrate completion of the project", "Write the final evaluation report", "Photograph finished work"],
         why="A meaningful project starts by identifying the actual problem or need before objectives, resources and action.",
         clue="Start with the problem, not the celebration.", query="community needs assessment", visual=f"{MEDIA}/community-project-steps.png"),
    dict(stem="Study the ancient irrigation device shown. What is it called?",
         answer="A shadoof", wrong=["A wind pump", "A centre pivot", "A water wheel"],
         why="The device shown is a shadoof, which uses a balanced lever and bucket to lift water for irrigation.",
         clue="Look for the long lever and hanging bucket.", query="ancient irrigation egypt", image=f"{MEDIA}/shadoof.jpeg", visual=f"{MEDIA}/shadoof-parts.png"),
    dict(stem="The irrigation device in the previous question is most closely associated with which ancient civilization?",
         answer="Ancient Egypt", wrong=["Great Zimbabwe", "The Inca Empire", "The Roman Empire"],
         why="The shadoof is strongly associated with irrigation along the Nile in Ancient Egypt.",
         clue="Connect the device to the Nile.", query="river nile egypt"),
    dict(stem="Which condition would normally NOT be a fieldwork challenge for learners collecting information?",
         answer="Having enough suitable tools and protective equipment", wrong=["Heavy rain during observations", "Uncooperative respondents", "Difficulty reaching the study area"],
         why="Adequate tools reduce fieldwork difficulty; weather, uncooperative respondents and access problems are genuine challenges.",
         clue="Choose the condition that removes a problem.", query="students fieldwork africa"),
    dict(stem="After identifying a community problem, what is usually the next logical step in a service-learning project?",
         answer="Set clear objectives for what the project should achieve", wrong=["Evaluate whether the finished project worked", "Dismiss the project team", "Publish the final report"],
         why="Once the problem is known, the team sets objectives before planning tasks, mobilizing resources and acting.",
         clue="Problem first, objectives second, evaluation last.", query="students planning project", visual=f"{MEDIA}/community-project-steps.png"),
]
LETTER_ORDER = "ABCDABCDABCDABCDABCD"
MCQS = []
for i, source in enumerate(MCQ_SOURCE):
    letter = LETTER_ORDER[i]
    wrong = iter(source["wrong"])
    opts = [source["answer"] if L == letter else next(wrong) for L in LETTERS]
    item = dict(stem=source["stem"], opts=opts, correct=letter, why=source["why"],
                clue=source["clue"], query=source["query"])
    if source.get("image"):
        item["image"] = source["image"]
    if source.get("visual"):
        item["visual"] = source["visual"]
    MCQS.append(item)

ATTEMPT_LINES = [
    "Your turn. || Write your answer down — the countdown starts now.",
    "Now you try. || Pen on paper — your five seconds are coming.",
    "Attempt it yourself first. || The countdown begins in a moment.",
    "Pause and try it. || Write something down before the timer ends.",
]

STRUCTURED = [
    dict(
        stem="A school invites a resource person to discuss population change in Africa.|Write down three factors that lead to population growth in Africa.",
        short="Population growth in Africa.",
        marks="(3mks)",
        teach_a=("Population grows when births remain high and deaths decline. || Improved healthcare, better living conditions and reliable food or water all help more people survive.",
                 "africa healthcare community", ["High birth rates", "Improved healthcare", "Better living conditions"]),
        teach_b=("Reduced death rates and migration into towns can also increase local populations. || Rapid growth may strain housing, schools, health services and jobs.",
                 "crowded african city", ["Reduced death rates", "Urban migration", "Pressure on services"]),
        answer=["Improved healthcare; high birth rates;|better living conditions/food and water"],
        visual=f"{MEDIA}/population-factors.png"),
    dict(
        stem="Your class is preparing a presentation on movement of people from one place to another.|Give four causes of migration that you would mention.",
        short="Causes of migration.",
        marks="(4mks)",
        teach_a=("Migration has push factors and pull factors. || People move for jobs, education, family reunion or better social services such as hospitals and schools.",
                 "family moving relocation", ["Jobs and employment transfers", "Education opportunities", "Family reunion"]),
        teach_b=("Negative conditions also push people away. || Insecurity, conflict, drought, floods or other disasters can force families to leave home.",
                 "kenya drought community", ["Insecurity or conflict", "Natural disasters", "Better services attract people"]),
        answer=["Search for jobs; education; insecurity/conflict;|better services; disasters; family reunion"],
        visual=f"{MEDIA}/migration-push-pull.png"),
    dict(
        stem="A history teacher asks learners to arrange human development logically.|Mention the four major stages of human evolution in order.",
        short="Stages of human evolution.",
        marks="(4mks)",
        teach_a=("Use the standard order. || Australopithecus came first, followed by Homo habilis, Homo erectus and finally Homo sapiens.",
                 "early humans africa", ["Australopithecus", "Homo habilis", "Homo erectus", "Homo sapiens"]),
        teach_b=("Later humans became more upright, developed larger brains and made increasingly effective tools. || Remember the order by thinking: ape-like ancestor, handy human, upright human, wise human.",
                 "ancient stone tools", ["Upright posture", "Larger brain", "Improved tools"]),
        answer=["Australopithecus; Homo habilis;|Homo erectus; Homo sapiens"],
        visual=f"{MEDIA}/early-humans-timeline.png"),
    dict(
        stem="A guidance and counselling class discusses character.|a) List three personal values that help a learner live responsibly.|b) State four healthy ways of managing strong emotions such as anger.",
        short="Personal values and managing emotions.",
        marks="(7mks)",
        teach_a=("Values are principles that guide behaviour. || Honesty, respect, responsibility, self-control, integrity and hard work all help a person make responsible choices.",
                 "students character education", ["Honesty", "Respect", "Responsibility", "Self-control and integrity"]),
        teach_b=("Strong emotions should be controlled, not denied. || Talk to a trusted person, breathe deeply, exercise, pray or meditate, avoid triggers and practise positive thinking.",
                 "student calming breathing", ["Talk to a trusted person", "Deep breathing or exercise", "Prayer, meditation and positive thinking"]),
        answer=["a) Honesty; respect; responsibility;|self-control; integrity; hard work",
                "b) Talk to a trusted person; breathe deeply/relax;|exercise; pray or meditate; avoid triggers; think positively"],
        visual=f"{MEDIA}/emotional-intelligence.png"),
    dict(
        stem="Study the Africa map showing marked places E, F and G.|a) Identify country E.|b) Name the civilization associated with area F.|c) Name the colonial power that controlled territory G.",
        short="Mapwork: Angola, Kongo Kingdom and colonial West Africa.",
        marks="(3mks)",
        image=f"{MEDIA}/africa-map.png",
        teach_a=("Read the position before naming. || E is the large country on the south-western coast of Africa: Angola.",
                 "angola africa map", ["E lies on the south-western coast", "Country E is Angola"]),
        teach_b=("F is placed around the lower Congo region, associated with the Kongo Kingdom. || G is in West Africa around Senegal, a territory colonized by France.",
                 "kongo kingdom africa", ["F: Kongo Kingdom", "G: France", "Use location plus historical knowledge"]),
        answer=["a) Angola", "b) Kongo Kingdom", "c) France"]),
    dict(
        stem="Two neighbouring schools disagree over the use of a shared sports field.|State three non-violent methods they can use to resolve the conflict.",
        short="Non-violent conflict resolution.",
        marks="(3mks)",
        teach_a=("Peaceful methods focus on communication. || Mediation, dialogue, negotiation, arbitration, counselling and compromise all reduce hostility.",
                 "students mediation discussion", ["Mediation", "Dialogue and negotiation", "Arbitration or compromise"]),
        teach_b=("Peaceful resolution protects relationships and prevents escalation. || Revenge usually creates another conflict instead of solving the first one.",
                 "peaceful community meeting", ["Peace protects relationships", "Revenge escalates conflict"]),
        answer=["Mediation; dialogue/negotiation;|arbitration; counselling; compromise"],
        visual=f"{MEDIA}/conflict-resolution.png"),
    dict(
        stem="A museum wants learners to help preserve historical sources for future generations.|State three ways historical information or artefacts can be preserved over the years.",
        short="Preserving historical sources.",
        marks="(3mks)",
        teach_a=("Preservation protects evidence from damage or loss. || Museums, archives, libraries, proper storage and restoration all protect materials.",
                 "museum artifacts preservation", ["Museums and archives", "Proper storage", "Libraries and restoration"]),
        teach_b=("Modern methods can preserve fragile knowledge too. || Digital recording, scanning and oral-history documentation keep information available even if originals deteriorate.",
                 "digital archive scanning", ["Digital recording and storage", "Oral-history documentation", "Preserved evidence helps future generations"]),
        answer=["Museums/archives; proper storage;|digital recording; oral documentation; restoration"]),
    dict(
        stem="At 9:00 p.m. in Accra, which lies close to longitude 0°, a learner wants to know the time in Kampala at longitude 30°E.|Using 15° for each hour, calculate the time in Kampala and explain your steps.",
        short="Longitude and time calculation.",
        marks="(3mks)",
        teach_a=("First calculate the longitude difference. || Kampala at thirty degrees east is thirty degrees ahead of Accra at zero degrees. || Since fifteen degrees equal one hour, the difference is two hours.",
                 "longitude time zones", ["30° - 0° = 30°", "15° = 1 hour", "30° = 2 hours"]),
        teach_b=("Kampala is east of Accra, so its time is ahead. || Add two hours to nine p.m.; the time in Kampala is eleven p.m.",
                 "east africa time zone", ["Moving east: add time", "9:00 p.m. + 2 hours", "Kampala: 11:00 p.m."]),
        answer=["Longitude difference: 30°|30 ÷ 15 = 2 hours",
                "Kampala is east, so add 2 hours",
                "Time in Kampala: 11:00 p.m."],
        visual=f"{MEDIA}/time-zones-east.png"),
]

EXAM_TIPS = {
    21: "Exam tip: separate population growth factors|from the effects of that growth.",
    22: "Exam tip: every migration cause can be classified|as a push factor or a pull factor.",
    23: "Exam tip: write the evolution stages in order —|order is part of the answer.",
    24: "Exam tip: values guide behaviour; coping methods|manage the emotion itself.",
    25: "Exam tip: answer map questions from position first,|then confirm with historical knowledge.",
    26: "Exam tip: peaceful methods solve the dispute|without creating a new injury or revenge cycle.",
    27: "Exam tip: preservation includes both physical protection|and digital or oral documentation.",
    28: "Exam tip: moving east means time is ahead — add.|Moving west means subtract.",
}

def visual_image(query):
    return {"kind": "pixabay", "query": query}


def visual_video(query):
    return {"kind": "pixabay_video", "query": query}


def mcq_beats(i, q):
    n = i + 1
    opt_text = "|".join(f"{LETTERS[k]}. {o}" for k, o in enumerate(q["opts"]))
    qtext = q["stem"] + "|" + opt_text
    extra = {"image": q["image"]} if q.get("image") else {}
    ci = LETTERS.index(q["correct"])
    ans_word = q["opts"][ci]
    tag = f"QUESTION {n}/{TOTAL_QUESTIONS}"
    beats = []
    narr = f"Question {n}. || {q['stem']} || " + " ".join(f"{LETTERS[k]}. {o}." for k, o in enumerate(q["opts"])) + " || Your five seconds start now."
    beats.append(dict(id=f"q{n:02d}-read", narration=narr, visual={"kind": "none"},
                      overlay=dict(kind="qread", tag=tag, question=qtext, marks="", **extra)))
    for c in range(1, 6):
        beats.append(dict(id=f"q{n:02d}-count{c}", sfx="data/sfx/tick-1s.mp3", visual={"kind": "none"},
                          overlay=dict(kind="qcount", tag=tag, question=qtext, marks="", number=6 - c, **extra)))
    beats.append(dict(id=f"q{n:02d}-go", sfx="data/sfx/go.mp3", visual={"kind": "none"},
                      overlay=dict(kind="qcount", tag=tag, question=qtext, marks="", number=0, **extra)))
    mode = i % 3
    teach_visual = {"kind": "image", "path": q["visual"]} if q.get("visual") else visual_image(q.get("query", "african students learning"))
    if mode == 1:
        clue = q.get("clue") or "Use the key idea to remove weak options before the reveal."
        beats.append(dict(id=f"q{n:02d}-clue", narration=f"Before the answer — think. || {clue}",
                          visual=teach_visual,
                          overlay=dict(kind="list", title=f"Q{n} — THINK", lines=[clue], mix_sfx="data/sfx/whoosh.mp3")))
    if mode == 2:
        beats.append(dict(id=f"q{n:02d}-answer", narration=f"The answer is {q['correct']} — {ans_word}.",
                          visual={"kind": "none"},
                          overlay=dict(kind="qanswer", tag=tag, question=qtext, marks="",
                                       title=f"ANSWER - {q['correct']}", lines=[f"{q['correct']}. {ans_word}"], **extra),
                          mix_sfx="data/sfx/ding.mp3"))
        beats.append(dict(id=f"q{n:02d}-why", narration=q["why"], visual=teach_visual,
                          overlay=dict(kind="list", title=f"WHY {q['correct']} WORKS", lines=[q["why"]], mix_sfx="data/sfx/whoosh.mp3")))
    else:
        beats.append(dict(id=f"q{n:02d}-answer", narration=f"The answer is {q['correct']} — {ans_word}. || {q['why']}", visual={"kind": "none"},
                          overlay=dict(kind="qanswer", tag=tag, question=qtext, marks="",
                                       title=f"ANSWER - {q['correct']}", lines=[f"{q['correct']}. {ans_word}", q["why"]], **extra),
                          mix_sfx="data/sfx/ding.mp3"))
    return beats


def teach_beat(bid, pack, title):
    text, query, bullets = pack
    return dict(id=bid, narration=text, visual=visual_image(query),
                overlay=dict(kind="list", title=title, lines=bullets, mix_sfx="data/sfx/whoosh.mp3"))


def struct_beats(i, q):
    n = i + 21
    layout = i % 3
    ov_img = {"image": q["image"]} if q.get("image") else {}
    tag = f"QUESTION {n}/{TOTAL_QUESTIONS}"
    plain = q["stem"].replace("|", " ")
    beats = [dict(id=f"s{n}-read", narration=f"Question {n}. || {plain}", visual={"kind": "none"},
                  overlay=dict(kind="qread", tag=tag, question=q["stem"], marks=q["marks"], **ov_img))]
    attempt = dict(id=f"s{n}-attempt", narration=ATTEMPT_LINES[i % len(ATTEMPT_LINES)], visual={"kind": "none"},
                   overlay=dict(kind="qattempt", tag=tag, question=q["stem"], marks=q["marks"],
                                banner=["YOUR TURN - write a complete answer", "YOUR TURN - marks are in the details", "YOUR TURN - try before the reveal"][layout],
                                sub="Countdown starts now - no skipping ahead!", **ov_img))
    counts = []
    for c in range(1, 6):
        counts.append(dict(id=f"s{n}-count{c}", sfx="data/sfx/tick-1s.mp3", visual={"kind": "none"},
                           overlay=dict(kind="qcount", tag=tag, question=q["stem"], marks=q["marks"], number=6 - c, **ov_img)))
    counts.append(dict(id=f"s{n}-go", sfx="data/sfx/go.mp3", visual={"kind": "none"},
                       overlay=dict(kind="qcount", tag=tag, question=q["stem"], marks=q["marks"], number=0, **ov_img)))
    ta = teach_beat(f"s{n}-teach-a", q["teach_a"], f"Q{n} — key idea 1")
    tb = teach_beat(f"s{n}-teach-b", q["teach_b"], f"Q{n} — key idea 2")
    if q.get("visual"):
        ta["visual"] = {"kind": "image", "path": q["visual"]}
        tb["visual"] = {"kind": "image", "path": q["visual"]}
    answer_lines = list(q["answer"])
    tip = EXAM_TIPS.get(n)
    if tip:
        answer_lines.append(tip)
    ans_narr = "Here is the full answer. || " + " ".join(l.replace("|", " ") for l in q["answer"])
    if tip:
        ans_narr += " || " + tip.replace("|", " ")
    ans = dict(id=f"s{n}-answer", narration=ans_narr, visual={"kind": "none"},
               overlay=dict(kind="qanswer", tag=tag, question=q["stem"], marks=q["marks"],
                            title=f"ANSWER - Q{n}", lines=answer_lines, **ov_img), mix_sfx="data/sfx/ding.mp3")
    if layout == 0:
        beats += [attempt] + counts + [ta, tb, ans]
    elif layout == 1:
        beats += [attempt] + counts + [ans, ta, tb]
    else:
        beats += [ta, attempt] + counts + [tb, ans]
    return beats


def title_beat(bid, narration, query, lines, chip, video=False):
    return dict(id=bid, narration=narration,
                visual=visual_video(query) if video else visual_image(query),
                overlay=dict(kind="title", lines=lines, chip=chip, mix_sfx="data/sfx/whoosh.mp3"))


def milestone_beat(bid, completed, narration, headline, subline):
    return dict(id=bid, narration=narration, visual={"kind": "none"},
                overlay=dict(kind="milestone", title=headline, sub=subline,
                             completed=completed, total=TOTAL_QUESTIONS,
                             mix_sfx="data/sfx/ding.mp3"))


def bonus_beats():
    stem = "A learner wants to measure how fast the wind is moving. Which instrument is correct?"
    opts = ["Rain gauge", "Wind vane", "Anemometer", "Barometer"]
    qtext = stem + "|" + "|".join(f"{LETTERS[k]}. {o}" for k, o in enumerate(opts))
    tag = "BONUS CHALLENGE"
    out = [dict(id="bonus-read",
                narration="Hold on! || Bonus challenge. || Wind direction and wind speed are not the same measurement. || " + stem + " || " + " ".join(f"{LETTERS[k]}. {o}." for k, o in enumerate(opts)) + " || Five seconds — think carefully.",
                visual={"kind": "none"}, overlay=dict(kind="qread", tag=tag, question=qtext, marks="BONUS"))]
    for c in range(1, 6):
        out.append(dict(id=f"bonus-count{c}", sfx="data/sfx/tick-1s.mp3", visual={"kind": "none"},
                        overlay=dict(kind="qcount", tag=tag, question=qtext, marks="BONUS", number=6 - c)))
    out.append(dict(id="bonus-go", sfx="data/sfx/go.mp3", visual={"kind": "none"},
                    overlay=dict(kind="qcount", tag=tag, question=qtext, marks="BONUS", number=0)))
    out.append(dict(id="bonus-answer", narration="The answer is C — anemometer. || An anemometer measures wind speed, while a wind vane shows direction.",
                    visual={"kind": "none"}, overlay=dict(kind="qanswer", tag=tag, question=qtext, marks="BONUS",
                    title="ANSWER - C", lines=["C. Anemometer", "It measures wind speed"]), mix_sfx="data/sfx/ding.mp3"))
    return out


TOTAL_QUESTIONS = len(MCQS) + len(STRUCTURED)
beats = []
hook_question = "Does Earth rotate or revolve to cause day and night?|A. It rotates|B. It revolves"
beats.append(dict(id="intro-hook",
    narration="Prediction: does Earth rotate or revolve to cause day and night? A rotate, B revolve. Three seconds.",
    visual={"kind": "none"}, overlay=dict(kind="qread", tag="PREDICTION CHALLENGE", question=hook_question, marks="3 SECONDS")))
for c in range(1, 4):
    beats.append(dict(id=f"intro-count{c}", sfx="data/sfx/tick-1s.mp3", visual={"kind": "none"},
                      overlay=dict(kind="qcount", tag="PREDICTION CHALLENGE", question=hook_question, marks="3 SECONDS", number=4 - c)))
beats.append(dict(id="intro-reveal",
    narration="A — it rotates. Rotation on Earth's axis causes day and night.",
    visual={"kind": "none"}, overlay=dict(kind="qanswer", tag="PREDICTION CHALLENGE", question=hook_question, marks="REVEAL",
    title="ANSWER", lines=["A. It rotates", "Rotation causes day and night"]), mix_sfx="data/sfx/ding.mp3"))
beats.append(title_beat("intro",
    f"Grade eight Social Studies End Term two: twenty-eight questions. Attempt before each reveal. Let us begin.",
    "kenya students classroom", ["GRADE 8 SOCIAL STUDIES", "End Term 2 - Practice Paper"], f"ALL {TOTAL_QUESTIONS} QUESTIONS", video=True))
beats.append(title_beat("sec-a",
    "Section A: twenty quick questions.",
    "students writing exam", ["SECTION A", f"{len(MCQS)} quick-fire questions"], "SPEED ROUND", video=True))
for i, q in enumerate(MCQS):
    beats += mcq_beats(i, q)
    if i + 1 == 10:
        beats.append(milestone_beat("checkpoint-10", 10,
            "Checkpoint. || Ten questions down. || Eight or more means a strong start. || Protect your streak — ten more quick questions are coming.",
            "10 DOWN — STREAK CHECK", "8+ correct is a strong start"))
    if i + 1 == 13:
        beats += bonus_beats()
beats.append(title_beat("sec-b",
    "Section B — structured questions. || Now we slow down and go deep. || Write full answers before each reveal. || The layout will keep changing, so stay alert.",
    "african geography students", ["SECTION B", f"{len(STRUCTURED)} structured questions"], "DEEP DIVE", video=True))
for i, q in enumerate(STRUCTURED):
    beats += struct_beats(i, q)
beats.append(title_beat("outro",
    f"That is the whole practice paper — {TOTAL_QUESTIONS} questions, plus the bonus challenge. || Now count your score. || Twenty-three or more: excellent work. || Seventeen to twenty-two: strong progress — patch the gaps. || Below seventeen: replay the questions you missed and attempt them again. || Drop your score in the comments. || The next revision challenge will be even tougher.",
    "kenya students studying", ["COMMENT YOUR SCORE", "Subscribe for the next paper"], "SECTION A + B"))

CONTEXT_SFX = {"sec-a": "data/sfx/pencil-writing.wav"}
for beat in beats:
    sfx_path = CONTEXT_SFX.get(beat["id"])
    if sfx_path and Path(sfx_path).exists():
        beat.setdefault("overlay", {})["mix_sfx"] = sfx_path

# Learners may need longer than the visible countdown; make the pause option explicit.
for beat in beats:
    if beat.get("overlay", {}).get("kind") == "qcount":
        beat["overlay"]["pause_note"] = "PAUSE IF YOU NEED MORE TIME"

# Locally generated educational diagrams replace weak or culturally irrelevant stock results.
LOCAL_VISUALS = {
    "intro": f"{MEDIA}/grade8-social-collage.jpg",
    "sec-a": f"{MEDIA}/grade8-social-collage.jpg",
    "sec-b": f"{MEDIA}/africa-map.png",
    "s21-teach-a": f"{MEDIA}/population-factors.png",
    "s21-teach-b": f"{MEDIA}/population-factors.png",
    "s22-teach-a": f"{MEDIA}/migration-push-pull.png",
    "s22-teach-b": f"{MEDIA}/migration-push-pull.png",
    "s23-teach-a": f"{MEDIA}/early-humans-timeline.png",
    "s23-teach-b": f"{MEDIA}/early-humans-timeline.png",
    "s24-teach-a": f"{MEDIA}/personal-values.png",
    "s24-teach-b": f"{MEDIA}/emotional-intelligence.png",
    "s25-teach-a": f"{MEDIA}/africa-map.png",
    "s25-teach-b": f"{MEDIA}/africa-map.png",
    "s26-teach-a": f"{MEDIA}/conflict-resolution.png",
    "s26-teach-b": f"{MEDIA}/conflict-resolution.png",
    "s27-teach-a": f"{MEDIA}/historical-evidence.png",
    "s27-teach-b": f"{MEDIA}/historical-evidence.png",
    "s28-teach-a": f"{MEDIA}/time-zones-east.png",
    "s28-teach-b": f"{MEDIA}/time-zones-east.png",
}
for beat in beats:
    local = LOCAL_VISUALS.get(beat["id"])
    if local and Path(local).exists():
        beat["visual"] = {"kind": "image", "path": local}

script = dict(title="Grade 8 Social Studies End Term 2 - recreated walkthrough", voice="en-KE-ChilembaNeural", hook_style="prediction-first-active-recall", beats=beats)
Path("data/g8social/scenes-script.json").write_text(json.dumps(script, indent=1))
print("beats:", len(beats))
print("mcqs:", len(MCQS), "structured:", len(STRUCTURED), "total questions:", TOTAL_QUESTIONS)
print("letters:", Counter(q["correct"] for q in MCQS))
print("pixabay queries:", len({b["visual"].get("query") for b in beats if b.get("visual", {}).get("kind", "").startswith("pixabay")}))
