"""Generate the recreated Grade 7 Social Studies End Term 2 production script.

The questions are original recreations inspired by the source assessment's skills, not
verbatim copies. Correct answers are re-derived for the rewritten wording and every MCQ
letter is deliberately balanced. The source paper has 20 MCQs + 20 structured items
(40 questions, 100 marks); this recreation keeps the same scope and difficulty.
"""
import json
from pathlib import Path
from collections import Counter

MEDIA = "data/g7social/media"
LETTERS = ["A", "B", "C", "D"]

# Correct letters are balanced exactly: A5 B5 C5 D5 through LETTER_ORDER rotation.
MCQ_SOURCE = [
    dict(stem="During a planetarium visit, Grade 7 learners watch a model showing the Earth travelling once around the Sun in about 365 days. What is this movement called?",
         answer="Revolution", wrong=["Rotation", "Tilting", "Spinning"],
         why="Revolution is the movement of the Earth around the Sun, which takes about one year; rotation is the spinning on its own axis.",
         clue="Travelling around the Sun is different from spinning in place.", query="earth orbit sun", visual=f"{MEDIA}/earth-rotation.png"),
    dict(stem="A class discovers that when it is 4:00 p.m. in Nairobi, it is only 1:00 p.m. in Accra, Ghana. What causes this time difference?",
         answer="Difference in longitude", wrong=["Difference in latitude", "Difference in altitude", "The changing seasons"],
         why="Time changes with longitude: places further east experience time ahead of places further west.",
         clue="Think east and west, not north and south.", query="longitude time zones", visual=f"{MEDIA}/time-zones-east.png"),
    dict(stem="A teacher asks learners why the Equator is important. Which answer is correct?",
         answer="It divides the Earth into Northern and Southern hemispheres", wrong=["It separates day from night", "It divides the Earth into Eastern and Western hemispheres", "It marks the boundary between continents"],
         why="The Equator is the zero-degree latitude line dividing the Earth into Northern and Southern hemispheres.",
         clue="North and south — not east and west.", query="equator earth globe", visual=f"{MEDIA}/latitude-lines.png"),
    dict(stem="During a geography quiz, learners are asked to name the largest ocean on Earth. What is the correct answer?",
         answer="The Pacific Ocean", wrong=["The Atlantic Ocean", "The Indian Ocean", "The Arctic Ocean"],
         why="The Pacific is the largest and deepest ocean, covering about a third of the Earth's surface.",
         clue="Think big — the ocean that touches Asia, Australia and the Americas.", query="pacific ocean map", visual=f"{MEDIA}/africa-features.png"),
    dict(stem="A school environmental club plants trees on a sloping field to control soil erosion. How do the trees help?",
         answer="Their roots hold the soil firmly together", wrong=["They dry out the soil completely", "They make the soil slippery", "They attract rainfall to the area"],
         why="Tree roots bind soil particles together and the leaves reduce the impact of raindrops, so topsoil is not washed away.",
         clue="Look underground for the answer.", query="tree roots soil", visual=f"{MEDIA}/environment-conservation.png"),
    dict(stem="Learners watch a documentary about the Great Zimbabwe Kingdom. What was it especially famous for?",
         answer="Impressive stone architecture", wrong=["Iron steam engines", "Glass skyscrapers", "Concrete highways"],
         why="Great Zimbabwe is famous for its massive stone walls and enclosures built without mortar, such as the Great Enclosure.",
         clue="Think of the great stone walls still standing today.", query="great zimbabwe ruins", visual=f"{MEDIA}/great-zimbabwe-walls.png"),
    dict(stem="Scientists trace the origin of early humans to East Africa mainly because of",
         answer="fossil remains discovered at sites such as Olduvai Gorge", wrong=["the presence of fertile farming soils", "early kingdoms that existed nearby", "trade routes along the coast"],
         why="Fossils of early humans and their tools found at sites like Olduvai Gorge and Koobi Fora provide direct evidence of human origins in East Africa.",
         clue="Evidence buried in the ground tells the story.", query="olduvai fossils archaeology", visual=f"{MEDIA}/early-humans-timeline.png"),
    dict(stem="A museum guide explains that archaeologists use carbon dating on excavated objects. What is carbon dating used for?",
         answer="Finding out the age of artefacts and fossils", wrong=["Determining the language of artefacts", "Testing the chemical composition of soil", "Preserving fossils from damage"],
         why="Carbon dating measures the remaining radioactive carbon in once-living material to estimate how old it is.",
         clue="It answers the question: how old is this object?", query="carbon dating archaeology", visual=f"{MEDIA}/historical-evidence.png"),
    dict(stem="The Asante Kingdom, famous for its golden stool, was located in which present-day country?",
         answer="Ghana", wrong=["Nigeria", "Sudan", "Ethiopia"],
         why="The Asante Kingdom was a powerful West African kingdom in present-day Ghana.",
         clue="Think West Africa, the land of the golden stool.", query="asante ghana africa", visual=f"{MEDIA}/africa-features.png"),
    dict(stem="Early trade along the East African coast grew mainly because of",
         answer="monsoon winds that powered sailing boats", wrong=["the discovery of diamonds inland", "the construction of tarmac roads", "the arrival of missionary societies"],
         why="Monsoon winds reversed direction with the seasons, allowing sailing dhows to travel to and from the East African coast reliably.",
         clue="Sailors needed wind to cross the ocean.", query="dhow monsoon winds", visual=f"{MEDIA}/indian-ocean-routes.png"),
    dict(stem="A shopkeeper checks whether a Kenyan banknote is genuine by holding it up to the light. Which security feature is she looking for?",
         answer="A watermark image", wrong=["The signature of the President", "A portrait of a wild animal", "Bright attractive colours"],
         why="Genuine Kenyan notes have a watermark visible when held up to the light, among other security features.",
         clue="The hidden image only appears in the light.", query="kenya currency banknote", visual=f"{MEDIA}/currency-security.png"),
    dict(stem="During a science club discussion, learners are asked which planet is known as the Red Planet. What is the correct answer?",
         answer="Mars", wrong=["Jupiter", "Venus", "Saturn"],
         why="Mars appears reddish because of iron-rich dust on its surface, so it is called the Red Planet.",
         clue="Its rusty colour gives it away.", query="mars red planet", visual=f"{MEDIA}/solar-system.png"),
    dict(stem="Learners act a skit in which two disagreeing groups discuss and reach an agreement peacefully. Which life skill are they demonstrating?",
         answer="Negotiation", wrong=["Withdrawal", "Avoidance", "Competition"],
         why="Negotiation means discussing a disagreement calmly to reach an agreement acceptable to both sides.",
         clue="Both sides talk until both sides win.", query="students negotiation discussion", visual=f"{MEDIA}/conflict-resolution.png"),
    dict(stem="Which body is responsible for maintaining internal peace and security in Kenya?",
         answer="The National Police Service", wrong=["The National Museums of Kenya", "The Kenya Red Cross Society", "The Teachers Service Commission"],
         why="The National Police Service is constitutionally responsible for maintaining law and order inside Kenya.",
         clue="Look for the body whose daily work is keeping law and order.", query="kenya police service", visual=f"{MEDIA}/law-order.png"),
    dict(stem="A learner from Marsabit explains that her community practices pastoralism mainly because the area",
         answer="receives very low rainfall", wrong=["has rocky unproductive land", "is crossed by many large rivers", "has extremely fertile soils"],
         why="In dry areas with low and unreliable rainfall, crop farming is difficult, so communities keep livestock such as cattle, goats and camels.",
         clue="Water decides what people farm.", query="pastoralism cattle kenya", visual=f"{MEDIA}/pastoralism-diagram.png"),
    dict(stem="During a clean-up day, learners collect plastic bottles and take them to a recycling centre. What does this activity mainly promote?",
         answer="Environmental conservation", wrong=["Waste production", "Air pollution", "Soil exhaustion"],
         why="Recycling reduces waste in the environment, so it is a direct act of environmental conservation.",
         clue="Recycling protects rather than destroys.", query="plastic recycling africa", visual=f"{MEDIA}/environment-conservation.png"),
    dict(stem="Which of these statements about democracy is TRUE?",
         answer="Citizens participate in making decisions", wrong=["Citizens are forced to vote for one leader", "Leaders are always chosen by inheritance", "All power belongs to the army"],
         why="In a democracy, power belongs to the people, who participate in decision-making, usually by choosing leaders through free elections.",
         clue="Democracy puts power in the hands of the people.", query="democracy voting africa", visual=f"{MEDIA}/democracy-ballot.png"),
    dict(stem="A learner finds extra change in her shopping and immediately returns it to the shopkeeper. Which value is she showing?",
         answer="Honesty", wrong=["Obedience", "Generosity", "Humility"],
         why="Honesty means telling the truth and doing what is right, such as returning what does not belong to you.",
         clue="Doing the right thing when nobody is watching.", query="honesty values kenya", visual=f"{MEDIA}/personal-values.png"),
    dict(stem="Two neighbouring families disagree over a shared water point. What is the BEST peaceful method of resolving their dispute?",
         answer="Mediation", wrong=["Fighting it out", "Ignoring each other forever", "Spreading rumours about each other"],
         why="Mediation uses a neutral third party to help both sides reach a peaceful agreement.",
         clue="A neutral helper guides the two sides to agree.", query="mediation community peace", visual=f"{MEDIA}/conflict-resolution.png"),
    dict(stem="Learners agree to plant trees around their school compound and care for them. What does this activity mainly promote?",
         answer="Patriotism", wrong=["Conflict", "Pollution", "Deforestation"],
         why="Caring for the school and the environment shows love and service to one's country and community — an aspect of patriotism.",
         clue="Serving your country starts with small acts of care.", query="tree planting kenya school", visual=f"{MEDIA}/environment-conservation.png"),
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
    # 21 — mapwork, recreated around an original sketch map of Kwea Area
    dict(
        stem="Study the map of Kwea Area provided and use it to answer the questions that follow.|a) State the direction towards which land in Kwea Area is likely to slope.|b) Using the scale, estimate the length of the murram road.|c) Outline two economic activities carried out in Kwea Area.|d) Write down two social services available in Kwea Town.",
        short="Mapwork: reading the Kwea Area map.",
        marks="(7mks)",
        image=f"{MEDIA}/kwea-area-map.png",
        teach_a=("Read the map key first, then the positions. || The river flows north-west into Lake Kwea, so the land slopes towards the north west. || Water always flows downhill, so rivers reveal the slope.",
                 "map reading skills", ["The river flows towards the north west", "Land slopes towards the north west", "Rivers flow downhill"]),
        teach_b=("Use the scale bar to measure the murram road — it matches about six kilometres. || The maize farm, cattle ranch and market show farming and trading activities. || The school, church and hospital show education, worship and health services.",
                 "map scale measurement", ["Road is about 6 kilometres", "Economic activities: farming and trading", "Services: education, worship, health"]),
        answer=["a) Towards the north west",
                "b) About 6 kilometres",
                "c) Crop farming; cattle rearing;|trading; fishing",
                "d) Education; health;|worship; security services"]),
    # 22 — Africa physical features
    dict(
        stem="An atlas page shows the outline of Africa.|a) Which ocean lies along the western side of Africa?|b) Which vast desert covers most of North Africa?|c) Which great river flows northwards into the Mediterranean Sea?",
        short="Africa physical mapwork.",
        marks="(3mks)",
        image=f"{MEDIA}/africa-features.png",
        teach_a=("Read a map by direction first. || The ocean on the western side of the African continent is the Atlantic Ocean. || The Indian Ocean lies on the eastern side.",
                 "atlantic ocean africa", ["West of Africa: Atlantic Ocean", "East of Africa: Indian Ocean"]),
        teach_b=("The huge desert across North Africa is the Sahara Desert. || The river rising in East Africa and flowing north through Egypt into the Mediterranean is the River Nile — the longest river in the world.",
                 "sahara nile africa", ["North: Sahara Desert", "River Nile flows north to the Mediterranean", "Nile is the world's longest river"]),
        answer=["a) Atlantic Ocean", "b) Sahara Desert", "c) River Nile"]),
    # 23 — Kenya neighbours + scale
    dict(
        stem="Your class opens an atlas at the page showing East Africa.|a) Give two countries that share a boundary with Kenya.|b) Why is a scale included on a map? Give one reason.",
        short="Kenya's neighbours and the use of a scale.",
        marks="(3mks)",
        teach_a=("Kenya has five neighbours. || Uganda is to the west, Tanzania to the south, Ethiopia to the north, Somalia to the east, and South Sudan to the north west.",
                 "kenya neighbours map", ["Uganda — west", "Tanzania — south", "Ethiopia, Somalia, South Sudan — north and east"]),
        teach_b=("A scale turns map distance into real distance. || It is used to measure the actual distance between places on the ground.",
                 "map scale", ["Scale converts map distance", "into real ground distance"]),
        answer=["a) Uganda; Tanzania; Ethiopia;|Somalia; South Sudan — any two",
                "b) Measuring actual ground distance|between places"]),
    # 24 — rotation vs revolution
    dict(
        stem="A science club compares how the Earth moves.|a) What is meant by the rotation of the Earth?|b) Give two ways in which rotation differs from revolution.",
        short="Rotation versus revolution.",
        marks="(3mks)",
        teach_a=("Rotation is the spinning of the Earth on its own axis. || One complete rotation takes about twenty-four hours and causes day and night.",
                 "earth rotation axis", ["Rotation: spinning on its axis", "Takes 24 hours", "Causes day and night"]),
        teach_b=("Revolution is the movement of the Earth around the Sun. || It takes about 365 days — one year — and causes the seasons.",
                 "earth revolution sun", ["Revolution: movement around the Sun", "Takes 365 days", "Causes the seasons"]),
        answer=["a) Spinning of the Earth|on its own axis",
                "b) Rotation takes 24 hours and causes day and night;|revolution takes 365 days and causes seasons"],
        visual=f"{MEDIA}/earth-rotation.png"),
    # 25 — earth structure + origin theories
    dict(
        stem="Look at this cross-section drawing of the Earth's layers.|a) Name the parts labelled L and M.|b) Give two theories that scientists use to explain how the Earth began.",
        short="Structure of the Earth and theories of origin.",
        marks="(4mks)",
        image=f"{MEDIA}/earth-structure.png",
        teach_a=("Read a structure diagram from outside to inside. || L is the crust — the thin outer layer on which we live. || M is the mantle — the thick middle layer beneath the crust.",
                 "earth crust mantle", ["L: crust — the outer layer", "M: mantle — the middle layer", "The core lies at the centre"]),
        teach_b=("Scientists have proposed several theories about how the Earth began. || The passing star theory, the nebular theory and the big bang theory are the three main examples.",
                 "origin of earth theories", ["Passing star theory", "Nebular theory", "Big bang theory"]),
        answer=["a) L: Crust; M: Mantle",
                "b) Passing star theory; nebular theory;|big bang theory — any two"]),
    # 26 — solar system components
    dict(
        stem="Your teacher pins up a drawing of the solar system marked with the letters E and F.|a) Name the star found at the centre of the solar system.|b) Name the small rocky object labelled F, which burns up when it enters the atmosphere.",
        short="Components of the solar system.",
        marks="(2mks)",
        image=f"{MEDIA}/solar-system.png",
        teach_a=("The solar system is built around one star. || The Sun is the star at the centre, and all the planets revolve around it.",
                 "the sun solar system", ["The Sun is a star", "Planets revolve around it"]),
        teach_b=("Small rocky bodies sometimes fall towards the Earth. || A meteor is a piece of rock or metal that burns up as it enters the atmosphere — often seen as a shooting star.",
                 "meteor shooting star", ["E: the Sun", "F: a meteor", "Meteors burn up in the atmosphere"]),
        answer=["a) The Sun", "b) A meteor"]),
    # 27 — types of maps
    dict(
        stem="Your teacher displays three different examples of maps in class.|Write down two types of maps.",
        short="Types of maps.",
        marks="(2mks)",
        teach_a=("Maps are grouped by what they show. || Sketch maps are simple drawings, atlas maps are collections in books, and topographical maps show both natural and human features in detail.",
                 "types of maps", ["Sketch maps", "Atlas maps", "Topographical maps"]),
        teach_b=("Remember the three types together: sketch, atlas, topographical. || Exam answers need only the types you are asked for — two correct types earn full marks here.",
                 "atlas topographical sketch", ["Name exactly what is asked", "Any two types earn the marks"]),
        answer=["Sketch maps; atlas maps;|topographical maps — any two"],
        visual=f"{MEDIA}/map-types.png"),
    # 28 — weather definition + weather station siting
    dict(
        stem="Your class wants to build a weather station for the school.|a) What is meant by the term weather?|b) Give two things learners should think about when choosing where to place the weather station.",
        short="Weather and siting a weather station.",
        marks="(4mks)",
        teach_a=("Weather is the condition of the atmosphere of a place at a particular time. || It can change within hours — unlike climate, which is measured over many years.",
                 "weather atmosphere", ["Weather: atmosphere at a particular time", "It changes quickly", "Climate is long-term"]),
        teach_b=("Instruments must measure the true conditions of the open atmosphere. || Site the station in an open place, on level ground, away from buildings and trees that would block wind and rain.",
                 "weather station siting", ["Open place", "Level ground", "Away from buildings and trees"]),
        answer=["a) The condition of the atmosphere|of a place at a particular time",
                "b) An open place; level ground;|away from buildings and trees — any two"],
        visual=f"{MEDIA}/weather-station.png"),
    # 29 — weather instruments image question
    dict(
        stem="Study the two weather instruments in the diagram.|a) Name instrument A.|b) Name instrument B.",
        short="Weather measuring instruments.",
        marks="(2mks)",
        image=f"{MEDIA}/weather-instruments-g7.png",
        teach_a=("Instrument A has the letters N, S, E and W around a rotating arrow. || Those direction letters are the giveaway — a wind vane shows the direction from which the wind is blowing.",
                 "wind vane direction", ["A: wind vane", "Shows wind direction", "N, S, E, W letters are the clue"]),
        teach_b=("Instrument B is a funnel leading into a graduated container. || A rain gauge collects and measures the amount of rainfall in millimetres.",
                 "rain gauge rainfall", ["B: rain gauge", "Measures rainfall amount", "Funnel directs rain into the measure"]),
        answer=["a) Wind vane", "b) Rain gauge"]),
    # 30 — fieldwork data collection and presentation
    dict(
        stem="Your class plans a fieldwork study of activities at the local market.|a) Describe two ways the learners can gather information during the study.|b) Give two ways they can present their findings afterwards.",
        short="Fieldwork data collection and presentation.",
        marks="(4mks)",
        teach_a=("Collection methods put the researcher in direct contact with information. || Observation means watching and recording what happens. || Interviews mean asking people questions directly. || Questionnaires are written questions given to respondents.",
                 "fieldwork observation interview", ["Observation", "Interviews", "Questionnaires"]),
        teach_b=("Presentation turns raw data into something readers understand. || Tables organise data in rows and columns. || Graphs compare values clearly, and charts present information visually.",
                 "graphs tables charts", ["Tables: rows and columns", "Graphs: clear comparison", "Charts: visual information"]),
        answer=["a) Observation; interviews;|questionnaires — any two",
                "b) Tables; graphs;|charts — any two"]),
    # 31 — fieldwork challenges and solutions
    dict(
        stem="Fieldwork does not always go according to plan.|Write down two problems learners can face during fieldwork and suggest how each problem can be solved.",
        short="Fieldwork challenges and solutions.",
        marks="(2mks)",
        teach_a=("Real fieldwork rarely goes perfectly. || Bad weather can interrupt observations, so carry protective clothing. || Uncooperative respondents may refuse to answer, so be polite and explain the purpose first.",
                 "fieldwork challenges", ["Bad weather — carry protective clothing", "Uncooperative respondents — be polite and explain"]),
        teach_b=("Plan ahead for the common problems. || Transport difficulties are solved by arranging transport early. || Shortage of funds is solved by preparing a budget before the study.",
                 "fieldwork planning solutions", ["Transport — arrange it early", "Lack of funds — prepare a budget", "Every challenge needs a matching solution"]),
        answer=["Bad weather — carry protective clothing;|transport problems — arrange transport early;|lack of funds — prepare a budget — any two pairs"]),
    # 32 — passing star theory
    dict(
        stem="Explain how the passing star theory says the Earth was formed.",
        short="The passing star theory.",
        marks="(2mks)",
        teach_a=("The passing star theory tells a story of near collision. || Long ago, a large star passed very close to the Sun. || Its gravitational pull dragged hot gases out of the Sun.",
                 "passing star theory", ["A star passed near the Sun", "Gravity pulled out hot gases"]),
        teach_b=("The story continues to the birth of planets. || The hot gases cooled down and condensed, forming the planets — including the Earth. || That is why this is a theory about the origin of the Earth.",
                 "origin of earth theory", ["Hot gases cooled and condensed", "Planets formed — including Earth"]),
        answer=["A star passed near the Sun and pulled out hot gases;|the gases cooled and condensed|to form the planets, including the Earth"],
        visual=f"{MEDIA}/passing-star.png"),
    # 33 — history definition + sources
    dict(
        stem="A new learner asks what the subject of history is about.|a) What is history?|b) Give three places or materials where historians find information about the past.",
        short="History and its sources.",
        marks="(5mks)",
        teach_a=("History is the study of past events — what people did and how societies developed. || Without evidence there is no history, so historians depend on sources.",
                 "history past events", ["History: study of past events", "Evidence comes from sources"]),
        teach_b=("Sources fall into familiar groups. || Oral traditions pass information by word of mouth. || Written records preserve information in documents and books. || Archaeology studies physical remains like tools, pottery and ruins.",
                 "sources of history", ["Oral traditions", "Written records", "Archaeology"]),
        answer=["a) The study of past events",
                "b) Oral traditions; written records;|archaeology — fossils and remains"],
        visual=f"{MEDIA}/historical-evidence.png"),
    # 34 — oral traditions advantages
    dict(
        stem="Give two reasons why oral traditions are useful when studying the past.",
        short="Advantages of oral traditions.",
        marks="(2mks)",
        teach_a=("Oral tradition is information passed by word of mouth from one generation to the next. || It is easy to pass on, because it needs no machines or books — people simply tell the stories.",
                 "oral tradition storytelling", ["Passed by word of mouth", "Easy to pass on — no equipment needed"]),
        teach_b=("Oral traditions carry the culture of a community. || They preserve customs, values and events that were never written down, keeping the community's memory alive.",
                 "african culture tradition", ["Preserves culture and traditions", "Captures events never written down"]),
        answer=["Easy to pass from one generation to another;|preserves culture, customs and traditions;|captures information never written down — any two"]),
    # 35 — early humans movement and adaptation
    dict(
        stem="A history class discusses the life of early humans.|a) Give two causes that made early humans keep moving from one place to another.|b) Write down two ways early humans coped with the environment they lived in.",
        short="Early humans: movement and adaptation.",
        marks="(4mks)",
        teach_a=("Early humans moved because survival demanded it. || They moved in search of food and water, escaped from enemies, and followed animals or moved when the climate changed.",
                 "early humans migration", ["Searching for food and water", "Escaping enemies", "Following climate and animals"]),
        teach_b=("Adaptation means fitting into the environment to survive. || Early humans made tools, hunted animals, built shelters, wore animal skins and learned to grow crops.",
                 "early humans tools shelter", ["Making tools", "Hunting and building shelters", "Growing crops"]),
        answer=["a) Search for food; search for water;|escaping enemies; climate changes — any two",
                "b) Making tools; hunting; building shelters;|growing crops — any two"],
        visual=f"{MEDIA}/early-humans-timeline.png"),
    # 36 — ancient Egypt
    dict(
        stem="Your class studies the civilization that grew along the Nile.|a) Write down three achievements of Ancient Egypt.|b) Which river made the development of Ancient Egypt possible?",
        short="Achievements of Ancient Egypt.",
        marks="(4mks)",
        teach_a=("Ancient Egypt left achievements the world still admires. || The pyramids were massive royal tombs built of stone. || Egyptians also developed a writing system called hieroglyphics, irrigation farming, mathematics and medicine.",
                 "egypt pyramids hieroglyphics", ["Pyramids", "Hieroglyphics writing", "Irrigation, mathematics, medicine"]),
        teach_b=("The Nile was everything to Egypt. || Its floods deposited fertile silt, its water fed irrigation, and it carried boats for trade and transport. || That is why Egypt was called the gift of the Nile.",
                 "river nile egypt", ["River Nile", "Fertile silt and irrigation water", "Transport and trade"]),
        answer=["a) Building pyramids; a writing system;|irrigation farming; mathematics and medicine — any three",
                "b) River Nile"],
        visual=f"{MEDIA}/egypt-pyramids.png"),
    # 37 — Kingdom of Kongo
    dict(
        stem="In Central Africa, the Kongo Kingdom grew powerful under its kings.|a) Write down two duties performed by the King, who was called the Manikongo.|b) Give two causes of the fall of the Kongo Kingdom.",
        short="The Kingdom of Kongo.",
        marks="(4mks)",
        teach_a=("The Manikongo was the centre of power. || He led the kingdom, settled disputes, controlled trade and organised the protection of the kingdom.",
                 "kingdom leadership africa", ["Led the kingdom", "Settled disputes", "Controlled trade and defence"]),
        teach_b=("Several forces weakened the kingdom. || Civil wars divided the people, the slave trade robbed the kingdom of its people, and European invasion and weak leadership completed the decline.",
                 "decline of kingdoms africa", ["Civil wars", "Slave trade", "European invasion; weak leadership"]),
        answer=["a) Led the kingdom; settled disputes;|controlled trade; protected the kingdom — any two",
                "b) Civil wars; slave trade;|European invasion — any two"],
        visual=f"{MEDIA}/kongo-kingdom.png"),
    # 38 — irrigation and early agriculture
    dict(
        stem="Farming changed the life of ancient African communities.|a) Which ancient device did the Egyptians use to lift water from the river for irrigation?|b) Give one crop that was grown by early African farmers.|c) Write down two ways in which farming improved the life of ancient communities.",
        short="Early agriculture in Africa.",
        marks="(4mks)",
        image=f"{MEDIA}/shadoof.jpeg",
        teach_a=("The device has a long balanced lever with a bucket at one end and a counterweight at the other. || It is the shadoof, used along the Nile to lift water into irrigation channels.",
                 "shadoof irrigation egypt", ["The shadoof", "Lever and bucket lift water", "Used along the Nile"]),
        teach_b=("Early farmers grew cereal crops such as millet, sorghum, wheat and barley. || Agriculture provided food, created work, encouraged permanent settlement and led to trade in surplus produce.",
                 "early agriculture crops", ["Millet, sorghum, wheat, barley — any one", "Benefits: food and settlement", "Led to trade and jobs"]),
        answer=["a) The shadoof",
                "b) Millet; sorghum; wheat;|barley — any one",
                "c) Provided food; encouraged settlement;|created jobs; led to trade — any two"],
        visual=f"{MEDIA}/shadoof-parts.png"),
    # 39 — Indian ocean trade
    dict(
        stem="Long ago, sailors connected the East African coast with Arabia, Persia and India by sea.|a) Why did traders make these long sea journeys? Give the main reason.|b) Write down two items that were exchanged along this sea route.",
        short="The Indian Ocean trade.",
        marks="(4mks)",
        teach_a=("Trade exists to exchange what one side has for what it lacks. || These sea journeys happened because both sides wanted to exchange goods — coastal communities wanted foreign products and foreign traders wanted African goods.",
                 "indian ocean trade dhow", ["Main reason: exchange of goods", "Obtaining foreign products", "Earning wealth"]),
        teach_b=("The cargo tells the story. || From Africa went gold, ivory, slaves and animal skins. || Into Africa came cloth, beads, spices, porcelain and weapons.",
                 "gold ivory trade goods", ["Exported: gold, ivory, slaves", "Imported: cloth, beads, spices", "Trade moved both ways"]),
        answer=["a) Exchange of goods — to obtain foreign products|and earn wealth",
                "b) Gold; ivory; slaves;|cloth; beads; spices — any two"],
        visual=f"{MEDIA}/indian-ocean-routes.png"),
    # 40 — citizenship and national symbols
    dict(
        stem="Your class discusses the symbols and duties of citizenship in Kenya.|a) Write down two colours found on the National Flag of Kenya.|b) Give two occasions when Kenyans sing the National Anthem.|c) Write down one duty of a good citizen.",
        short="National symbols and citizen responsibility.",
        marks="(5mks)",
        image=f"{MEDIA}/kenya-flag.png",
        teach_a=("The Kenyan flag has four colours: black, red, green and white. || Black stands for the people, red for the blood shed during the struggle, green for the natural wealth, and white for peace.",
                 "kenya national flag", ["Black — the people", "Red — the struggle", "Green — natural wealth; white — peace"]),
        teach_b=("The anthem is sung at national celebrations, school assemblies and important public events. || Good citizens obey the law, pay taxes, protect public property and vote responsibly.",
                 "kenya anthem citizenship", ["National celebrations and assemblies", "Obey laws; pay taxes", "Protect public property; vote responsibly"]),
        answer=["a) Black; red; green;|white — any two",
                "b) National celebrations; school assemblies;|public events — any two",
                "c) Obeying laws; paying taxes;|protecting public property — any one"]),
    # 41 — life skills: assertiveness
    dict(
        stem="Your life skills teacher introduces the topic of self-expression.|a) What is assertiveness?|b) Give two benefits of being an assertive person.",
        short="Assertiveness.",
        marks="(4mks)",
        teach_a=("Assertiveness means expressing your feelings and opinions confidently without violating the rights of other people. || It is neither aggressive nor passive — it is firm but respectful.",
                 "assertiveness confidence", ["Express yourself confidently", "Respect the rights of others", "Firm but not aggressive"]),
        teach_b=("Assertiveness pays off. || It builds self-confidence, helps a person resist negative peer pressure, and improves communication with others.",
                 "self confidence peer pressure", ["Builds self-confidence", "Resists negative peer pressure", "Improves communication"]),
        answer=["a) Expressing feelings and opinions confidently|without violating others' rights",
                "b) Builds self-confidence; resists peer pressure;|improves communication — any two"],
        visual=f"{MEDIA}/peer-pressure.png"),
    # 42 — life skills: resisting peer pressure
    dict(
        stem="Write down one life skill a learner can use to say no to negative peer pressure.",
        short="Resisting negative peer pressure.",
        marks="(1mks)",
        teach_a=("Peer pressure works on people who doubt themselves. || Decision-making skills help a learner choose what is right instead of copying the crowd.",
                 "decision making skills", ["Decision-making", "Choose right over the crowd"]),
        teach_b=("Several skills protect a learner: assertiveness, self-awareness and refusal skills all work. || Any one correct skill earns the mark — but the skill must name an ability, not just a good behaviour.",
                 "refusal skills", ["Assertiveness", "Self-awareness and refusal skills", "Name an ability, not a behaviour"]),
        answer=["Assertiveness; decision-making;|self-awareness; refusal skills — any one"],
        visual=f"{MEDIA}/peer-pressure.png"),
]
# NOTE: the source paper ends its structured section with short citizenship/life-skills
# items; this recreation keeps them as separate questions, so our paper has 42 total.

EXAM_TIPS = {
    21: "Exam tip: rivers flow downhill — they always|reveal the direction of the slope.",
    22: "Exam tip: learn the big map first — Sahara, Nile,|Atlantic and the Equator appear again and again.",
    23: "Exam tip: name any two correct answers even when|more are asked — accuracy beats guessing five.",
    24: "Exam tip: rotation spins on the axis;|revolution travels around the Sun.",
    25: "Exam tip: read structure diagrams from the outside|to the inside: crust, mantle, core.",
    26: "Exam tip: a shooting star is not a star at all —|it is a meteor burning up.",
    27: "Exam tip: write exactly the number asked —|two types means two types.",
    28: "Exam tip: weather changes hourly; climate is|the long-term average. Do not confuse them.",
    29: "Exam tip: direction letters mean wind vane;|a funnel and measure mean rain gauge.",
    30: "Exam tip: collecting is gathering information;|presenting is showing it clearly afterwards.",
    31: "Exam tip: pair every challenge with its solution —|an unpaired answer earns half the marks.",
    32: "Exam tip: tell the theory as a story: star passes,|gases pulled, gases cool, planets form.",
    33: "Exam tip: sources answer the question —|how do historians know what happened?",
    34: "Exam tip: an advantage must explain a benefit,|not merely repeat the definition.",
    35: "Exam tip: movement answers why they moved;|adaptation answers how they survived.",
    36: "Exam tip: only the Nile supported Ancient Egypt —|the Tigris and Euphrates belong to Mesopotamia.",
    37: "Exam tip: decline questions usually involve both|internal weaknesses and outside pressure.",
    38: "Exam tip: the shadoof is a device, not a crop —|keep tools, crops and benefits in separate boxes.",
    39: "Exam tip: trade always moves in two directions —|exports out, imports in.",
    40: "Exam tip: each flag colour has a meaning —|learn the colours together with what they stand for.",
    41: "Exam tip: assertiveness is firm but respectful —|aggression violates others' rights.",
    42: "Exam tip: one correct skill earns the mark —|do not waste time listing five.",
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
    f"Grade seven Social Studies End Term two: forty-two questions. Attempt before each reveal. Let us begin.",
    "kenya students classroom", ["GRADE 7 SOCIAL STUDIES", "End Term 2 - Practice Paper"], f"ALL {TOTAL_QUESTIONS} QUESTIONS", video=True))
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
    f"Section B — structured questions. || Now we slow down and go deep. || Mapwork, geography, history, citizenship and life skills. || Write full answers before each reveal.",
    "african geography students", ["SECTION B", f"{len(STRUCTURED)} structured questions"], "DEEP DIVE", video=True))
for i, q in enumerate(STRUCTURED):
    beats += struct_beats(i, q)
beats.append(title_beat("outro",
    f"That is the whole practice paper — {TOTAL_QUESTIONS} questions, plus the bonus challenge. || Now count your score. || Thirty-four or more: excellent work. || Twenty-five to thirty-three: strong progress — patch the gaps. || Below twenty-five: replay the questions you missed and attempt them again. || Drop your score in the comments. || The next revision challenge will be even tougher.",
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
    "intro": f"{MEDIA}/grade7-social-collage.jpg",
    "sec-a": f"{MEDIA}/grade7-social-collage.jpg",
    "sec-b": f"{MEDIA}/africa-features.png",
    "s21-teach-a": f"{MEDIA}/kwea-area-map.png",
    "s21-teach-b": f"{MEDIA}/kwea-area-map.png",
    "s22-teach-a": f"{MEDIA}/africa-features.png",
    "s22-teach-b": f"{MEDIA}/africa-features.png",
    "s23-teach-a": f"{MEDIA}/kenya-neighbours.png",
    "s23-teach-b": f"{MEDIA}/kenya-neighbours.png",
    "s24-teach-a": f"{MEDIA}/earth-rotation.png",
    "s24-teach-b": f"{MEDIA}/earth-rotation.png",
    "s25-teach-a": f"{MEDIA}/earth-structure.png",
    "s25-teach-b": f"{MEDIA}/earth-structure.png",
    "s26-teach-a": f"{MEDIA}/solar-system.png",
    "s26-teach-b": f"{MEDIA}/solar-system.png",
    "s27-teach-a": f"{MEDIA}/map-types.png",
    "s27-teach-b": f"{MEDIA}/map-types.png",
    "s28-teach-a": f"{MEDIA}/weather-station.png",
    "s28-teach-b": f"{MEDIA}/weather-station.png",
    "s29-teach-a": f"{MEDIA}/weather-instruments-g7.png",
    "s29-teach-b": f"{MEDIA}/weather-instruments-g7.png",
    "s30-teach-a": f"{MEDIA}/fieldwork-methods.png",
    "s30-teach-b": f"{MEDIA}/fieldwork-methods.png",
    "s31-teach-a": f"{MEDIA}/fieldwork-methods.png",
    "s31-teach-b": f"{MEDIA}/fieldwork-methods.png",
    "s32-teach-a": f"{MEDIA}/passing-star.png",
    "s32-teach-b": f"{MEDIA}/passing-star.png",
    "s33-teach-a": f"{MEDIA}/historical-evidence.png",
    "s33-teach-b": f"{MEDIA}/historical-evidence.png",
    "s34-teach-a": f"{MEDIA}/oral-traditions.png",
    "s34-teach-b": f"{MEDIA}/oral-traditions.png",
    "s35-teach-a": f"{MEDIA}/early-humans-timeline.png",
    "s35-teach-b": f"{MEDIA}/early-humans-timeline.png",
    "s36-teach-a": f"{MEDIA}/egypt-pyramids.png",
    "s36-teach-b": f"{MEDIA}/egypt-pyramids.png",
    "s37-teach-a": f"{MEDIA}/kongo-kingdom.png",
    "s37-teach-b": f"{MEDIA}/kongo-kingdom.png",
    "s38-teach-a": f"{MEDIA}/shadoof-parts.png",
    "s38-teach-b": f"{MEDIA}/shadoof-parts.png",
    "s39-teach-a": f"{MEDIA}/indian-ocean-routes.png",
    "s39-teach-b": f"{MEDIA}/indian-ocean-routes.png",
    "s40-teach-a": f"{MEDIA}/kenya-flag.png",
    "s40-teach-b": f"{MEDIA}/kenya-flag.png",
    "s41-teach-a": f"{MEDIA}/peer-pressure.png",
    "s41-teach-b": f"{MEDIA}/peer-pressure.png",
    "s42-teach-a": f"{MEDIA}/peer-pressure.png",
    "s42-teach-b": f"{MEDIA}/peer-pressure.png",
}
for beat in beats:
    local = LOCAL_VISUALS.get(beat["id"])
    if local and Path(local).exists():
        beat["visual"] = {"kind": "image", "path": local}

script = dict(title="Grade 7 Social Studies End Term 2 - recreated walkthrough", voice="en-KE-ChilembaNeural", hook_style="question-first-prediction-pause", beats=beats)
Path("data/g7social/scenes-script.json").parent.mkdir(parents=True, exist_ok=True)
Path("data/g7social/scenes-script.json").write_text(json.dumps(script, indent=1))
print("beats:", len(beats))
print("mcqs:", len(MCQS), "structured:", len(STRUCTURED), "total questions:", TOTAL_QUESTIONS)
print("letters:", Counter(q["correct"] for q in MCQS))
print("pixabay queries:", len({b["visual"].get("query") for b in beats if b.get("visual", {}).get("kind", "").startswith("pixabay")}))
