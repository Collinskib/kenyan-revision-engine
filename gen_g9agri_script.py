"""Generate the recreated Grade 9 Agriculture End Term 2 production script.
All questions are original recreations inspired by the source paper — nothing verbatim.
Answers re-derived for the rewritten wording (marking scheme cross-checked)."""
import json
from pathlib import Path

MEDIA = "data/g9agri/media"

# ---------------- Section A: 30 rapid-fire MCQs ----------------
# each: stem, options [A-D], correct letter, why one-liner, optional image
MCQS = [
    dict(stem="Otieno wants to store his bean harvest for six months. Before packing them away, he checks that the beans are dry enough. What is the main reason for this check?",
         opts=["To make the beans heavier", "To stop mould and rotting during storage", "To improve the colour of the beans", "To keep the beans warm"],
         correct="B", why="Dry beans resist mould growth and rot, so they keep for months."),
    dict(stem="Four learners each named a plant they saw fed to cattle. Whose plant is NOT a forage crop?",
         opts=["Napier grass", "Guatemala grass", "Rhodes grass", "Avocado leaves"],
         correct="D", why="Avocado leaves are not livestock feed — the grasses are classic fodder."),
    dict(stem="Rebecca is deep-frying leftover cassava chips from supper. Hot oil splashes easily. What is the safest way for her to add the pieces to the pan?",
         opts=["Drop them in quickly from above", "Push them in with bare fingers", "Lower the pieces in gently", "Cover the pan fully before adding"],
         correct="C", why="Lowering food gently stops hot oil from splashing onto your skin."),
    dict(stem="A farmer in Machakos grows trees on the same land where his cattle graze. This type of agroforestry is called:",
         opts=["Aquaponics", "Hydroponics", "Intercropping", "Silvopasture"],
         correct="D", why="Silvopasture literally combines trees with livestock grazing."),
    dict(stem="A school wants to raise tomatoes of very high quality all year round using a protected structure. Which structure should they choose?",
         opts=["A greenhouse", "An open field", "A granary", "A fish pond"],
         correct="A", why="Greenhouses protect high-value crops and control their growing conditions."),
    dict(stem="The seedbed shown in the picture hangs above the ground in containers. What type of garden is it?",
         opts=["Container garden", "Hanging garden", "Conical garden", "Suspended garden bed"],
         correct="B", why="Baskets suspended on a support form a hanging garden.", image=f"{MEDIA}/image2.png"),
    dict(stem="Kevin is transplanting cabbage seedlings into his organic garden. Which spacing should he use for healthy full-sized cabbages?",
         opts=["15 cm by 15 cm", "30 cm by 30 cm", "60 cm by 60 cm", "100 cm by 100 cm"],
         correct="C", why="Cabbages need room to spread — 60 by 60 centimetres is the standard."),
    dict(stem="Which statement best explains how organic gardening protects the environment for future farming?",
         opts=["It depends on synthetic fertilisers", "It keeps soil healthy and cuts pollution", "It increases chemical runoff", "It uses more machinery"],
         correct="B", why="Organic methods build soil health while avoiding chemical pollution."),
    dict(stem="Grandmother's granary stands on raised posts above the ground. What is the main reason for lifting it up like that?",
         opts=["To catch more sunlight", "To make it easy to move", "To protect grain from ground moisture and pests", "To increase airflow into the house"],
         correct="C", why="Raising the granary keeps moisture and crawling pests away from grain."),
    dict(stem="Zawadi opens a sack of maize and finds part of it covered in mould. What should she do with the mouldy portion?",
         opts=["Mix it into the good maize", "Spray it with pesticide and store it", "Feed it to the chickens", "Throw the spoiled maize away"],
         correct="D", why="Mouldy grain is toxic — it must be disposed of, never eaten or fed."),
    dict(stem="Brian washed his grain containers but stored maize in them while they were still wet. What is the most likely result?",
         opts=["The maize spoils because of the moisture", "The maize dries faster", "The maize gains weight and sells more", "The maize turns white"],
         correct="A", why="Leftover water raises moisture content and triggers mould and rot."),
    dict(stem="After rinsing the kitchen sink, Monica wipes it dry with a clean cloth. Why does this final drying step matter?",
         opts=["It disinfects the cloth", "It prepares the sink for painting", "It prevents water spots and leaves a shiny finish", "It makes the sink smell nice"],
         correct="C", why="Drying prevents water spots and keeps surfaces gleaming."),
    dict(stem="The wheat product in the picture is long, thin and crusty. What is it called?",
         opts=["Croissant", "Chapati", "Baguette", "Mandazi"],
         correct="C", why="The long slender crusty loaf is a baguette.", image=f"{MEDIA}/image3.png"),
    dict(stem="A class forgot to add baking powder to their mandazi dough. What will happen to their mandazi when cooked?",
         opts=["They will not rise properly", "They will cook faster", "They will turn sour", "They will become too soft"],
         correct="A", why="Baking powder is the raising agent — without it, mandazi stay flat."),
    dict(stem="Before scrubbing the dustbin with a strong cleaning solution, Faith puts on gloves and an apron. Why is this step important?",
         opts=["It helps her work faster", "It protects her skin from dirt and chemicals", "It stops her from sweating", "It makes her look professional"],
         correct="B", why="Protective gear shields the skin from harsh chemicals and grime."),
    dict(stem="Daudi wants to disinfect his white cotton socks using heat. Which method should he use?",
         opts=["Boiling them in water", "Drying them indoors", "Ironing them cold", "Soaking them overnight"],
         correct="A", why="Boiling kills germs on heat-safe cotton items like socks."),
    dict(stem="In home science, salt solution is sometimes used on stained clothing. What does salting help to do?",
         opts=["Brighten colours", "Remove mucus and bloodstains while disinfecting", "Add a nice fragrance", "Prevent shrinking"],
         correct="B", why="Salting loosens mucus and bloodstains and helps disinfect the fabric."),
    dict(stem="Neema dried vegetable slices in her homemade dryer. She tested one and it bent without snapping. What should she do next?",
         opts=["Pack them for storage immediately", "Continue drying them", "Wash the slices again", "Add a little water"],
         correct="B", why="Slices that bend still hold moisture — they need more drying time."),
    dict(stem="Look at the stitch being worked on the needles in the picture. Which stitch is it?",
         opts=["Knit stitch", "Purl stitch", "Chain stitch", "Blanket stitch"],
         correct="A", why="The loops drawn through on needles form the knit stitch.", image=f"{MEDIA}/image4.png"),
    dict(stem="Which of these is NOT a good reason for keeping leftover food safely instead of throwing it away?",
         opts=["It prevents food wastage", "It saves the family money", "It makes food taste sweeter", "It saves cooking time later"],
         correct="C", why="Conserving leftovers never changes taste — it saves food, money and time."),
    dict(stem="The photograph shows deep wide channels cut into the land by running water. Which type of erosion is this?",
         opts=["Sheet erosion", "Gully erosion", "Wind erosion", "Rill erosion"],
         correct="B", why="Deep wide channels carved by water are the signature of gully erosion.", image=f"{MEDIA}/image5.png"),
    dict(stem="The county government is planting trees on bare land that had no forest before. What is this practice called?",
         opts=["Deforestation", "Reforestation", "Agroforestry", "Afforestation"],
         correct="D", why="Planting trees where none grew before is afforestation."),
    dict(stem="What is the best way a cereal farmer can prevent losses after harvesting?",
         opts=["Mixing grain with fresh produce", "Proper drying and correct storage", "Sealing grain in plastic bags while moist", "Applying pesticides every week"],
         correct="B", why="Well-dried grain in good storage is the surest protection against loss."),
    dict(stem="Kiprop notices the maize in his store turning black. What most likely caused this?",
         opts=["Poor ventilation with high moisture", "Overdrying the maize", "Too much dusting powder", "Cleaning the store before storage"],
         correct="A", why="Damp, poorly ventilated stores let moulds blacken grain."),
    dict(stem="Learners are cleaning the school grain store. Which of these tools would they NOT need?",
         opts=["Broom", "Duster", "Dustpan", "Whisk"],
         correct="D", why="A whisk belongs in the kitchen, not in store cleaning."),
    dict(stem="After washing, learners spread kitchen towels in direct sunlight to disinfect them. How does sunlight do this?",
         opts=["It bleaches the fabric white", "It adds colour to the towels", "Heat and ultraviolet rays kill germs", "It increases moisture in the fabric"],
         correct="C", why="Sunlight's heat and UV rays are a natural disinfectant."),
    dict(stem="What is the main purpose of disinfecting household articles like towels and aprons?",
         opts=["To keep them shiny", "To make them smell nice", "To prevent the spread of infections", "To save time when washing"],
         correct="C", why="Disinfecting kills germs, which stops infections spreading."),
    dict(stem="A learner is ironing her school apron, as shown. How does ironing help the garment?",
         opts=["It removes wrinkles and kills germs", "It makes the fabric heavier", "It adds perfume to the cloth", "It dries the cloth completely"],
         correct="A", why="Ironing smooths wrinkles, and its heat kills germs.", image=f"{MEDIA}/image6.jpeg"),
    dict(stem="A kitchen that is thoroughly cleaned every day will most likely:",
         opts=["Attract cockroaches", "Smell bad", "Remain hygienic and safe", "Become dark and wet"],
         correct="C", why="Daily cleaning keeps pests away and the kitchen safe."),
    dict(stem="Which sequence gives the correct order for preparing chapati dough?",
         opts=["Mix flour, salt and water, knead, rest, then cook", "Add oil, mix water, knead, then rest", "Add sugar, bake, then fry", "Mix with water only and cook"],
         correct="A", why="Chapati dough is mixed, kneaded, rested, then cooked."),
]

# ---------------- Section B: 12 structured questions ----------------
# each: stem, marks, teach-a/teach-b (bullets + pixabay queries), answer lines
STRUCTURED = [
    dict(
        stem="During a farm visit, learners saw how human activities harm the soil.|a) Give three activities that pollute the soil.|b) State two effects of soil pollution.|c) Suggest two ways of reducing soil pollution.",
        short="Soil pollution: three causes, two effects, two solutions.",
        marks="(7mks)",
        teach_a=("Soil pollution starts with what we dump and spray.|Chemical fertilisers, pesticides, plastics, industrial waste and oil spills all poison the ground.",
                 "plastic waste pollution", "factory industrial waste"),
        teach_b=("Polluted soil loses fertility, crops fail, soil organisms die, and food becomes unsafe.|The fix: dispose waste properly, use organic manure, control chemical use, and recycle.",
                 "compost organic manure", "recycling waste sorting"),
        answer=["a) Chemical fertilisers, plastic dumping,|industrial waste, pesticides, oil spills",
                "b) Loss of fertility, poor yields,|death of soil organisms, unsafe food",
                "c) Proper waste disposal, organic manure,|controlled chemicals, recycling"]),
    dict(
        stem="The diagram shows a soil and water conservation structure on sloping land.|a) Name the structure shown.|b) Give two other structures used for the same purpose.|c) State two factors that influence soil erosion.",
        short="Soil conservation structures and erosion factors.",
        marks="(5mks)",
        image=f"{MEDIA}/image7.png",
        teach_a=("The stones laid along the contour slow down running water and trap soil.|These are stone lines — simple but powerful conservation.",
                 "terrace farming hillside", "contour farming field"),
        teach_b=("Erosion gets worse with heavy rainfall, steep slopes, strong wind and bare ground.|Covering the soil is always the defence.",
                 "heavy rain storm", "gabion stones erosion control"),
        answer=["a) Stone lines",
                "b) Terraces, contour bunds, gabions,|cut-off drains, trash lines, mulching",
                "c) Heavy rainfall, steep slope,|wind speed, vegetation cover"]),
    dict(
        stem="The photograph shows a structure farmers use to harvest and store rainwater.|a) Identify the structure.|b) Name two tools used to construct it.|c) Explain two ways the structure is important to a farmer.",
        short="Water harvesting structure, construction tools, importance.",
        marks="(5mks)",
        image=f"{MEDIA}/image8.jpeg",
        teach_a=("A water pan is a dug-out hollow that collects runoff rainwater.|It is dug with simple tools: spades, hoes, shovels, pickaxes and wheelbarrows.",
                 "digging soil shovel", "farm tools spade"),
        teach_b=("Stored water means irrigation in the dry season, water for livestock, and crops that never wait for rain.",
                 "irrigation farm watering", "cattle drinking water"),
        answer=["a) Water pan",
                "b) Spade, hoe, shovel,|wheelbarrow, pickaxe",
                "c) Irrigation in dry seasons,|livestock watering, continuous cropping"]),
    dict(
        stem="Beans stored in a sack at the school farm went mouldy.|a) State two factors that may have caused the spoilage.|b) Mention two ways of preventing cereal spoilage in storage.|c) Give one reason why moisture content is checked before storage.",
        short="Storage spoilage: causes, prevention, moisture checking.",
        marks="(5mks)",
        teach_a=("Grain spoils when moisture is high, ventilation is poor, hygiene is bad, or pests move in.|Spoilage is almost always a moisture story.",
                 "grain storage sacks", "maize grains dried"),
        teach_b=("Prevention: dry grain properly, use airtight clean containers, and fumigate against pests.|Checking moisture first prevents mould and guarantees safe storage.",
                 "airtight food containers", "sun drying maize"),
        answer=["a) High moisture, poor ventilation,|poor hygiene, pest infestation",
                "b) Proper drying, airtight containers,|fumigation, clean stores",
                "c) It prevents mould growth|and guarantees safe storage"]),
    dict(
        stem="Learners set up an organic garden behind their classroom.|a) List three organic materials used in making manure.|b) Explain two benefits of using organic manure.|c) Identify two ways of conserving soil in such a garden.",
        short="Organic manure materials, benefits, soil conservation.",
        marks="(7mks)",
        teach_a=("Manure comes from what the farm already has: animal droppings, plant remains, kitchen waste and compost.",
                 "compost heap garden", "cow manure farm"),
        teach_b=("Organic manure builds fertility and soil structure without chemicals.|In the garden, conserve soil with mulching, terracing, contour planting and crop rotation.",
                 "mulching garden beds", "healthy green vegetables garden"),
        answer=["a) Animal manure, plant remains,|kitchen waste, compost",
                "b) Improves fertility and soil structure,|no chemical pollution",
                "c) Mulching, terracing,|contour farming, crop rotation"]),
    dict(
        stem="Farmers in a community were trained on using technology in agriculture.|a) State two ICT services farmers can use.|b) Mention two benefits of ICT in agriculture.|c) Explain one role of an agricultural extension officer.",
        short="ICT services in farming, benefits, extension officers.",
        marks="(6mks)",
        teach_a=("Farming has gone digital: mobile phones, internet, radio and TV farm programmes, and SMS advisories.",
                 "farmer using smartphone", "radio broadcasting studio"),
        teach_b=("ICT opens markets, delivers weather updates and improves farm management.|Extension officers educate farmers and link them to modern methods and markets.",
                 "agricultural extension officer farmer", "weather forecast smartphone"),
        answer=["a) Mobile phones, internet,|radio or TV programmes, SMS advisories",
                "b) Market access, weather updates,|better management, higher productivity",
                "c) Educates farmers on modern methods|and links them to markets"]),
    dict(
        stem="Learners disinfected aprons and towels used in the home science laboratory.|a) Mention three methods of disinfecting clothing.|b) Outline three steps when disinfecting towels by boiling.|c) State two reasons for disinfecting household articles.",
        short="Disinfecting clothing: methods, boiling steps, reasons.",
        marks="(8mks)",
        teach_a=("Clothing can be disinfected by boiling, sun drying, steaming, or using bleach.|Each method kills germs hiding in the fabric.",
                 "boiling water pot", "clothesline sunshine drying"),
        teach_b=("The boiling method: wash the items first, boil water, immerse them for some minutes, then remove and dry.|We disinfect to kill germs and stop disease spreading.",
                 "washing clothes hands", "clean white towels"),
        answer=["a) Boiling, sun drying,|steaming, use of bleach",
                "b) Wash first, boil water,|immerse for minutes, remove and dry",
                "c) Kills germs and|prevents spread of disease"]),
    dict(
        stem="The home science club cleaned waste bins and open drains in the school compound.|a) List three materials used when cleaning waste bins.|b) State two precautions taken during such cleaning.|c) Give two reasons for cleaning waste disposal facilities.",
        short="Cleaning waste bins: materials, precautions, reasons.",
        marks="(7mks)",
        teach_a=("Bin cleaning needs soap or detergent, water, a brush and disinfectant.|Simple tools, serious hygiene.",
                 "scrubbing brush cleaning", "detergent cleaning supplies"),
        teach_b=("Always wear gloves and avoid touching waste directly.|Clean disposal facilities keep away pests, smells and disease.",
                 "rubber gloves cleaning", "waste bins outdoor"),
        answer=["a) Soap or detergent, water,|brush, disinfectant",
                "b) Wear gloves, avoid|direct contact with waste",
                "c) Prevents pests, bad smells|and spread of disease"]),
    dict(
        stem="In a cookery lesson, learners prepared pancakes using flour mixtures.|a) State the use of each flour type shown: self-raising, whole wheat, and all-purpose.|b) List four ingredients of pancake batter.|c) Explain two hygiene practices when preparing the mixture.|d) Mention two tools used in preparing batter.",
        short="Flour types, pancake ingredients, hygiene, tools.",
        marks="(9mks)",
        image=f"{MEDIA}/image10.png",
        teach_a=("Self-raising flour gives fluffy products, whole wheat adds nutrition, all-purpose handles general baking.|Pancake batter needs flour, milk, eggs, sugar and oil.",
                 "pancakes cooking pan", "baking ingredients flour eggs"),
        teach_b=("Hygiene first: wash hands and clean every utensil before mixing.|The tools: mixing bowl, whisk, measuring cup and frying pan.",
                 "washing hands kitchen", "whisk mixing bowl"),
        answer=["a) Self-raising: fluffy products;|whole wheat: nutritious baking;|all-purpose: general baking",
                "b) Flour, milk, eggs, sugar, oil",
                "c) Wash hands, clean utensils",
                "d) Mixing bowl, whisk,|measuring cup, frying pan"]),
    dict(
        stem="A school feeding programme needed to preserve fish and milk supplies.|a) Mention two methods of preserving fish.|b) List two methods of preserving milk.|c) State two reasons for preserving animal products.",
        short="Preserving fish and milk: methods and reasons.",
        marks="(6mks)",
        teach_a=("Fish keeps by smoking, freezing, drying or salting.|Milk keeps by boiling, refrigeration or pasteurisation.",
                 "smoked fish market", "milk bottles refrigerator"),
        teach_b=("Why bother? Preservation prevents spoilage and stretches shelf life, so food is safe for longer.",
                 "frozen food freezer", "dried fish preservation"),
        answer=["a) Smoking, freezing,|drying, salting",
                "b) Boiling, refrigeration,|pasteurisation",
                "c) Prevents spoilage|and extends shelf life"]),
    dict(
        stem="Learners cleaned the school kitchen after a cooking practical.|a) Identify three daily cleaning practices in a kitchen.|b) Explain two reasons for keeping the kitchen clean.|c) Give two examples of kitchen cleaning equipment.",
        short="Kitchen cleaning: daily practices, reasons, equipment.",
        marks="(7mks)",
        teach_a=("Daily kitchen habits: sweep the floor, wash utensils, wipe surfaces and disinfect the sink.",
                 "washing dishes sink", "mopping kitchen floor"),
        teach_b=("A clean kitchen prevents disease and keeps food safe.|The toolkit: mop, broom, bucket and detergent.",
                 "clean modern kitchen", "cleaning equipment bucket mop"),
        answer=["a) Sweeping, washing utensils,|wiping surfaces, disinfecting sinks",
                "b) Prevents disease|and keeps food safe",
                "c) Mop, broom,|bucket, detergent"]),
    dict(
        stem="Learners visited a fish processing plant and later dressed a chicken as shown.|a) Mention two processes carried out on fresh fish after harvest.|b) Identify the poultry dressing method in the picture.|c) Name two other steps in dressing a poultry carcass.",
        short="Fish processing and poultry dressing.",
        marks="(5mks)",
        image=f"{MEDIA}/image12.jpeg",
        teach_a=("Fresh fish spoils fast, so it is processed quickly: cleaning, smoking, freezing, salting or drying.",
                 "fish market fresh", "smoking fish traditional"),
        teach_b=("The picture shows plucking feathers off the carcass — defeathering.|Dressing also involves stunning, bleeding and scalding.",
                 "raw chicken preparation", "poultry chicken farm"),
        answer=["a) Smoking, freezing,|salting, drying",
                "b) Defeathering (plucking)",
                "c) Stunning, bleeding,|scalding"]),
]

ATTEMPT_LINES = [
    "Your turn. || Write your answers down — the countdown starts now.",
    "Now you try. || Pen on paper — your five seconds are coming.",
    "Attempt it yourself first. || The countdown begins in a moment.",
    "Pause and try it. || Write something down before the timer ends.",
]

def mcq_beats(i, q):
    """read -> count5..1 -> go -> answer (rapid fire, no separate attempt/teach beats)"""
    n = i + 1
    letters = ["A", "B", "C", "D"]
    opt_text = "|".join(f"{letters[k]}. {o}" for k, o in enumerate(q["opts"]))
    qtext = q["stem"] + "|" + opt_text
    ov_img = {"image": q["image"]} if q.get("image") else {}
    ci = letters.index(q["correct"])
    ans_word = q["opts"][ci]
    beats = []
    narr = f"Question {n}. || {q['stem']} || " + " ".join(f"{letters[k]}. {o}." for k, o in enumerate(q["opts"])) + " || Your five seconds start now."
    beats.append(dict(id=f"m{n:02d}-read", narration=narr, visual={"kind": "none"},
                      overlay=dict(kind="qread", tag=f"QUESTION {n}", question=qtext, marks="", **ov_img)))
    for c in range(1, 6):
        beats.append(dict(id=f"m{n:02d}-count{c}", sfx="data/sfx/tick-1s.mp3", visual={"kind": "none"},
                          overlay=dict(kind="qcount", tag=f"QUESTION {n}", question=qtext, marks="", number=6 - c, **ov_img)))
    beats.append(dict(id=f"m{n:02d}-go", sfx="data/sfx/go.mp3", visual={"kind": "none"},
                      overlay=dict(kind="qcount", tag=f"QUESTION {n}", question=qtext, marks="", number=0, **ov_img)))
    narr = f"The answer is {q['correct']} — {ans_word}. || {q['why']}"
    beats.append(dict(id=f"m{n:02d}-answer", narration=narr, visual={"kind": "none"},
                      overlay=dict(kind="qanswer", tag=f"QUESTION {n}", question=qtext, marks="",
                                   title=f"ANSWER - {q['correct']}", lines=[f"{q['correct']}. {ans_word}", q["why"]], **ov_img)))
    return beats

def struct_beats(i, q):
    """full walkthrough: read -> attempt -> count -> go -> teach-a -> teach-b -> answer"""
    n = i + 31
    ov_img = {"image": q["image"]} if q.get("image") else {}
    tag = f"QUESTION {n}"
    plain = q["stem"].replace("|", ". ")
    beats = []
    beats.append(dict(id=f"s{n}-read", narration=f"Question {n}. || {plain}", visual={"kind": "none"},
                      overlay=dict(kind="qread", tag=tag, question=q["stem"], marks=q["marks"], **ov_img)))
    beats.append(dict(id=f"s{n}-attempt", narration=ATTEMPT_LINES[i % len(ATTEMPT_LINES)], visual={"kind": "none"},
                      overlay=dict(kind="qattempt", tag=tag, question=q["stem"], marks=q["marks"], **ov_img)))
    for c in range(1, 6):
        beats.append(dict(id=f"s{n}-count{c}", sfx="data/sfx/tick-1s.mp3", visual={"kind": "none"},
                          overlay=dict(kind="qcount", tag=tag, question=q["stem"], marks=q["marks"], number=6 - c, **ov_img)))
    beats.append(dict(id=f"s{n}-go", sfx="data/sfx/go.mp3", visual={"kind": "none"},
                      overlay=dict(kind="qcount", tag=tag, question=q["stem"], marks=q["marks"], number=0, **ov_img)))
    ta_text, ta_q1, ta_q2 = q["teach_a"]
    tb_text, tb_q1, tb_q2 = q["teach_b"]
    ta_bullets = ta_text.split("|")[1].split(", ") if "|" in ta_text else []
    tb_bullets = tb_text.split("|")[1].split(", ") if "|" in tb_text else []
    beats.append(dict(id=f"s{n}-teach-a", narration=ta_text.replace("|", " || "), visual={"kind": "pixabay", "query": ta_q1},
                      overlay=dict(kind="list", title=f"Q{n} - key ideas", lines=ta_bullets[:4])))
    beats.append(dict(id=f"s{n}-teach-b", narration=tb_text.replace("|", " || "), visual={"kind": "pixabay", "query": tb_q1},
                      overlay=dict(kind="list", title=f"Q{n} - key ideas", lines=tb_bullets[:4])))
    ans_narr = "Here is the full answer. || " + " ".join(l.replace("|", " ") for l in q["answer"])
    beats.append(dict(id=f"s{n}-answer", narration=ans_narr, visual={"kind": "none"},
                      overlay=dict(kind="qanswer", tag=tag, question=q["stem"], marks=q["marks"],
                                   title=f"ANSWER - Q{n}", lines=q["answer"], **ov_img)))
    return beats

beats = []
beats.append(dict(id="intro",
    narration="Karibu sana! || Grade nine agriculture — end of term two, full paper walkthrough. || Thirty quick-fire questions first, then the structured section. || Every question: you attempt it before the answer comes. || Pen and paper ready? || Let us begin.",
    visual={"kind": "pixabay", "query": "kenya farm landscape"},
    overlay=dict(kind="title", lines=["GRADE 9 AGRICULTURE", "End Term 2 - Practice Paper"], chip="ALL 42 QUESTIONS")))
beats.append(dict(id="sec-a",
    narration="Section A. || Thirty quick questions. || Read, think, and lock in your answer before the countdown ends.",
    visual={"kind": "pixabay", "query": "maize field green"},
    overlay=dict(kind="title", lines=["SECTION A", "30 quick-fire questions"], chip="SPEED ROUND")))
for i, q in enumerate(MCQS):
    beats += mcq_beats(i, q)
beats.append(dict(id="sec-b",
    narration="Section B — structured questions. || Now we slow down and go deep. || Write full answers before each reveal.",
    visual={"kind": "pixabay", "query": "students writing exam"},
    overlay=dict(kind="title", lines=["SECTION B", "Structured questions"], chip="DEEP DIVE")))
for i, q in enumerate(STRUCTURED):
    beats += struct_beats(i, q)
beats.append(dict(id="outro",
    narration="That is the whole paper — forty two questions. || Count your score and drop it in the comments. || Revise smart. || See you in the next paper.",
    visual={"kind": "pixabay", "query": "happy students africa"},
    overlay=dict(kind="title", lines=["COMMENT YOUR SCORE", "Subscribe for the next paper"], chip="SECTION A + B")))

script = dict(title="Grade 9 Agriculture End Term 2 - recreated walkthrough", beats=beats)
Path("data/g9agri/scenes-script.json").write_text(json.dumps(script, indent=1))
print("beats:", len(beats))
imgs = {b["overlay"]["image"] for b in beats if "image" in b.get("overlay", {})}
print("diagram images used:", len(imgs))
