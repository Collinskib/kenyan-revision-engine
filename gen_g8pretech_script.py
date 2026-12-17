"""Generate the recreated Grade 8 Pre-Technical Studies End Term 2 production script.

Questions are original recreations inspired by the source paper's skills, not verbatim
copies. Answers are re-derived for the rewritten wording and checked against the scheme.
"""
import json
from pathlib import Path
from collections import Counter

MEDIA = "data/g8pretech/media"
LETTERS = ["A", "B", "C", "D"]

HIT_INDEX = {
    "technical drawing": 3,
    "students writing exam": 0,
    "students practical workshop": 3,
    "computer classroom africa": 0,
    "antivirus computer security": 0,
    "bookkeeping calculator": 0,
    "business records notebook africa": 4,
    "calliper measuring tool": 0,
    "ceramic tiles bathroom": 4,
    "cleaning ceramic floor tiles": 1,
    "computer keyboard closeup": 0,
    "cutting tools workshop": 2,
    "email security laptop": 1,
    "engineering drawing lines": 1,
    "fibreglass bathtub bathroom": 4,
    "fire alarm emergency exit": 4,
    "fire extinguisher school": 0,
    "fire safety training": 1,
    "internet safety students": 1,
    "laptop software work": 0,
    "pencil sketch shading": 1,
    "phishing email security": 0,
    "playground construction design": 1,
    "plywood board construction": 0,
    "sandpaper abrasive woodworking": 4,
    "sharpening chisel workshop": 3,
    "smoke fire evacuation": 4,
    "students using laptop africa": 4,
    "technical drawing lines": 1,
    "technical drawing scale ruler": 0,
    "technical drawing title block": 1,
    "traditional ceramic pottery": 1,
    "video conference meeting": 1,
    "wood plane carpentry": 0,
}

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

# 20 quick questions. Correct letters intentionally balance A5 B5 C5 D5.
MCQS = [
    dict(stem="During a safety lesson, learners list reasons for studying fire safety. Which reason does NOT belong?",
         opts=["It helps prevent injuries to people", "It protects valuable property", "It teaches people how to make fires spread faster", "It helps work continue in a safe environment"],
         correct="C", why="Fire safety is about preventing and controlling fire harm, never helping fire spread.",
         clue="Remove the option that increases danger instead of reducing it.", query="fire safety training"),
    dict(stem="Naliaka is creating an account for a class learning platform. Which action is unsafe?",
         opts=["Sending her home address and phone number to an unknown online friend", "Using a strong private password", "Reporting a suspicious message", "Being polite to other users"],
         correct="A", why="Personal details should not be shared with strangers because they can be misused.",
         clue="Look for the action that exposes private information.", query="internet safety students"),
    dict(stem="A group wants to draw the school volleyball court using a scale. Which step will NOT help them interpret the scale correctly?",
         opts=["Reading the scale ratio", "Converting real measurements", "Measuring the actual distances", "Changing measurements without a reason"],
         correct="D", why="Scale drawing depends on accurate ratios and conversions; unexplained alteration destroys accuracy.",
         clue="Accuracy disappears when measurements are altered carelessly.", query="technical drawing scale ruler"),
    dict(stem="Which material in the list is non-metallic?",
         opts=["Aluminium", "Timber", "Steel", "Iron"],
         correct="B", why="Timber comes from trees and is non-metallic; the others are metals.",
         clue="Three options are workshop metals.", query="timber planks workshop"),
    dict(stem="Study the drawing instrument shown. What is its name?",
         opts=["Protractor", "Try square", "Calliper", "Pencil compass"],
         correct="C", why="The instrument shown is a calliper, used for transferring or measuring distances.",
         clue="Notice the two curved legs and adjusting screw.", query="calliper measuring tool", image=f"{MEDIA}/q05-caliper.png"),
    dict(stem="A teacher wants to protect school computers from malicious programs. Which software should be installed?",
         opts=["A screen saver", "Antivirus software", "A video player", "A drawing application"],
         correct="B", why="Antivirus software detects, blocks or removes malware.",
         clue="Choose the digital guard, not a decorative program.", query="antivirus computer security"),
    dict(stem="Rehema is dimensioning a cylindrical water container. Which measurement must appear clearly on the circular view?",
         opts=["The colour of the container", "The weight of the container", "The owner's name", "The diameter of the circle"],
         correct="D", why="A circular feature is dimensioned mainly by its diameter.",
         clue="A circle is sized across its centre.", query="circular water tank"),
    dict(stem="A chart shows the three things needed for fire to burn. Which set is correct?",
         opts=["Oxygen, fuel and heat", "Water, soil and air", "Copper, smoke and wood", "Plastic, paper and glass"],
         correct="A", why="The fire triangle consists of oxygen, fuel and heat.",
         clue="Think of what fire breathes, eats and needs to start.", query="fire triangle safety"),
    dict(stem="The picture shows people holding a meeting while appearing on a large screen. Which communication method is being used?",
         opts=["Letter writing", "Newspaper notice", "Telegram", "Video conferencing"],
         correct="D", why="The participants are communicating face to face through networked video, which is video conferencing.",
         clue="The meeting is happening through live pictures on a screen.", query="video conference meeting", image=f"{MEDIA}/q09-video-conference.jpg"),
    dict(stem="What can a digital threat do to a computer device?",
         opts=["Damage or steal data", "Make passwords unnecessary", "Guarantee permanent safety", "Repair broken hardware"],
         correct="A", why="Threats such as malware can damage, delete or steal data.",
         clue="A threat causes harm; it does not protect or repair.", query="cyber security threat"),
    dict(stem="The board shown is made by bonding thin layers of wood together. Which composite material is it?",
         opts=["Steel", "Glass", "Plywood", "Concrete"],
         correct="C", why="Plywood is a composite sheet made from bonded wood veneers.",
         clue="Look closely at the layered wood sheet.", query="plywood board construction", image=f"{MEDIA}/q11-plywood.jpg"),
    dict(stem="Why is a title block included in a technical drawing?",
         opts=["It makes the paper heavier", "It organizes and identifies important drawing details", "It replaces all measurements", "It hides mistakes in the drawing"],
         correct="B", why="A title block identifies details such as the drawing name, scale, date and designer.",
         clue="Think identification and organization.", query="technical drawing title block"),
    dict(stem="Which object is most likely to be made from clay?",
         opts=["A plastic bottle", "A wooden spoon", "A steel fork", "A ceramic cup"],
         correct="D", why="Ceramic cups are traditionally made by shaping and firing clay.",
         clue="Think of pottery.", query="ceramic clay cup"),
    dict(stem="Which household object commonly contains fibreglass?",
         opts=["A wooden stool", "A paper carton", "A bathtub", "A clay pot"],
         correct="C", why="Many bathtubs and bathroom panels are moulded using fibreglass composite material.",
         clue="Think of a strong moulded bathroom item.", query="fibreglass bathtub bathroom"),
    dict(stem="Why are hard ceramic abrasive particles suitable for use on sandpaper?",
         opts=["They dissolve quickly in water", "They resist wear while rubbing surfaces", "They are transparent", "They are soft and crumbly"],
         correct="B", why="Abrasives must remain hard and wear-resistant while removing material from a surface.",
         clue="Sandpaper must survive repeated rubbing.", query="sandpaper abrasive woodworking"),
    dict(stem="Which event is a physical threat to digital devices?",
         opts=["Flood water damaging a computer room", "Installing updates", "Using a password", "Backing up files"],
         correct="A", why="Natural disasters, fire, theft and physical impact are physical threats to equipment.",
         clue="This danger attacks the equipment physically, not through a password.", query="flooded computer room"),
    dict(stem="Why must accurate dimensions be shown on a playground design drawing?",
         opts=["They make the paper look colourful", "They reduce the need for planning", "They allow guessing during construction", "They help builders construct safe and correctly sized parts"],
         correct="D", why="Dimensions guide accurate construction, which supports safety and correct fit.",
         clue="Builders depend on exact sizes.", query="playground construction design"),
    dict(stem="Which statement best describes visual programming?",
         opts=["Writing only long lines of machine code", "Creating programs by arranging graphical blocks or elements", "Editing photographs with filters", "Drawing a poster by hand"],
         correct="B", why="Visual programming uses graphical blocks or elements instead of relying only on typed text code.",
         clue="Think blocks rather than typed syntax.", query="visual programming blocks"),
    dict(stem="The security door shown is made from a strong metallic material. Which option is metallic?",
         opts=["Oak timber", "Polyvinyl chloride", "Iron", "Nylon"],
         correct="C", why="Iron is a metal; timber, PVC and nylon are non-metallic materials.",
         clue="Only one option is a metal.", query="metal security door", image=f"{MEDIA}/q18-metal-door.jpg"),
    dict(stem="Which group contains only traditional ceramic products?",
         opts=["Earthenware, stoneware and porcelain", "Steel, aluminium and copper", "Polythene, nylon and acrylic", "Timber, plywood and cork"],
         correct="A", why="Earthenware, stoneware and porcelain are traditional ceramic materials.",
         clue="Look for the group made from fired clay materials.", query="traditional ceramic pottery"),
]

ATTEMPT_LINES = [
    "Your turn. || Write your answer down — the countdown starts now.",
    "Now you try. || Pen on paper — your five seconds are coming.",
    "Attempt it yourself first. || The countdown begins in a moment.",
    "Pause and try it. || Write something down before the timer ends.",
]

STRUCTURED = [
    dict(
        stem="A charcoal stove overturns during a school feeding programme and starts a fire.|Write down three kinds of injuries people nearby may suffer.",
        short="Injuries caused by fire.",
        marks="(3mks)",
        teach_a=("Fire injuries are not only visible burns. || Flames and hot surfaces can burn the skin, while hot liquids or steam can scald it.",
                 "fire safety training", ["Burns from flames", "Scalds from hot surfaces or steam", "Heat can damage skin deeply"]),
        teach_b=("Smoke is also dangerous. || Victims may inhale smoke, and panic can cause cuts, bruises or fractures as people escape.",
                 "smoke fire evacuation", ["Smoke inhalation", "Cuts and bruises during escape", "Possible fractures or shock"]),
        answer=["Burns or scalds",
                "Smoke inhalation injuries",
                "Cuts, bruises or fractures|during escape"]),
    dict(
        stem="A contractor chooses ceramic tiles for a school washroom floor and walls.|Highlight three properties that make ceramic tiles suitable.",
        short="Properties of ceramic tiles.",
        marks="(3mks)",
        teach_a=("Ceramic tiles are hard and durable. || They resist wear in places where many people walk every day.",
                 "ceramic tiles bathroom", ["Hard and durable", "Resist wear", "Suitable for busy floors"]),
        teach_b=("They also resist water and stains. || Their smooth surface is easy to clean, which makes them hygienic for washrooms and kitchens.",
                 "cleaning ceramic floor tiles", ["Water resistant", "Stain resistant", "Easy to clean and hygienic"]),
        answer=["They are durable and wear resistant",
                "They are water resistant",
                "They are smooth and easy to clean"]),
    dict(
        stem="Two workshop measuring or marking instruments are labelled A and B in the graphic.|Write the correct name of each instrument.",
        short="Identify measuring and marking tools.",
        marks="(2mks)",
        image=f"{MEDIA}/q23-measuring-tools.jpg",
        teach_a=("Tool A has a stock and a blade that can be adjusted to copy or transfer angles. || It is called a sliding bevel.",
                 "sliding bevel tool", ["Adjustable angled blade", "Copies and transfers angles", "Name: sliding bevel"]),
        teach_b=("Tool B is a wooden marking tool with pins and an adjustable block. || It marks lines parallel to an edge, especially in joinery. || It is a mortise gauge.",
                 "mortise gauge woodworking", ["Wooden marking tool", "Marks parallel lines", "Name: mortise gauge"]),
        answer=["A: Sliding bevel",
                "B: Mortise gauge"]),
    dict(
        stem="Mumo keeps records of money entering and leaving his small hardware business.|State three reasons why bookkeeping is important to the business.",
        short="Importance of bookkeeping.",
        marks="(3mks)",
        teach_a=("Bookkeeping means recording financial transactions. || It shows income, expenses, profit and loss clearly.",
                 "bookkeeping calculator", ["Tracks income", "Tracks expenses", "Shows profit or loss"]),
        teach_b=("Accurate records help the owner budget, plan, make decisions and provide evidence for tax or audit purposes.",
                 "business records notebook africa", ["Supports budgeting", "Guides decisions", "Evidence for tax and audits"]),
        answer=["Tracks income and expenses",
                "Supports budgeting and financial planning",
                "Provides records for decisions,|taxes and audits"]),
    dict(
        stem="A new junior school is preparing its safety corner before learners report.|List three pieces of fire-fighting or fire-safety equipment it should provide.",
        short="Fire safety equipment.",
        marks="(3mks)",
        teach_a=("Small fires can sometimes be controlled before they spread. || A fire extinguisher, fire blanket or sand bucket may be used depending on the type of fire.",
                 "fire extinguisher school", ["Fire extinguisher", "Fire blanket", "Sand bucket"]),
        teach_b=("The equipment must be visible, accessible and inspected. || Learners should also know escape routes and alarm points.",
                 "fire alarm emergency exit", ["Keep equipment accessible", "Inspect it regularly", "Know alarms and escape routes"]),
        answer=["Fire extinguisher",
                "Fire blanket",
                "Sand bucket or fire alarm equipment"]),
    dict(
        stem="Zawadi needs presentation software for a class project.|Before installing it, state three things she should check when choosing the software.",
        short="Choosing application software.",
        marks="(3mks)",
        teach_a=("First ask whether the software can do the required task and whether it works on the available device. || Compatibility matters.",
                 "laptop software work", ["Purpose and features", "Compatibility with device", "Operating system requirements"]),
        teach_b=("Then consider cost, ease of use, security and support. || A free but confusing application may waste learning time.",
                 "students using laptop africa", ["Cost", "User-friendliness", "Security and support"]),
        answer=["Compatibility with the device",
                "Cost of the software",
                "User-friendliness and suitability|for the task"]),
    dict(
        stem="After using cutting tools in a workshop, learners must care for them.|Give two correct ways of caring for cutting tools.",
        short="Care of cutting tools.",
        marks="(2mks)",
        teach_a=("Cutting tools stay useful when they are cleaned, dried and stored properly after use. || Throwing them loosely in a box damages cutting edges.",
                 "cutting tools workshop", ["Clean after use", "Store properly", "Protect cutting edges"]),
        teach_b=("Edges should also be sharpened when blunt. || A blunt tool is unsafe because it needs excessive force and can slip.",
                 "sharpening chisel workshop", ["Sharpen when blunt", "Do not misuse tools", "A blunt edge is dangerous"]),
        answer=["Clean and store tools properly after use",
                "Sharpen cutting edges when blunt"]),
    dict(
        stem="Two shading methods used in freehand sketching are labelled A and B.|Identify each technique from the shading pattern shown.",
        short="Freehand sketching techniques.",
        marks="(2mks)",
        image=f"{MEDIA}/q28-sketching-components.jpg",
        teach_a=("Technique A is made from many separate lines running in one direction. || This line-based shading is called hatching.",
                 "pencil shading techniques", ["Many fine lines", "Creates tone through line spacing", "Name: hatching"]),
        teach_b=("Technique B has a smooth, gradual shade with no visible separate strokes. || That is blending or smudging.",
                 "pencil sketch shading", ["Smooth gradual tone", "No separate strokes visible", "Name: blending or smudging"]),
        answer=["A: Hatching",
                "B: Blending or smudging"]),
    dict(
        stem="A class uses block-based software to create a simple game.|Outline three reasons why visual programming is useful to learners.",
        short="Importance of visual programming.",
        marks="(3mks)",
        teach_a=("Visual programming uses graphical blocks. || Learners can build logic without memorizing complex typed syntax first.",
                 "visual programming blocks", ["Uses graphical blocks", "Easier for beginners", "Reduces syntax barriers"]),
        teach_b=("It makes programs easier to understand, encourages creativity and gives quick visible feedback when learners test their ideas.",
                 "student coding blocks computer", ["Easy to understand", "Encourages creativity", "Quick feedback builds confidence"]),
        answer=["Makes programming easier to understand",
                "Enhances creativity and problem solving",
                "Uses graphical blocks that are|friendly for beginners"]),
    dict(
        stem="During a production project, Achieng uses the instruments labelled A and B.|Name each instrument correctly.",
        short="Identify production tools.",
        marks="(2mks)",
        image=f"{MEDIA}/q30-project-tools.jpg",
        teach_a=("Tool A is a precision measuring instrument with a thimble and spindle. || It is a micrometer screw gauge.",
                 "micrometer screw gauge", ["Precision measuring instrument", "Has spindle and thimble", "Name: micrometer screw gauge"]),
        teach_b=("Tool B smooths or shapes wood by shaving thin layers from the surface. || It is a woodworking plane.",
                 "wood plane carpentry", ["Used on wood", "Shaves thin surface layers", "Name: plane"]),
        answer=["A: Micrometer screw gauge",
                "B: Plane"]),
    dict(
        stem="A worker receives an email pretending to be from a bank and asking for login details.|State the type of online threat represented.",
        short="Online threat.",
        marks="(1mk)",
        teach_a=("The message is pretending to be trusted so that the victim reveals private details. || That deception is called phishing.",
                 "phishing email security", ["Fake trusted message", "Steals login or personal details", "Name: phishing"]),
        teach_b=("Other online threats include malware and identity theft. || The defence is to verify senders and avoid suspicious links.",
                 "email security laptop", ["Verify the sender", "Avoid suspicious links", "Never share login details"]),
        answer=["Phishing"]),
    dict(
        stem="In technical drawing, name one type of line a learner may use in a drawing.",
        short="Lines used in technical drawing.",
        marks="(1mk)",
        teach_a=("Technical drawings use a language of lines. || A continuous thin line may be used for dimension lines, projection lines or hatching.",
                 "technical drawing lines", ["Continuous thin line", "Dimension or projection lines", "Line types communicate meaning"]),
        teach_b=("A continuous thick line shows visible outlines, while a dashed line shows hidden details. || The key is matching the line to its meaning.",
                 "engineering drawing lines", ["Thick continuous: visible outline", "Dashed: hidden detail", "Match line to meaning"]),
        answer=["Continuous thin line",
                "Also accepted: continuous thick line|or hidden/detail dashed line"]),
    dict(
        stem="In the computer laboratory, two devices marked A and B are connected for use.|Identify both devices.",
        short="Identify hardware devices.",
        marks="(1mk)",
        image=f"{MEDIA}/q33-hardware-devices.jpg",
        teach_a=("Device A supplies temporary backup power when electricity fails. || It is an uninterruptible power supply, or UPS.",
                 "UPS backup power", ["Backup power device", "Protects against sudden power loss", "Name: UPS"]),
        teach_b=("Device B is the common text-input device with letter, number and function keys. || It is a keyboard.",
                 "computer keyboard closeup", ["Input device", "Letters, numbers and function keys", "Name: keyboard"]),
        answer=["A: UPS - uninterruptible power supply",
                "B: Keyboard"]),
]

EXAM_TIPS = {
    21: "Exam tip: in injury questions, include internal|smoke injuries, not only visible burns.",
    22: "Exam tip: write properties, not uses.|'Easy to clean' is a property of the surface.",
    23: "Exam tip: identify the exact tool name.|'Ruler' or 'meter' is too general here.",
    24: "Exam tip: connect every bookkeeping point|to records, planning or evidence.",
    25: "Exam tip: name equipment, not actions.|'Call the teacher' is a response, not equipment.",
    26: "Exam tip: mention compatibility first;|software cannot help if the device cannot run it.",
    27: "Exam tip: care means maintenance —|storage, cleaning and sharpening.",
    28: "Exam tip: look for visible strokes.|Separate lines mean hatching; smooth tone means smudging.",
    29: "Exam tip: focus on learning value:|blocks, creativity and easier understanding.",
    30: "Exam tip: precision tools have precise names;|write micrometer screw gauge in full.",
    31: "Exam tip: a fake trusted message asking|for credentials is phishing.",
    32: "Exam tip: a line name alone may earn the mark,|but adding its use proves understanding.",
    33: "Exam tip: expand UPS correctly —|uninterruptible power supply.",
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
    stem = "A learner draws one diagonal line across a square piece of paper. Which angle is formed between the diagonal and each side at the corner?"
    opts = ["Thirty degrees", "Forty-five degrees", "Sixty degrees", "Ninety degrees"]
    qtext = stem + "|" + "|".join(f"{LETTERS[k]}. {o}" for k, o in enumerate(opts))
    tag = "BONUS CHALLENGE"
    out = [dict(id="bonus-read",
                narration="Hold on! || Bonus challenge. || This one tests sharp geometric thinking. || " + stem + " || " + " ".join(f"{LETTERS[k]}. {o}." for k, o in enumerate(opts)) + " || Five seconds — think carefully.",
                visual={"kind": "none"}, overlay=dict(kind="qread", tag=tag, question=qtext, marks="BONUS"))]
    for c in range(1, 6):
        out.append(dict(id=f"bonus-count{c}", sfx="data/sfx/tick-1s.mp3", visual={"kind": "none"},
                        overlay=dict(kind="qcount", tag=tag, question=qtext, marks="BONUS", number=6 - c)))
    out.append(dict(id="bonus-go", sfx="data/sfx/go.mp3", visual={"kind": "none"},
                    overlay=dict(kind="qcount", tag=tag, question=qtext, marks="BONUS", number=0)))
    out.append(dict(id="bonus-answer", narration="The answer is B — forty-five degrees. || A square's diagonal bisects the ninety-degree corner, creating two equal forty-five-degree angles.",
                    visual={"kind": "none"}, overlay=dict(kind="qanswer", tag=tag, question=qtext, marks="BONUS",
                    title="ANSWER - B", lines=["B. Forty-five degrees", "The diagonal bisects the 90° corner"]), mix_sfx="data/sfx/ding.mp3"))
    return out


TOTAL_QUESTIONS = len(MCQS) + len(STRUCTURED)
beats = []
beats.append(title_beat("intro",
    f"Karibu sana! || Grade eight pre-technical studies — end of term two, full practice-paper walkthrough. || Your challenge: score twenty-seven or more out of {TOTAL_QUESTIONS}. || First target — sixteen out of twenty in the speed round. || Every question, you attempt it before the answer comes. || Somewhere in the middle, a surprise bonus challenge is waiting. || Pen and paper ready? || Let us begin.",
    "technical drawing", ["GRADE 8 PRE-TECHNICAL", "End Term 2 - Practice Paper"], f"ALL {TOTAL_QUESTIONS} QUESTIONS", video=True))
beats.append(title_beat("sec-a",
    "Section A. || Twenty quick questions. || Read, think, and lock in your answer before the countdown ends.",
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
    "students practical workshop", ["SECTION B", f"{len(STRUCTURED)} structured questions"], "DEEP DIVE", video=True))
for i, q in enumerate(STRUCTURED):
    beats += struct_beats(i, q)
beats.append(title_beat("outro",
    f"That is the whole practice paper — {TOTAL_QUESTIONS} questions, plus the bonus challenge. || Now count your score. || Twenty-seven or more: excellent work. || Twenty to twenty-six: strong progress — patch the gaps. || Below twenty: do not panic; replay the questions you missed and attempt them again. || Drop your score in the comments. || The next revision challenge will be even tougher.",
    "computer classroom africa", ["COMMENT YOUR SCORE", "Subscribe for the next paper"], "SECTION A + B"))

CONTEXT_SFX = {
    "sec-a": "data/sfx/pencil-writing.wav",
    "s23-teach-a": "data/sfx/hammer-hit.wav",
    "s24-teach-b": "data/sfx/cash-register.wav",
    "s26-teach-a": "data/sfx/mouse-click.wav",
    "s29-teach-a": "data/sfx/mouse-click.wav",
    "s33-teach-b": "data/sfx/keyboard-typing.wav",
}
for beat in beats:
    sfx_path = CONTEXT_SFX.get(beat["id"])
    if sfx_path and Path(sfx_path).exists():
        if "mix_sfx" in beat:
            beat["mix_sfx"] = sfx_path
        else:
            beat.setdefault("overlay", {})["mix_sfx"] = sfx_path


# Exact educational diagrams and extracted tool images replace weak generic stock results.
LOCAL_VISUALS = {
    "q08-clue": "data/g8pretech/media/fire-triangle-diagram.png",
    "q18-why": "data/g8pretech/media/visual-programming-blocks.png",
    "s23-teach-a": "data/g8pretech/media/image7.jpeg",
    "s23-teach-b": "data/g8pretech/media/mortise-gauge-crop.jpg",
    "s28-teach-a": "data/g8pretech/media/hatching-crop.jpg",
    "s28-teach-b": "data/g8pretech/media/smudging-crop.jpg",
    "s29-teach-a": "data/g8pretech/media/visual-programming-blocks.png",
    "s29-teach-b": "data/g8pretech/media/visual-programming-blocks.png",
    "s30-teach-a": "data/g8pretech/media/image10.jpeg",
    "s30-teach-b": "data/g8pretech/media/image9.jpeg",
    "s33-teach-a": "data/g8pretech/media/image11.jpeg",
    "s33-teach-b": "data/g8pretech/media/image12.jpeg",
}
for beat in beats:
    local = LOCAL_VISUALS.get(beat["id"])
    if local and Path(local).exists():
        beat["visual"] = {"kind": "image", "path": local}

script = dict(title="Grade 8 Pre-Technical Studies End Term 2 - recreated walkthrough", voice="en-KE-ChilembaNeural", beats=beats)
Path("data/g8pretech/scenes-script.json").write_text(json.dumps(script, indent=1))
print("beats:", len(beats))
print("mcqs:", len(MCQS), "structured:", len(STRUCTURED), "total questions:", TOTAL_QUESTIONS)
print("letters:", Counter(q["correct"] for q in MCQS))
print("pixabay queries:", len({b["visual"].get("query") for b in beats if b.get("visual", {}).get("kind", "").startswith("pixabay")}))
