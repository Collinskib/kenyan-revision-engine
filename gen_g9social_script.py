"""Generate the recreated Grade 9 Social Studies End Term 2 production script.

Questions are original recreations inspired by the source paper's skills, not verbatim
copies. Answers are re-derived for the rewritten wording and checked against the scheme.
"""
import json
from pathlib import Path
from collections import Counter

MEDIA = "data/g9social/media"
LETTERS = ["A", "B", "C", "D"]

HIT_INDEX = {}

def visual_image(query):
    v = {"kind": "pixabay", "query": query}
    if query in HIT_INDEX:
        v["hit_index"] = HIT_INDEX[query]
    return v

def visual_video(query):
    v = {"kind": "pixabay_video", "query": query}
    if query in HIT_INDEX:
        v["hit_index"] = HIT_INDEX[query]
    return v

# 20 quick questions. Correct letters are balanced exactly: A5 B5 C5 D5.
MCQ_SOURCE = [
    dict(stem="Amina is comparing national economies in a geography project. Which pair correctly shows a developing country followed by a developed country?",
         answer="Kenya and Germany", wrong=["Germany and Kenya", "South Africa and Kenya", "Kenya and Uganda"],
         why="Kenya is classified as developing, while Germany is a high-income developed economy.",
         clue="The order matters: developing first, developed second.", query="kenya city skyline"),
    dict(stem="Which early African civilization became famous for large stone enclosures and gold trading?",
         answer="Great Zimbabwe", wrong=["Kongo Kingdom", "Nubian Kingdom", "Egyptian Kingdom"],
         why="Great Zimbabwe is remembered for impressive stone architecture and its role in gold trade networks.",
         clue="Think of stone walls in southern Africa.", query="great zimbabwe ruins"),
    dict(stem="A weather club is matching instruments to what they measure. Which pair is correct?",
         answer="Anemometer — speed of wind", wrong=["Barometer — total rainfall", "Thermometer — air pressure", "Rain gauge — heat level"],
         why="An anemometer measures wind speed; pressure, temperature and rainfall use different instruments.",
         clue="Picture the small rotating cups in the wind.", query="weather station anemometer"),
    dict(stem="When did Kenya officially become a republic?",
         answer="12th December 1964", wrong=["1st June 1963", "20th October 1992", "12th June 1964"],
         why="Kenya became a republic on 12 December 1964, exactly one year after independence.",
         clue="The date is close to Jamhuri Day.", query="kenyan flag independence"),
    dict(stem="Which important latitude lies at twenty-three and a half degrees south of the Equator?",
         answer="Tropic of Capricorn", wrong=["Tropic of Cancer", "Antarctic Circle", "Prime Meridian"],
         why="The Tropic of Capricorn is the southern counterpart of the Tropic of Cancer at 23.5 degrees south.",
         clue="South points you toward Capricorn.", query="world map latitude lines"),
    dict(stem="Which arm of government interprets the law in Kenya?",
         answer="The Judiciary", wrong=["The National Police Service", "The Legislature", "The Executive"],
         why="Courts under the Judiciary interpret and apply the law.",
         clue="Think of courts and judges.", query="court of law kenya"),
    dict(stem="Which approach is most effective in encouraging Kenyans to obey the law willingly?",
         answer="Educating people on why laws matter", wrong=["Hiring additional police officers", "Rewarding every person who obeys the law", "Keeping every offender in prison"],
         why="Civic education builds understanding and voluntary compliance rather than depending only on force.",
         clue="Choose prevention through understanding.", query="students learning citizenship"),
    dict(stem="Which action is NOT a responsibility of a Kenyan citizen?",
         answer="Being dishonest", wrong=["Paying taxes", "Being patriotic", "Obeying laws"],
         why="Dishonesty is a vice; paying taxes, patriotism and obeying laws are civic responsibilities.",
         clue="Three options build the nation; one destroys trust.", query="kenyan citizens community"),
    dict(stem="What is the highest court in Kenya's judicial system?",
         answer="The Supreme Court", wrong=["The High Court", "A principal magistrate's court", "The Court of Appeal"],
         why="The Supreme Court is the highest court in Kenya.",
         clue="Its name tells you it is at the top.", query="supreme court kenya"),
    dict(stem="Which physical feature is shared by several countries in Eastern Africa?",
         answer="The Rift Valley", wrong=["The Indian Ocean", "Lake Victoria", "Mount Elgon"],
         why="The Rift Valley system cuts across several Eastern African countries.",
         clue="Think of a long depression crossing multiple countries.", query="east africa rift valley"),
    dict(stem="Which body is NOT one of Kenya's three arms of government?",
         answer="The Cabinet", wrong=["The Judiciary", "The Executive", "The Legislature"],
         why="The three arms are the Executive, Legislature and Judiciary; the Cabinet is part of the Executive.",
         clue="A cabinet is a body inside one arm, not an arm itself.", query="kenya parliament building"),
    dict(stem="On the mountain vegetation diagram, which zone is labelled P?",
         answer="Heath and moorland", wrong=["Bamboo forest", "Snow and bare rock", "Savanna grassland"],
         why="Zone P lies high on the mountain below the bare summit, where heath and moorland commonly grow.",
         clue="It is high, but not yet the snowy summit.", query="mountain vegetation zones", image=f"{MEDIA}/image1.jpeg"),
    dict(stem="Study the Africa climate map. Which climate is most closely associated with the shaded highland zones such as X, Y and N?",
         answer="Mountain climate", wrong=["Desert climate", "Tropical rainforest climate", "Mediterranean climate"],
         why="The shaded patches correspond to highland or mountainous areas, where altitude strongly moderates the climate.",
         clue="The shading follows highland areas rather than the whole Sahara.", query="africa climate map", image=f"{MEDIA}/image2.jpeg"),
    dict(stem="Which country is LEAST associated with desert conditions?",
         answer="Congo", wrong=["Chad", "Libya", "Egypt"],
         why="Congo lies mainly in the equatorial rainforest belt, unlike the dry northern countries listed.",
         clue="Look for the country near the equator and rainforest.", query="congo rainforest africa"),
    dict(stem="On the same map, what type of vegetation would most naturally occur in the shaded highland zone X?",
         answer="Mountain vegetation", wrong=["Desert scrub", "Mangrove forest", "Tropical grassland"],
         why="Highland areas support altitude-influenced mountain vegetation rather than mangrove, scrub or lowland grassland.",
         clue="Match the vegetation to altitude, not latitude alone.", query="sahara desert vegetation", image=f"{MEDIA}/image2.jpeg"),
    dict(stem="Which ocean current is marked S near the north-western coast of Africa?",
         answer="The cold Canary Current", wrong=["The warm Mozambique Current", "The warm Guinea Current", "The cold Benguela Current"],
         why="The current flowing near north-western Africa is the cold Canary Current.",
         clue="Look at the north-west, not the south-east.", query="canary current africa", image=f"{MEDIA}/image2.jpeg"),
    dict(stem="Which factor LEAST directly influences population distribution in Africa?",
         answer="Modern communication technology", wrong=["Climate", "Relief", "Soil fertility"],
         why="Climate, relief and soil directly affect settlement and farming; communication technology is less direct.",
         clue="Ask which factor does not decide where land can support people.", query="africa population settlement"),
    dict(stem="Which chapter of the Constitution of Kenya contains the Bill of Rights?",
         answer="Chapter Four", wrong=["Chapter Nine", "Chapter Six", "Chapter Fourteen"],
         why="Chapter Four of the Constitution contains the Bill of Rights.",
         clue="Rights come early in the Constitution.", query="constitution of kenya book"),
    dict(stem="Which option is NOT a recognized stage in the development of early humans?",
         answer="Young Stone Age", wrong=["Middle Stone Age", "Late Stone Age", "Early Stone Age"],
         why="Early, Middle and Late Stone Age are recognized stages; Young Stone Age is not.",
         clue="One name sounds like a paraphrase rather than a stage.", query="early human stone tools"),
    dict(stem="Which condition does NOT normally cause conflict in society?",
         answer="Upholding the rule of law", wrong=["Discrimination", "Poverty", "Unequal sharing of resources"],
         why="The rule of law helps resolve disputes; discrimination, poverty and inequality can generate conflict.",
         clue="Choose the condition that reduces conflict.", query="community conflict resolution"),
]
LETTER_ORDER = "ABCDABCDABCDABCDABCD"
MCQS = []
for i, source in enumerate(MCQ_SOURCE):
    letter = LETTER_ORDER[i]
    wrong = iter(source["wrong"])
    opts = [source["answer"] if L == letter else next(wrong) for L in LETTERS]
    MCQS.append(dict(stem=source["stem"], opts=opts, correct=letter, why=source["why"],
                     clue=source["clue"], query=source["query"], **({"image": source["image"]} if source.get("image") else {})))

ATTEMPT_LINES = [
    "Your turn. || Write your answer down — the countdown starts now.",
    "Now you try. || Pen on paper — your five seconds are coming.",
    "Attempt it yourself first. || The countdown begins in a moment.",
    "Pause and try it. || Write something down before the timer ends.",
]

STRUCTURED = [
    dict(
        stem="A class is given the Heri Area map.|a) Using the north arrow, describe the river's direction of flow.|b) Identify two ways people are using the land or services in the area.|c) Use the bar scale to estimate the straight-line distance from Heri School to the church.|d) Identify one physical feature located in the map's south-eastern corner.|e) Suggest two factors that may have attracted settlement to this area.|f) Estimate the tea farm's area in square kilometres.",
        short="Map-reading skills using the Heri Area map.",
        marks="(11mks)",
        image=f"{MEDIA}/image3.png",
        teach_a=("Start with direction and evidence. || The river enters from the north-west and leaves toward the south-east. || Human evidence includes farming, transport, trading or administration.",
                 "topographic map reading", ["River: north-west to south-east", "Activities: farming, transport", "Also trading or administration"]),
        teach_b=("For scale, compare distances with the printed bar scale. || The school-to-church distance is about one and a half times the eight-kilometre bar, giving roughly twelve kilometres. || The tea farm is about 2.7 km by 1.6 km, giving an area close to 4.3 square kilometres.",
                 "map scale measurement", ["Distance: approximately 12 km", "South-east: lake", "Tea farm area: about 4.3 km²"]),
        answer=["a) North-west to south-east",
                "b) Farming or tourism/transport;|trading or administration",
                "c) Approximately 12 km",
                "d) Lake",
                "e) Water availability;|access to road transport",
                "f) Approximately 4.3 km²"]),
    dict(
        stem="Residents of a semi-arid county notice bare hillsides, weaker soil and seasonal rivers drying earlier than before.|a) Explain what is meant by environmental degradation.|b) List three human activities that may have caused the problem.|c) Describe three ways the degradation affects local people.|d) Propose three practical actions the residents can take to restore and protect the environment.",
        short="Environmental degradation causes, effects and solutions.",
        marks="(10mks)",
        teach_a=("Environmental degradation means the deterioration of the environment through human activity. || In dry counties, deforestation, overgrazing and poor farming methods are major causes.",
                 "deforestation dry hills", ["Definition: deterioration of environment", "Deforestation", "Overgrazing", "Poor farming methods"]),
        teach_b=("The effects are connected. || Soil becomes less fertile, water scarcity increases, and vegetation or wildlife disappears. || Conservation reverses the damage through trees, controlled grazing and proper waste disposal.",
                 "tree planting kenya community", ["Soil erosion reduces fertility", "Rivers dry and water becomes scarce", "Plant trees and control grazing"]),
        answer=["a) Destruction or deterioration|of the environment",
                "b) Deforestation; overgrazing;|poor farming methods",
                "c) Reduced soil fertility;|water shortage; loss of vegetation/wildlife",
                "d) Plant trees; controlled grazing;|proper waste disposal"]),
    dict(
        stem="A geography club displays the two African heritage places shown.|a) Identify sites A and B.|b) Apart from the displayed places, identify two other African world heritage sites.|c) Explain two benefits of protecting such sites.|d) Recommend two ways of caring for the sites.|e) Identify one difficulty faced when conserving them.",
        short="African world heritage sites.",
        marks="(8mks)",
        image=f"{MEDIA}/heritage-composite.jpg",
        teach_a=("Read visual clues carefully. || The rock-cut church is the Rock-Hewn Churches of Lalibela in Ethiopia. || The forest reserve is Vallée de Mai in Seychelles.",
                 "lalibela ethiopia church", ["A: Rock-Hewn Churches of Lalibela", "B: Vallée de Mai", "Use visual evidence before naming"]),
        teach_b=("Other examples include Serengeti National Park and the Great Zimbabwe National Monument. || Heritage sites preserve culture and history while attracting tourists and foreign exchange.",
                 "serengeti national park", ["Serengeti National Park", "Great Zimbabwe National Monument", "They preserve culture and earn tourism income"]),
        answer=["a) A: Rock-Hewn Churches of Lalibela;|B: Vallée de Mai",
                "b) Serengeti National Park;|Great Zimbabwe National Monument",
                "c) Preserve history/culture;|attract tourists and foreign exchange",
                "d) Maintain and restore sites;|educate people about them",
                "e) Vandalism, pollution|or lack of funds"]),
    dict(
        stem="A learner compares the Aswan High Dam with Kenya's Seven Forks Scheme.|a) Match each project with the country in which it is found.|b) State two purposes for which the Aswan High Dam was established.|c) Describe two ways such river projects support economic development.|d) Identify two problems facing such projects and give a suitable response to each.",
        short="Multipurpose river projects.",
        marks="(8mks)",
        teach_a=("Place each project correctly. || Aswan High Dam is in Egypt, while the Seven Forks Scheme is on the Tana River in Kenya.",
                 "aswan high dam egypt", ["Aswan High Dam: Egypt", "Seven Forks Scheme: Kenya", "Multipurpose means several benefits"]),
        teach_b=("Such dams control floods and generate hydroelectric power. || They also create jobs and support irrigation, although siltation and pollution require dredging and waste management.",
                 "hydroelectric dam water", ["Control flooding", "Generate hydroelectric power", "Jobs and irrigation; manage siltation"]),
        answer=["a) Aswan High Dam: Egypt;|Seven Forks Scheme: Kenya",
                "b) Control flooding;|generate hydroelectric power",
                "c) Create employment;|support irrigation farming",
                "d) Siltation — dredging;|pollution — proper waste management"]),
    dict(
        stem="During a weather-station visit, learners open a Stevenson screen.|a) Using clear definitions, show how weather differs from climate.|b) Describe four design features of a Stevenson screen.|c) List three instruments normally housed inside the screen.|d) Describe two ways climate change affects human activities.",
        short="Weather, climate and the Stevenson screen.",
        marks="(9mks)",
        teach_a=("Weather is the atmosphere's condition at a particular time. || Climate is the average weather pattern of a place over a long period.",
                 "weather station instruments", ["Weather: short-term condition", "Climate: long-term average", "Do not interchange the terms"]),
        teach_b=("A Stevenson screen is white, raised, louvered and double-roofed. || It protects instruments such as thermometers and hygrometers while allowing air movement.",
                 "stevenson screen weather station", ["White and raised", "Louvered sides and double roof", "Thermometers and hygrometer inside"]),
        answer=["a) Weather is short-term;|climate is the long-term average",
                "b) Painted white; raised;|louvered sides; double slanting roof",
                "c) Maximum thermometer; minimum thermometer;|hygrometer",
                "d) Drought disrupts farming;|floods destroy property and transport"]),
    dict(
        stem="On a Mount Kenya field trip, learners observe vegetation changing with altitude.|a) List four factors that determine where different vegetation types grow.|b) Describe what vegetation in Africa's tropical regions typically looks like.|c) Explain two actions communities can take to protect vegetation.",
        short="Vegetation distribution and conservation.",
        marks="(8mks)",
        teach_a=("Vegetation responds to the environment. || Climate, soil type, relief and human activities all influence what grows where.",
                 "mountain vegetation kenya", ["Climate", "Soil type", "Relief or altitude", "Human activities"]),
        teach_b=("Tropical vegetation often has dense forest, tall trees and evergreen growth where rainfall is high. || Communities protect it through afforestation, reforestation and controlled grazing.",
                 "tropical forest africa", ["Dense forests and tall trees", "Evergreen growth in high rainfall", "Afforestation and controlled grazing"]),
        answer=["a) Climate; soil type;|relief; human activities",
                "b) Dense forests; tall trees;|evergreen vegetation in high-rainfall areas",
                "c) Afforestation or reforestation;|controlled grazing"]),
    dict(
        stem="A geology group studies crustal movements.|a) Explain how folding differs from faulting.|b) Identify two landforms that can result from faulting.|c) State two pieces of evidence used to support continental drift.|d) Describe the plate tectonics theory clearly enough for a labelled diagram.",
        short="Folding, faulting and plate tectonics.",
        marks="(8mks)",
        teach_a=("Folding is bending; faulting is breaking. || Compression bends rock layers into folds, while crustal stress can fracture and displace them.",
                 "rock layers geology", ["Folding: bending of rock layers", "Faulting: breaking and displacement", "Look for bend versus fracture"]),
        teach_b=("Faulting can form rift valleys and block mountains. || Continental drift is supported by fitting coastlines and similar fossils on separated continents. || Plate tectonics says crustal plates move slowly over the semi-molten mantle, causing earthquakes, folding and faulting.",
                 "east africa rift valley", ["Rift valleys and block mountains", "Coastlines fit; fossils match", "Plates move over the semi-molten mantle"]),
        answer=["a) Folding bends rock layers;|faulting breaks and displaces them",
                "b) Rift valleys; block mountains",
                "c) Coastlines fit together;|similar fossils occur on different continents",
                "d) The crust consists of moving plates;|their movement causes earthquakes, folding and faulting"]),
    dict(
        stem="A history class investigates early human development in Africa.|a) State two ways early humans obtained food or met economic needs.|b) Give three pieces of evidence that lead historians to call Africa the cradle of mankind.|c) Identify three important changes that occurred as humans evolved.|d) Describe two characteristics of microlithic tools.",
        short="Early humans and the cradle of mankind.",
        marks="(10mks)",
        teach_a=("Early humans survived through hunting, gathering and fishing. || Africa is called the cradle of mankind because early fossils and stone tools have been found there.",
                 "early humans africa", ["Hunting and gathering", "Fishing", "Early fossils and tools found in Africa"]),
        teach_b=("Human evolution involved upright posture, larger brains and improved tool use. || Microliths were small, sharp and carefully shaped.",
                 "ancient stone tools", ["Upright posture", "Larger brain size", "Microliths: small, sharp and shaped"]),
        answer=["a) Hunting and gathering; fishing",
                "b) Earliest fossils found in Africa;|earliest stone tools found there;|early humans believed to originate there",
                "c) Upright posture; larger brain;|use and improvement of tools",
                "d) Small in size;|sharp and well-shaped"]),
    dict(
        stem="Learners compare Ancient Egypt with the Swahili civilization.|a) State three conditions that helped Ancient Egypt grow into a strong civilization.|b) Name two present-day contributions inherited from Egyptian civilization.|c) Describe two ways the Swahili people sustained their civilization economically or socially.|d) Explain two cultural changes introduced through contact with early visitors.",
        short="Ancient Egypt and the Swahili civilization.",
        marks="(9mks)",
        teach_a=("Ancient Egypt grew because the Nile provided irrigation water, fertile silt and a transport route. || Its civilization later contributed writing and calendar systems.",
                 "river nile egypt", ["Nile water for irrigation", "Fertile silt and river transport", "Writing and calendar systems"]),
        teach_b=("Along the East African coast, the Swahili traded and fished. || Visitors introduced Islam and intermarried with local communities, influencing language, religion and customs.",
                 "swahili coast dhow", ["Coastal trade", "Fishing", "Islam and intermarriage influenced culture"]),
        answer=["a) Nile water for irrigation; fertile silt;|river transport and trade",
                "b) Writing system; calendar system",
                "c) Long-distance coastal trade;|fishing activities",
                "d) Introduction of Islam;|intermarriage with foreigners"]),
    dict(
        stem="A class debates the Indian Ocean slave trade.|a) State three methods traders used to capture or obtain enslaved people.|b) Identify two routes along which enslaved people were moved.|c) Explain two factors that encouraged the expansion of the trade.|d) Describe two ways the trade violated the dignity or rights of Africans.|e) State one way enslaved Africans resisted.",
        short="Indian Ocean slave trade.",
        marks="(10mks)",
        teach_a=("Enslaved people were captured through raids, warfare and kidnapping. || Trade moved along routes such as the East African coastal route and wider Indian Ocean networks.",
                 "indian ocean historical map", ["Raiding, warfare and kidnapping", "East African coastal route", "Indian Ocean trade networks"]),
        teach_b=("Demand for labour and existing trade routes helped the system grow. || Africans suffered family separation, torture and harsh treatment, but resisted through escape and revolt.",
                 "african resistance history", ["Demand for slave labour", "Families were separated", "Resistance included escape and revolt"]),
        answer=["a) Raiding; warfare; kidnapping",
                "b) East African coast to Arabia;|East African coast to India/islands",
                "c) High demand for labour;|existence of established trade routes",
                "d) Separation of families;|harsh treatment and torture",
                "e) Escaping or revolting"]),
    dict(
        stem="Learners compare pre-colonial African political systems and resistance.|a) Describe how political authority was organized among the Asante.|b) Explain two ways the Zulu kingdom opposed colonial expansion.|c) State one economic practice associated with the Ogiek and one associated with the Asante.|d) Explain two reasons Liberia escaped formal colonization.",
        short="African political organization and resistance.",
        marks="(8mks)",
        teach_a=("The Asante had centralized authority under the Asantehene and a chiefdom system. || The Zulu kingdom organized strong military resistance and united communities against colonial forces.",
                 "african kingdom history", ["Asantehene leadership", "Chiefdom system", "Zulu military resistance"]),
        teach_b=("The Ogiek depended heavily on forest hunting, gathering and honey, while the Asante practiced farming and trade. || Liberia avoided colonization because it was independent before partition and received United States protection.",
                 "liberia africa map", ["Ogiek: forest hunting, gathering and honey", "Asante: farming and trade", "Liberia was already independent"]),
        answer=["a) Asantehene leadership|and chiefdom organization",
                "b) Organized military resistance;|united communities against colonialists",
                "c) Ogiek: forest hunting/gathering/honey;|Asante: farming and trade",
                "d) It was independent before partition;|it was protected by the USA"]),
    dict(
        stem="A school launches a community service learning project.|a) Explain the meaning of community service learning.|b) Identify two challenges commonly affecting Kenyan communities.|c) Suggest a realistic solution for each challenge.|d) Describe one way citizens contribute to nation building.",
        short="Community service learning and citizenship.",
        marks="(5mks)",
        teach_a=("Community service learning combines service with learning. || Learners improve the community while gaining practical skills and knowledge.",
                 "students community service kenya", ["Service plus learning", "Improves the community", "Builds skills and knowledge"]),
        teach_b=("Problems such as poverty and unemployment need practical responses. || Job creation, education and skills training help citizens participate in national development.",
                 "kenya community development", ["Poverty and unemployment", "Create jobs", "Education and skills training"]),
        answer=["a) Activities that improve the community|while learners gain knowledge and skills",
                "b) Poverty; unemployment",
                "c) Job creation;|education and skills training",
                "d) Obey laws and participate|in development activities"]),
    dict(
        stem="During a life-skills lesson, learners discuss friendships and emotions.|a) Explain what peer pressure means.|b) State two possible effects of negative peer pressure.|c) Suggest two ways a learner can resist negative peer pressure.|d) Describe how emotional intelligence can help people solve family conflict peacefully.",
        short="Peer pressure and emotional intelligence.",
        marks="(5mks)",
        teach_a=("Peer pressure is influence from friends or age mates that affects decisions or behaviour. || It can lead to drug abuse or poor academic performance.",
                 "teenagers talking school", ["Influence from friends or age mates", "Can affect behaviour and decisions", "Possible drug abuse or poor performance"]),
        teach_b=("Resist negative pressure by choosing good friends and being assertive. || Emotional intelligence helps people control emotions, listen and solve family conflict peacefully.",
                 "students counselling support", ["Choose good friends", "Be assertive and confident", "Control emotions and communicate calmly"]),
        answer=["a) Influence from friends or age mates|that affects behaviour or decisions",
                "b) Drug abuse;|poor academic performance",
                "c) Choose good friends;|be assertive and confident",
                "d) It helps people control emotions|and resolve conflict peacefully"]),
]

EXAM_TIPS = {
    21: "Exam tip: with a bar scale, compare distances|directly because the bar scales with the map.",
    22: "Exam tip: separate causes, effects and solutions;|do not merge them into one list.",
    23: "Exam tip: name the exact heritage site,|not only the country where it is found.",
    24: "Exam tip: multipurpose means several benefits —|power, flood control, irrigation and jobs.",
    25: "Exam tip: weather is short-term;|climate is the long-term average.",
    26: "Exam tip: connect vegetation to climate,|soil, relief and human activity.",
    27: "Exam tip: folding bends rocks;|faulting breaks and displaces them.",
    28: "Exam tip: evidence means proof —|fossils, tools and archaeological discoveries.",
    29: "Exam tip: place civilizations correctly:|Egypt on the Nile, Swahili on the coast.",
    30: "Exam tip: explain injustice with human impact,|not just the word slavery.",
    31: "Exam tip: compare like with like —|political system, livelihood and resistance.",
    32: "Exam tip: every community problem needs|a realistic matching solution.",
    33: "Exam tip: assertiveness means a firm respectful no,|not aggression or silence.",
}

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
    if mode == 1:
        clue = q.get("clue") or "Use the key idea to remove the weak options before the reveal."
        beats.append(dict(id=f"q{n:02d}-clue", narration=f"Before the answer — think. || {clue}",
                          visual=visual_image(q.get("query", "technical workshop tools")),
                          overlay=dict(kind="list", title=f"Q{n} — THINK", lines=[clue], mix_sfx="data/sfx/whoosh.mp3")))
    if mode == 2:
        beats.append(dict(id=f"q{n:02d}-answer", narration=f"The answer is {q['correct']} — {ans_word}.",
                          visual={"kind": "none"},
                          overlay=dict(kind="qanswer", tag=tag, question=qtext, marks="",
                                       title=f"ANSWER - {q['correct']}", lines=[f"{q['correct']}. {ans_word}"], **extra),
                          mix_sfx="data/sfx/ding.mp3"))
        beats.append(dict(id=f"q{n:02d}-why", narration=q["why"], visual=visual_image(q.get("query", "technical workshop tools")),
                          overlay=dict(kind="list", title=f"WHY {q['correct']} WORKS", lines=[q["why"]], mix_sfx="data/sfx/whoosh.mp3")))
    else:
        beats.append(dict(id=f"q{n:02d}-answer", narration=f"The answer is {q['correct']} — {ans_word}. || {q['why']}", visual={"kind": "none"},
                          overlay=dict(kind="qanswer", tag=tag, question=qtext, marks="",
                                       title=f"ANSWER - {q['correct']}", lines=[f"{q['correct']}. {ans_word}", q["why"]], **extra),
                          mix_sfx="data/sfx/ding.mp3"))
    return beats


def teach_beat(bid, pack, title, mode="pixabay"):
    text, query, bullets = pack
    v = visual_video(query) if mode == "pixabay_video" else visual_image(query)
    return dict(id=bid, narration=text, visual=v,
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
    stem = "A weather learner wants to measure atmospheric pressure. Which instrument should the learner use?"
    opts = ["Rain gauge", "Barometer", "Wind vane", "Hygrometer"]
    qtext = stem + "|" + "|".join(f"{LETTERS[k]}. {o}" for k, o in enumerate(opts))
    tag = "BONUS CHALLENGE"
    out = [dict(id="bonus-read",
                narration="Hold on! || Bonus challenge. || This one tests sharp weather-instrument knowledge. || " + stem + " || " + " ".join(f"{LETTERS[k]}. {o}." for k, o in enumerate(opts)) + " || Five seconds — think carefully.",
                visual={"kind": "none"}, overlay=dict(kind="qread", tag=tag, question=qtext, marks="BONUS"))]
    for c in range(1, 6):
        out.append(dict(id=f"bonus-count{c}", sfx="data/sfx/tick-1s.mp3", visual={"kind": "none"},
                        overlay=dict(kind="qcount", tag=tag, question=qtext, marks="BONUS", number=6 - c)))
    out.append(dict(id="bonus-go", sfx="data/sfx/go.mp3", visual={"kind": "none"},
                    overlay=dict(kind="qcount", tag=tag, question=qtext, marks="BONUS", number=0)))
    out.append(dict(id="bonus-answer", narration="The answer is B — barometer. || A barometer measures atmospheric pressure, while a hygrometer measures humidity and a rain gauge measures rainfall.",
                    visual={"kind": "none"}, overlay=dict(kind="qanswer", tag=tag, question=qtext, marks="BONUS",
                    title="ANSWER - B", lines=["B. Barometer", "It measures atmospheric pressure"]), mix_sfx="data/sfx/ding.mp3"))
    return out


TOTAL_QUESTIONS = len(MCQS) + len(STRUCTURED)
beats = []
hook_question = "Did Kenya become a republic before or after independence?|A. Before independence|B. After independence"
beats.append(dict(id="intro-hook",
    narration="Prediction: did Kenya become a republic before or after independence? A before, B after. Three seconds.",
    visual={"kind": "none"}, overlay=dict(kind="qread", tag="PREDICTION CHALLENGE", question=hook_question, marks="3 SECONDS")))
for c in range(1, 4):
    beats.append(dict(id=f"intro-count{c}", sfx="data/sfx/tick-1s.mp3", visual={"kind": "none"},
                      overlay=dict(kind="qcount", tag="PREDICTION CHALLENGE", question=hook_question, marks="3 SECONDS", number=4 - c)))
beats.append(dict(id="intro-reveal",
    narration="B — after independence: December twelfth, nineteen sixty-four.",
    visual={"kind": "none"}, overlay=dict(kind="qanswer", tag="PREDICTION CHALLENGE", question=hook_question, marks="REVEAL",
    title="ANSWER", lines=["B. After independence", "Kenya became a republic on 12 December 1964"]), mix_sfx="data/sfx/ding.mp3"))
beats.append(title_beat("intro",
    f"Grade nine Social Studies End Term two: thirty-three questions. Attempt before each reveal. Let us begin.",
    "kenya students classroom", ["GRADE 9 SOCIAL STUDIES", "End Term 2 - Practice Paper"], f"ALL {TOTAL_QUESTIONS} QUESTIONS", video=True))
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
    f"That is the whole practice paper — {TOTAL_QUESTIONS} questions, plus the bonus challenge. || Now count your score. || Twenty-seven or more: excellent work. || Twenty to twenty-six: strong progress — patch the gaps. || Below twenty: do not panic; replay the questions you missed and attempt them again. || Drop your score in the comments. || The next revision challenge will be even tougher.",
    "kenya students studying", ["COMMENT YOUR SCORE", "Subscribe for the next paper"], "SECTION A + B"))

CONTEXT_SFX = {
    "sec-a": "data/sfx/pencil-writing.wav",
}
for beat in beats:
    sfx_path = CONTEXT_SFX.get(beat["id"])
    if sfx_path and Path(sfx_path).exists():
        if "mix_sfx" in beat:
            beat["mix_sfx"] = sfx_path
        else:
            beat.setdefault("overlay", {})["mix_sfx"] = sfx_path


# Learners may need longer than the visible countdown; make the pause option explicit.
for beat in beats:
    if beat.get("overlay", {}).get("kind") == "qcount":
        beat["overlay"]["pause_note"] = "PAUSE IF YOU NEED MORE TIME"

# Locally generated educational diagrams replace weak or culturally irrelevant stock results.
LOCAL_VISUALS = {
    "intro": "data/g9social/media/social-studies-collage.jpg",
    "sec-a": "data/g9social/media/social-studies-collage.jpg",
    "sec-b": "data/g9social/media/african-societies-map.png",
    "q02-clue": "data/g9social/media/great-zimbabwe-walls.png",
    "q05-clue": "data/g9social/media/latitude-lines.png",
    "q08-clue": "data/g9social/media/citizen-responsibilities.png",
    "q09-why": "data/g9social/media/judiciary-pyramid.png",
    "q11-clue": "data/g9social/media/kenya-government-arms.png",
    "q15-why": "data/g9social/media/image1.jpeg",
    "q17-clue": "data/g9social/media/population-factors.png",
    "q18-why": "data/g9social/media/bill-of-rights.png",
    "q20-clue": "data/g9social/media/conflict-resolution.png",
    "s22-teach-a": "data/g9social/media/environmental-degradation.png",
    "s22-teach-b": "data/g9social/media/environment-conservation.png",
    "s24-teach-a": "data/g9social/media/multipurpose-dam.png",
    "s25-teach-a": "data/g9social/media/weather-instruments.png",
    "s25-teach-b": "data/g9social/media/stevenson-screen.png",
    "s26-teach-b": "data/g9social/media/tropical-vegetation.png",
    "s27-teach-b": "data/g9social/media/plate-tectonics.png",
    "s28-teach-a": "data/g9social/media/early-humans-timeline.png",
    "s28-teach-b": "data/g9social/media/stone-tools.png",
    "s30-teach-a": "data/g9social/media/indian-ocean-routes.png",
    "s30-teach-b": "data/g9social/media/resistance-to-enslavement.png",
    "s31-teach-a": "data/g9social/media/african-societies-map.png",
    "s31-teach-b": "data/g9social/media/african-societies-map.png",
    "s32-teach-a": "data/g9social/media/community-service-learning.png",
    "s32-teach-b": "data/g9social/media/community-solutions.png",
    "s33-teach-a": "data/g9social/media/peer-pressure.png",
    "s33-teach-b": "data/g9social/media/emotional-intelligence.png",
}
for beat in beats:
    local = LOCAL_VISUALS.get(beat["id"])
    if local and Path(local).exists():
        beat["visual"] = {"kind": "image", "path": local}

script = dict(title="Grade 9 Social Studies End Term 2 - recreated walkthrough", voice="en-KE-ChilembaNeural", hook_style="prediction-first-active-recall", beats=beats)
Path("data/g9social/scenes-script.json").write_text(json.dumps(script, indent=1))
print("beats:", len(beats))
print("mcqs:", len(MCQS), "structured:", len(STRUCTURED), "total questions:", TOTAL_QUESTIONS)
print("letters:", Counter(q["correct"] for q in MCQS))
print("pixabay queries:", len({b["visual"].get("query") for b in beats if b.get("visual", {}).get("kind", "").startswith("pixabay")}))
