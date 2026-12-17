"""Generate the recreated Grade 9 Pre-Technical Studies End Term 2 production script.

All questions are original recreations inspired by the source paper — nothing verbatim.
Answers are re-derived for the rewritten wording and corrected where the source scheme
was inconsistent with the actual source images.
"""
import json
from pathlib import Path

MEDIA = "data/g9pretech/media"
LETTERS = ["A", "B", "C", "D"]

# Pixabay picks reviewed by contact sheet before rendering. Indices select the
# exact reviewed hit instead of trusting whatever happens to rank first.
HIT_INDEX = {
    "kenya market woman": 2,
    "office workers africa": 3,
    "african shopkeeper market": 1,
    "technical drawing compass": 1,
    "african students computer": 1,
    "3d technical drawing": 3,
    "workshop safety training": 1,
    "students technical workshop": 0,
    "african technician": 4,
    "hospital exterior": 1,
    "phone repair technician": 1,
    "african customers shop": 4,
    "mobile payment africa": 3,
    "cashier calculator": 2,
    "student piggy bank": 1,
    "computer peripherals": 4,
    "computer devices": 4,
    "technical drawing": 3,
    "students writing exam": 0,
    "students practical workshop": 3,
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

# ---------------- Section A: 30 rapid-fire MCQs ----------------
# Correct-letter distribution is intentional: A7 B9 C8 D6.
MCQS = [
    dict(stem="Amina is inspecting a scaffold at a construction site in Nakuru. Which hazard is she LEAST likely to meet while working on the raised platform?",
         opts=["Slipping on wet boards", "Being hit by a dropped spanner", "Electric shock from a trailing cable", "Drowning in deep water"],
         correct="D", why="Raised platforms mainly create slip, fall, falling-object and electrical risks — not drowning.",
         clue="Eliminate the risk that needs a completely different environment.", query="construction site scaffolding"),
    dict(stem="Kevin's technical drawing group is given a set square. What is its main job?",
         opts=["Drawing perfect circles", "Measuring long distances", "Constructing standard angles", "Colouring finished drawings"],
         correct="C", why="A set square is used to construct standard angles such as thirty, forty-five, sixty and ninety degrees.",
         clue="Think of angles, not colour or circles.", query="technical drawing set square"),
    dict(stem="A learner wants to show an edge that cannot be seen directly in a drawing. Which line style should she use?",
         opts=["One continuous thick line", "A line made of short dashes", "A chain of arrows", "A very faint freehand curve"],
         correct="B", why="Hidden details are represented by short dashed lines.",
         clue="The missing edge is hidden, so the line must disappear and reappear.", query="technical drawing compass"),
    dict(stem="Wanjiku is arranging furniture in a small salon. How does plane geometry help her work efficiently?",
         opts=["It keeps all the parts proportionate and functional", "It makes every item look expensive", "It removes the need to measure", "It adds extra floor space"],
         correct="A", why="Plane geometry helps a designer relate sizes, positions and proportions so the layout works.",
         clue="Geometry is about relationships between sizes and positions.", query="interior design furniture layout"),
    dict(stem="The drawing shows separate front and side views of a house. Which projection method best matches this way of presenting the building?",
         opts=["Orthographic projection", "Perspective projection", "Oblique projection", "Isometric projection"],
         correct="A", why="Orthographic projection presents separate accurate views such as front, side and plan.",
         clue="Count the separate flat views rather than looking for a pictorial view.", query="architectural drawing blueprint", image=f"{MEDIA}/building-elevations.png"),
    dict(stem="Brian wants his sketch of a metal box to look solid and deep. Which shading technique uses sets of crossing lines?",
         opts=["Smudging", "Cross-hatching", "Tracing", "Stippling"],
         correct="B", why="Cross-hatching builds darker tones with layers of crossing lines.",
         clue="The clue is in the word crossing.", query="pencil sketch shading"),
    dict(stem="Which metal is suitable for medical implants because the body tolerates it well?",
         opts=["Copper", "Zinc", "Lead", "Titanium"],
         correct="D", why="Titanium is biocompatible, strong and corrosion resistant, so it is used in implants.",
         clue="Think of a light but very body-friendly metal.", query="titanium metal engineering"),
    dict(stem="A mason mixes cement, sand, gravel and water. Which composite material is produced?",
         opts=["Fibreglass", "Bitumen", "Concrete", "Rubber"],
         correct="C", why="Concrete is a composite made from cement, aggregates and water.",
         clue="This mixture is seen on almost every building site.", query="concrete mixing construction"),
    dict(stem="Which action best reduces fire risk in a school welding workshop?",
         opts=["Training learners to handle flammable materials correctly", "Keeping solvent containers beside the welder", "Overloading one socket with machines", "Blocking the emergency exit with timber"],
         correct="A", why="Correct training prevents unsafe handling, which is a major cause of workshop fires.",
         clue="Choose the action that prevents trouble before it starts.", query="welding workshop safety"),
    dict(stem="A class is designing a product that protects the environment. Which material-use practice is most sustainable?",
         opts=["Burning offcuts after work", "Throwing every leftover into a pit", "Using a material once and discarding it", "Reusing offcuts and recycling waste"],
         correct="D", why="Reusing and recycling reduce waste and conserve resources.",
         clue="Sustainability keeps materials in use for longer.", query="recycling materials workshop"),
    dict(stem="Four learners give angles used in oblique projection. Who is correct?",
         opts=["Naomi — twenty degrees", "Musa — forty-five degrees", "Cynthia — eighty degrees", "Jillo — one hundred degrees"],
         correct="B", why="Oblique drawings commonly use forty-five degrees for the receding axis.",
         clue="The angle is half of ninety degrees.", query="3d technical drawing"),
    dict(stem="A safety officer teaches casual workers how to store gas cylinders and solvents. How does this training improve safety?",
         opts=["It removes the need for protective clothing", "It prevents accidents caused by poor handling", "It makes people work faster", "It hides hazards from inspectors"],
         correct="B", why="Training workers to handle dangerous materials correctly prevents accidents.",
         clue="Knowledge changes behaviour around hazards.", query="workshop safety training"),
    dict(stem="Which material is commonly moulded into the outer shell of a small modern boat?",
         opts=["Clay", "Rubber", "Fibreglass", "Paperboard"],
         correct="C", why="Fibreglass is light, strong, water resistant and easily moulded, making it common in boat shells.",
         clue="The material is a composite made with glass fibres.", query="fiberglass boat hull"),
    dict(stem="Which object is made by shaping and firing clay?",
         opts=["A steel spoon", "A ceramic mug", "A plastic ruler", "A canvas bag"],
         correct="B", why="A ceramic mug is a clay product hardened by firing.",
         clue="Look for the object made from earth material.", query="ceramic clay mug pottery"),
    dict(stem="A trader notices that more customers are asking for refillable water bottles, then starts stocking them. What business idea source is she using?",
         opts=["Copying a competitor's shop name", "Guessing what may sell", "Opening many branches at once", "Observing and responding to market trends"],
         correct="D", why="She noticed a change in customer preference and used it as a business opportunity.",
         clue="The key evidence is a change in what customers want.", query="kenya market woman"),
    dict(stem="Which quality best describes an entrepreneur?",
         opts=["Avoiding every possible risk", "Waiting for instructions before acting", "Innovating while taking calculated risks", "Refusing to learn from failure"],
         correct="C", why="Entrepreneurs innovate and take calculated, not careless, risks.",
         clue="The correct quality combines new ideas with wise risk.", query="young entrepreneur africa business"),
    dict(stem="Which of these is an active source of income?",
         opts=["Wages from work", "Dividends from shares", "Interest from savings", "Rent from a building"],
         correct="A", why="Wages are earned through active work; dividends, interest and rent are usually passive income.",
         clue="Ask which one requires you to work directly for the money.", query="office workers africa"),
    dict(stem="Before opening a cyber café, Mwangi asks residents what services they need and what prices they can afford. What is he doing?",
         opts=["Market research", "Paying tax", "Stock taking", "Retrenchment"],
         correct="A", why="Market research gathers information about customers, competitors, needs and prices.",
         clue="He is collecting information before making the decision.", query="african shopkeeper market"),
    dict(stem="What does the term target market mean?",
         opts=["The place where products are stored", "The total population of a country", "The group of customers a business aims to serve", "The machines used in production"],
         correct="C", why="A target market is the particular customer group the business wants to reach.",
         clue="The word target points to a chosen group.", query="customers shopping market"),
    dict(stem="Which customer need is most basic for a food business to address?",
         opts=["Designer clothing", "Food and shelter", "Luxury travel", "Video games"],
         correct="B", why="Food and shelter are basic human needs, unlike luxury wants.",
         clue="Separate a need from a want.", query="food market kenya"),
    dict(stem="The same computer can write a letter, calculate a budget and play music. Which characteristic makes this possible?",
         opts=["Versatility", "Dust resistance", "Weight", "Colour"],
         correct="A", why="Versatility means a computer can be used for many different tasks.",
         clue="The word means ability to do many things.", query="african students computer"),
    dict(stem="What is the main work of the CPU?",
         opts=["To store files permanently", "To print documents", "To process instructions and calculations", "To connect the keyboard physically"],
         correct="C", why="The central processing unit processes instructions and performs calculations.",
         clue="CPU means central processing unit.", query="computer processor chip"),
    dict(stem="Several programs are open at once on a laptop. Which memory temporarily holds the data they are actively using?",
         opts=["Permanent storage of photos", "Temporary storage for active data", "Cooling the processor", "Printing information"],
         correct="B", why="RAM temporarily holds data and instructions currently being used.",
         clue="RAM forgets when power goes off.", query="computer memory ram"),
    dict(stem="When programmers talk about the grammar of a programming language, what are they referring to?",
         opts=["The price of software", "The speed of the processor", "The computer screen layout", "The rules for writing valid code"],
         correct="D", why="Syntax is the set of rules governing how code is structured.",
         clue="Think grammar, but for a programming language.", query="programming code screen"),
    dict(stem="Which element is used in a program to store a value that can change?",
         opts=["A printer", "A variable", "A speaker", "A browser"],
         correct="B", why="A variable is a named storage location whose value can change.",
         clue="The word itself means something that can vary.", query="programming variables screen"),
    dict(stem="In visual programming, what is an event?",
         opts=["A type of computer virus", "A permanent storage device", "A user action such as clicking a button", "A broken cable"],
         correct="C", why="An event is an action or occurrence the program can respond to, such as a click.",
         clue="Think about what triggers the program to respond.", query="coding blocks computer student"),
    dict(stem="Why does a user install application software such as a word processor?",
         opts=["To perform specific user tasks", "To cool the computer", "To supply electricity", "To assemble hardware"],
         correct="A", why="Applications such as word processors perform tasks users need done.",
         clue="The word application points to applying the computer to a task.", query="laptop software work"),
    dict(stem="Why should a school laptop have antivirus software?",
         opts=["Increasing typing speed", "Storing music permanently", "Making the screen brighter", "Detecting and protecting against malware"],
         correct="D", why="Antivirus software detects, blocks or removes malicious software.",
         clue="It defends the system like a guard.", query="cyber security lock laptop"),
    dict(stem="Which definition best describes a computer?",
         opts=["A machine used only for entertainment", "A machine that only sends messages", "An electronic device that processes data to perform tasks", "A device that stores raw data but never processes it"],
         correct="C", why="A computer accepts, processes, stores and outputs data while performing tasks.",
         clue="The key action is processing data.", query="african school computer class"),
    dict(stem="A learner connects a flash disk, printer and webcam to a computer. Which device is mainly for input?",
         opts=["Flash disk", "Webcam", "Printer", "Speaker"],
         correct="B", why="A webcam captures images into the computer, so it is an input device.",
         clue="Input devices send information into the computer.", query="webcam keyboard mouse"),
]

ATTEMPT_LINES = [
    "Your turn. || Write your answer down — the countdown starts now.",
    "Now you try. || Pen on paper — your five seconds are coming.",
    "Attempt it yourself first. || The countdown begins in a moment.",
    "Pause and try it. || Write something down before the timer ends.",
]

# ---------------- Section B: 18 structured questions (Q31-Q48) ----------------
# teach tuples: narration, pixabay query, bullets for the side card.
STRUCTURED = [
    dict(
        stem="Musa wants to season timber for a school furniture project.|a) Explain the difference between natural seasoning and artificial seasoning.|b) Give one reason why seasoning timber is important.",
        short="Natural versus artificial timber seasoning.",
        marks="(5mks)",
        teach_a=("Seasoning means removing excess moisture from timber before use. || Natural seasoning uses open air and time. || The boards are stacked with spaces so wind can move through.",
                 "timber planks drying", ["Natural: open air", "Boards spaced for airflow", "Slow but low cost"]),
        teach_b=("Artificial seasoning uses controlled heat in a kiln or machine. || It is faster and more controlled. || Seasoned timber resists warping, shrinking, splitting and fungal attack.",
                 "woodworking timber workshop", ["Artificial: kiln or machine", "Faster and controlled", "Prevents warping and decay"]),
        answer=["a) Natural: wood dries in open air;|artificial: wood dries using machines or kilns",
                "b) Prevents warping, shrinking,|splitting and fungal attack"]),
    dict(
        stem="A Grade 9 class is discussing Pre-Technical Studies.|Explain three ways the subject is useful in daily life.",
        short="Importance of Pre-Technical Studies.",
        marks="(3mks)",
        teach_a=("Pre-Technical Studies turns knowledge into practical skill. || Learners draw, measure, make, repair and use tools safely.",
                 "students technical workshop", ["Builds practical skills", "Teaches safe tool use", "Connects school to real work"]),
        teach_b=("The subject also trains problem solving and creativity. || It opens pathways to technical careers, business and self-employment.",
                 "african technician", ["Promotes problem solving", "Encourages creativity", "Prepares for careers and business"]),
        answer=["Acquires practical everyday skills",
                "Promotes problem-solving and creativity",
                "Prepares learners for technical careers|and self-employment"]),
    dict(
        stem="Name three types of pliers found in a workshop, and state one general use of pliers.",
        short="Types and use of pliers.",
        marks="(4mks)",
        teach_a=("Pliers are gripping tools. || They hold small objects firmly, bend wire and sometimes cut it.",
                 "pliers hand tools", ["Pliers grip objects", "They bend wire", "Some types cut wire"]),
        teach_b=("The common types are combination pliers, long-nose pliers and side-cutting pliers. || The nose and cutting edges decide the job.",
                 "toolbox pliers", ["Combination pliers", "Long-nose pliers", "Side-cutting pliers"]),
        answer=["Combination pliers",
                "Long-nose pliers",
                "Side-cutting pliers",
                "Use: gripping, bending|or cutting wire and small parts"]),
    dict(
        stem="The labelled tools shown are used in a general workshop.|a) Name parts P and Q of Tool 1.|b) State two uses of Tool 1.|c) Name tools X and Y in Tool 2.|d) Name two tools used to mark circular distances on wood.",
        short="Hammer parts, uses, holding tools and circular marking tools.",
        marks="(8mks)",
        image=f"{MEDIA}/q34-tools-composite.jpg",
        teach_a=("The claw hammer has a striking face at P and a handle or grip at Q. || It drives nails into wood, and the claw can pull nails out.",
                 "claw hammer wood", ["P: striking face", "Q: handle or grip", "Uses: drive and pull nails"]),
        teach_b=("In the second picture, X is a G clamp and Y is a pair of tongs. || For circular distances on wood, use a pair of compasses or trammels.",
                 "clamp woodworking tools", ["X: G clamp", "Y: tongs", "Circular marking: compass or trammel"]),
        answer=["a) P: face; Q: grip or handle",
                "b) Driving nails; pulling out nails",
                "c) X: G clamp; Y: tongs",
                "d) Pair of compasses; trammels"]),
    dict(
        stem="A learner is preparing timber in the workshop.|a) State two safety rules to observe when working with timber.|b) Name two examples of hardwood trees found in Kenya.",
        short="Timber safety and hardwood examples.",
        marks="(4mks)",
        teach_a=("Timber work starts with protection. || Wear goggles or an apron, keep fingers away from cutting edges, and secure the workpiece before cutting.",
                 "student wearing safety goggles workshop", ["Wear protective clothing", "Secure timber before cutting", "Keep hands away from blades"]),
        teach_b=("Hardwoods come from broad-leaved trees and are usually dense and durable. || Kenyan examples include mahogany, mvule, camphor and Meru oak.",
                 "mahogany tree forest", ["Mahogany", "Mvule", "Camphor or Meru oak"]),
        answer=["a) Wear protective clothing;|secure the timber; use tools correctly",
                "b) Mahogany, mvule, camphor|or Meru oak"]),
    dict(
        stem="A county government collects taxes from citizens and businesses.|State two reasons why citizens should pay taxes.",
        short="Reasons for paying tax.",
        marks="(2mks)",
        teach_a=("Tax is not just a deduction. || It is money collected to fund services that individuals cannot easily provide alone.",
                 "kenya city road", ["Tax funds public services", "Citizens share national costs"]),
        teach_b=("Those taxes help build roads, schools and hospitals, pay public workers and support security and development.",
                 "hospital exterior", ["Builds infrastructure", "Supports schools and hospitals", "Funds government services"]),
        answer=["To provide public services",
                "To develop infrastructure such as|roads, schools and hospitals"]),
    dict(
        stem="Two friends want to start a phone repair business in Kisumu.|Give three factors they should consider before starting the business.",
        short="Factors before starting a business.",
        marks="(3mks)",
        teach_a=("A business idea must be tested before money is spent. || Ask: do we have enough capital, and where is the best location?",
                 "phone repair technician", ["Availability of capital", "Suitable location", "Cost of equipment"]),
        teach_b=("Then study the market. || Are customers available, what do competitors charge, and what legal requirements must be met?",
                 "african customers shop", ["Market demand", "Competition", "Legal requirements"]),
        answer=["Availability of capital",
                "Market demand and competition",
                "Business location and legal requirements"]),
    dict(
        stem="Achieng wants to buy a welding machine costing Ksh 4,800.|She has already saved Ksh 800 and can save Ksh 200 every week.|How many weeks will she take to save the remaining amount? Show your working.",
        short="Savings calculation.",
        marks="(2mks)",
        teach_a=("Money problems are solved one line at a time. || First subtract what she already has from the total cost.",
                 "calculator money savings", ["Cost: 4,800", "Already saved: 800", "Balance: 4,800 - 800"]),
        teach_b=("The balance is four thousand shillings. || Divide that by the weekly saving of two hundred shillings. || Four thousand divided by two hundred is twenty weeks.",
                 "saving money coins", ["Balance: Ksh 4,000", "Weekly saving: Ksh 200", "4,000 ÷ 200 = 20 weeks"]),
        answer=["Balance = 4,800 - 800 = Ksh 4,000",
                "Weeks = 4,000 ÷ 200",
                "Answer: 20 weeks"]),
    dict(
        stem="Baraka runs a small electronics shop.|a) List two methods customers can use to pay him.|b) He bought speakers for Ksh 18,500 and sold them for Ksh 23,000. Calculate his profit.",
        short="Payment methods and profit calculation.",
        marks="(4mks)",
        teach_a=("Customers can pay with cash, mobile money, bank transfer or cheque. || In Kenya, mobile money is a very common business payment method.",
                 "mobile payment africa", ["Cash", "Mobile money", "Bank transfer or cheque"]),
        teach_b=("Profit is selling price minus buying price. || Twenty-three thousand minus eighteen thousand five hundred is four thousand five hundred shillings.",
                 "cashier calculator", ["Profit = selling - buying", "23,000 - 18,500", "Profit: Ksh 4,500"]),
        answer=["a) Cash; mobile money;|bank transfer or cheque",
                "b) Profit = 23,000 - 18,500",
                "Profit = Ksh 4,500"]),
    dict(
        stem="Amina is planning her money goals.|a) Explain how a goal for next month differs from a goal for several years.|b) Give one example of each type.",
        short="Short-term and long-term financial goals.",
        marks="(3mks)",
        teach_a=("A financial goal is a money target. || The difference is mainly time.",
                 "financial planning notebook", ["Short-term: achieved soon", "Long-term: takes years"]),
        teach_b=("Buying a calculator this month is short term. || Saving for college, a house or a business over several years is long term.",
                 "student piggy bank", ["Short-term example: calculator", "Long-term example: college or business"]),
        answer=["Short-term goals are achieved soon,|usually within days or months",
                "Long-term goals take years to achieve",
                "Examples: calculator soon;|college or business in years"]),
    dict(
        stem="A teacher records raw marks and later prepares a meaningful class report.|Use this example to explain how data differs from information.",
        short="Data versus information.",
        marks="(2mks)",
        teach_a=("Data are raw facts, numbers, names or measurements. || Alone, they may not mean much.",
                 "spreadsheet data computer", ["Data: raw facts", "Examples: 7, 9, 10"]),
        teach_b=("Information is data that has been processed and given meaning. || For example, marks 7, 9 and 10 become a report showing the highest score is ten.",
                 "charts information laptop", ["Information: processed data", "It has meaning", "It supports decisions"]),
        answer=["Data are raw facts and figures",
                "Information is processed, meaningful data",
                "Example: raw marks become|a meaningful class report"]),
    dict(
        stem="Classify these devices as input, storage or output:|webcam, joystick, external hard disk, DVD, monitor, headphones.",
        short="Classify input, storage and output devices.",
        marks="(3mks)",
        teach_a=("Input devices send data into the computer. || Storage devices keep data. || Output devices present results to the user.",
                 "computer peripherals", ["Input: into computer", "Storage: keeps data", "Output: presents results"]),
        teach_b=("Webcam and joystick are input. || External hard disk and DVD are storage. || Monitor and headphones are output.",
                 "computer devices", ["Input: webcam, joystick", "Storage: hard disk, DVD", "Output: monitor, headphones"]),
        answer=["Input: webcam, joystick",
                "Storage: external hard disk, DVD",
                "Output: monitor, headphones"]),
    dict(
        stem="In your own words, what does it mean to keep personal data private?|Give one example of data that should be protected.",
        short="Data privacy.",
        marks="(2mks)",
        teach_a=("Data privacy means protecting personal information from unauthorized access, use or sharing.",
                 "password security phone", ["Protect personal information", "Control who accesses it"]),
        teach_b=("Private data includes passwords, ID numbers, phone numbers, health records, school records and mobile money PINs.",
                 "identity protection lock", ["Passwords and PINs", "ID and phone numbers", "Health or school records"]),
        answer=["Data privacy is protection of personal|information from unauthorized access or misuse",
                "Examples: passwords, ID numbers,|phone numbers or health records"]),
    dict(
        stem="State the function of each keyboard shortcut:|Ctrl + X, Ctrl + C, Ctrl + V, Ctrl + P.",
        short="Keyboard shortcuts.",
        marks="(4mks)",
        teach_a=("Shortcuts save time by avoiding menus. || Ctrl plus X cuts, and Ctrl plus C copies.",
                 "computer keyboard closeup", ["Ctrl+X: cut", "Ctrl+C: copy"]),
        teach_b=("Ctrl plus V pastes the cut or copied item. || Ctrl plus P opens the print command.",
                 "person typing keyboard", ["Ctrl+V: paste", "Ctrl+P: print"]),
        answer=["Ctrl + X: cut",
                "Ctrl + C: copy",
                "Ctrl + V: paste",
                "Ctrl + P: print"]),
    dict(
        stem="A learner is creating new social media accounts.|Give two reasons why protecting themselves online matters.",
        short="Online personal safety.",
        marks="(2mks)",
        teach_a=("Online safety protects both the person and the person's information. || Unsafe sharing can expose passwords, photos, money or location.",
                 "teen online safety africa", ["Protects personal information", "Prevents fraud and identity theft"]),
        teach_b=("Safe habits also protect learners from cyberbullying, harmful strangers and scams. || Think before you click or share.",
                 "cyber security phone lock", ["Reduces cyberbullying risk", "Protects against scams", "Think before clicking"]),
        answer=["Protects personal information|from hackers and fraud",
                "Prevents cyberbullying, identity theft|and online scams"]),
    dict(
        stem="Draw or arrange the data processing cycle in the correct order.|Label each stage.",
        short="Data processing cycle.",
        marks="(3mks)",
        teach_a=("A computer system follows a cycle. || First data enters the computer as input.",
                 "data entry computer", ["Input enters data", "Processing changes data"]),
        teach_b=("The CPU processes it, output presents the result, and storage keeps data or information for later use. || The order is input, processing, output, storage.",
                 "computer workflow diagram", ["Input → processing", "Output → storage", "Storage supports reuse"]),
        answer=["Input → Processing → Output → Storage",
                "Labels: input, processing,|output, storage"]),
    dict(
        stem="Scratch and Python look very different when creating programs.|Describe the main difference between block-based and typed programming.",
        short="Visual versus text-based programming.",
        marks="(1mks)",
        teach_a=("Visual programming uses graphical blocks that learners drag and join. || The blocks reduce typing errors and make logic easy to see.",
                 "visual programming blocks", ["Visual: drag-and-drop blocks", "Logic is visible"]),
        teach_b=("Text-based programming uses typed commands and exact syntax. || Python and JavaScript are common examples.",
                 "programming code laptop", ["Text-based: typed commands", "Requires exact syntax"]),
        answer=["Visual programming uses graphical blocks",
                "Text-based programming uses written|commands and exact syntax"]),
    dict(
        stem="A busy office introduces computers, email and digital records.|State two ways these ICT tools can make work faster or better.",
        short="ICT and workplace efficiency.",
        marks="(2mks)",
        teach_a=("ICT improves communication. || Email, messaging and video calls help workers share decisions quickly without travelling.",
                 "video call office africa", ["Faster communication", "Less travel and delay"]),
        teach_b=("ICT also improves storage, retrieval and organisation of information. || Digital records are easier to search than piles of paper.",
                 "digital files computer", ["Better storage and retrieval", "Automates repetitive tasks", "Improves record keeping"]),
        answer=["Enables faster communication",
                "Improves storage and retrieval|of information"]),
]


TOTAL_QUESTIONS = len(MCQS) + len(STRUCTURED)

# Short examiner guidance is included with each structured answer. These are
# mark-earning behaviours, not generic study advice.
EXAM_TIPS = {
    31: "Exam tip: define both methods before giving the reason;|the contrast carries the marks.",
    32: "Exam tip: give three distinct benefits,|not three versions of the same point.",
    33: "Exam tip: name each tool precisely;|vague answers such as 'cutters' may not score.",
    34: "Exam tip: use exact workshop names for labelled tools;|do not describe what they merely look like.",
    35: "Exam tip: separate safety rules from hardwood examples;|do not mix the two parts.",
    36: "Exam tip: connect tax to a public benefit,|not just the idea that it is good.",
    37: "Exam tip: think money, market, location and law;|precise one-line factors can score.",
    38: "Exam tip: write both the subtraction and division;|the working protects your method marks.",
    39: "Exam tip: list payment methods first,|then write the profit formula before substituting.",
    40: "Exam tip: use time as the key difference|and match each example to that time scale.",
    41: "Exam tip: use 'raw' for data and 'processed|or meaningful' for information.",
    42: "Exam tip: classify every device in the list;|an incomplete table loses easy marks.",
    43: "Exam tip: mention unauthorized access,|then support it with one concrete example.",
    44: "Exam tip: use the exact command names:|cut, copy, paste and print.",
    45: "Exam tip: name the harm being prevented;|do not write only 'to be safe'.",
    46: "Exam tip: order matters here;|storage must not come before processing.",
    47: "Exam tip: compare the input method:|dragging blocks versus typing exact syntax.",
    48: "Exam tip: give measurable improvements|such as speed, communication or retrieval.",
}

# ---------------- beat builders ----------------
def mcq_beats(i, q):
    """Rapid-fire MCQ with rotating structure.
    mode 0: answer+why in one beat
    mode 1: clue beat before answer
    mode 2: reveal beat then separate explanation beat
    """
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
        query = q.get("query", "technical workshop tools")
        beats.append(dict(id=f"q{n:02d}-clue", narration=f"Before the answer — think. || {clue}",
                          visual=visual_image(query),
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
        narr = f"The answer is {q['correct']} — {ans_word}. || {q['why']}"
        beats.append(dict(id=f"q{n:02d}-answer", narration=narr, visual={"kind": "none"},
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
    """Structured walkthrough with three rotating layouts."""
    n = i + 31
    layout = i % 3
    ov_img = {"image": q["image"]} if q.get("image") else {}
    tag = f"QUESTION {n}/{TOTAL_QUESTIONS}"
    plain = q["stem"].replace("|", " ")
    beats = []
    beats.append(dict(id=f"s{n}-read", narration=f"Question {n}. || {plain}", visual={"kind": "none"},
                      overlay=dict(kind="qread", tag=tag, question=q["stem"], marks=q["marks"], **ov_img)))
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
        # A: read -> attempt -> teach in two beats -> reveal
        beats += [attempt] + counts + [ta, tb, ans]
    elif layout == 1:
        # B: inspect/read -> attempt -> reveal first -> reinforcement teaching
        beats += [attempt] + counts + [ans, ta, tb]
    else:
        # C: clue first -> attempt -> deeper teaching -> reveal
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
    stem = "In orthographic projection, which view shows the building as seen directly from above?"
    opts = ["Front view", "Top or plan view", "End view", "Pictorial view"]
    qtext = stem + "|" + "|".join(f"{LETTERS[k]}. {o}" for k, o in enumerate(opts))
    tag = "BONUS CHALLENGE"
    extra = {"image": f"{MEDIA}/building-elevations.png"}
    out = []
    out.append(dict(id="bonus-read",
                    narration="Hold on! || Bonus challenge. || This one catches many learners. || " + stem + " || " + " ".join(f"{LETTERS[k]}. {o}." for k, o in enumerate(opts)) + " || Five seconds — think carefully.",
                    visual={"kind": "none"}, overlay=dict(kind="qread", tag=tag, question=qtext, marks="BONUS", **extra)))
    for c in range(1, 6):
        out.append(dict(id=f"bonus-count{c}", sfx="data/sfx/tick-1s.mp3", visual={"kind": "none"},
                        overlay=dict(kind="qcount", tag=tag, question=qtext, marks="BONUS", number=6 - c, **extra)))
    out.append(dict(id="bonus-go", sfx="data/sfx/go.mp3", visual={"kind": "none"},
                    overlay=dict(kind="qcount", tag=tag, question=qtext, marks="BONUS", number=0, **extra)))
    out.append(dict(id="bonus-answer", narration="The answer is B — top or plan view.",
                    visual={"kind": "none"}, overlay=dict(kind="qanswer", tag=tag, question=qtext, marks="BONUS",
                    title="ANSWER - B", lines=["B. Top or plan view"], **extra), mix_sfx="data/sfx/ding.mp3"))
    out.append(dict(id="bonus-why", narration="In orthographic projection, each flat view shows one accurate direction. || The view from directly above is called the plan view or top view.",
                    visual={"kind": "image", "path": f"{MEDIA}/building-elevations.png"},
                    overlay=dict(kind="list", title="WHY B WORKS", lines=["Orthographic views are direction-specific", "Above view = plan or top view"], mix_sfx="data/sfx/whoosh.mp3")))
    return out


# ---------------- assemble ----------------
beats = []
total_questions = len(MCQS) + len(STRUCTURED)
beats.append(title_beat("intro",
    "Karibu sana! || Grade nine pre-technical studies — end of term two, full practice-paper walkthrough. || Your challenge: score thirty-eight or more out of forty-eight. || First target — twenty-five out of thirty in the speed round. || Every question, you attempt it before the answer comes. || And somewhere in the middle, a surprise bonus challenge is waiting. || Pen and paper ready? || Let us begin.",
    "technical drawing", ["GRADE 9 PRE-TECHNICAL", "End Term 2 - Practice Paper"], f"ALL {total_questions} QUESTIONS", video=True))
beats.append(title_beat("sec-a",
    "Section A. || Thirty quick questions. || Read, think, and lock in your answer before the countdown ends.",
    "students writing exam", ["SECTION A", f"{len(MCQS)} quick-fire questions"], "SPEED ROUND", video=True))
for i, q in enumerate(MCQS):
    beats += mcq_beats(i, q)
    if i + 1 == 10:
        beats.append(milestone_beat("checkpoint-10", 10,
            "Checkpoint. || Ten questions down. || If you have eight or more, that is a strong start. || Protect your streak — twenty more quick questions are coming.",
            "10 DOWN — STREAK CHECK", "8+ correct is a strong start"))
    if i + 1 == 15:
        beats += bonus_beats()
    if i + 1 == 20:
        beats.append(milestone_beat("checkpoint-20", 20,
            "Checkpoint. || Twenty questions complete — only ten remain in the speed round. || If you are above fifteen correct, you are on target. || Stay sharp.",
            "20 DOWN — ON TARGET?", "15+ correct keeps the 25/30 challenge alive"))
beats.append(title_beat("sec-b",
    "Section B — structured questions. || Now we slow down and go deep. || Write full answers before each reveal. || The layout will keep changing, so stay alert.",
    "students practical workshop", ["SECTION B", f"{len(STRUCTURED)} structured questions"], "DEEP DIVE", video=True))
for i, q in enumerate(STRUCTURED):
    beats += struct_beats(i, q)
beats.append(title_beat("outro",
    f"That is the whole practice paper — {total_questions} questions, plus the bonus challenge. || Now count your score. || Thirty-eight or more: excellent work. || Twenty-eight to thirty-seven: strong progress — patch the gaps. || Below twenty-eight: do not panic; replay the questions you missed and attempt them again. || Drop your score in the comments. || The next revision challenge will be even tougher.",
    "computer classroom africa", ["COMMENT YOUR SCORE", "Subscribe for the next paper"], "SECTION A + B"))

# Restrained contextual Soundza effects: one short cue at the start of the beat,
# mixed quietly under narration by scenevideo.encode_beat. Interface whooshes stay elsewhere.
CONTEXT_SFX = {
    "sec-a": "data/sfx/pencil-writing.wav",
    "q06-why": "data/sfx/hammer-hit.wav",
    "s34-teach-a": "data/sfx/hammer-hit.wav",
    "s39-teach-a": "data/sfx/phone-notification.wav",
    "s39-teach-b": "data/sfx/cash-register.wav",
    "s42-teach-a": "data/sfx/mouse-click.wav",
    "s44-teach-a": "data/sfx/keyboard-typing.wav",
    "s44-teach-b": "data/sfx/keyboard-typing.wav",
    "s47-teach-a": "data/sfx/mouse-click.wav",
}
for beat in beats:
    sfx_path = CONTEXT_SFX.get(beat["id"])
    if sfx_path and Path(sfx_path).exists():
        if "mix_sfx" in beat:
            beat["mix_sfx"] = sfx_path
        else:
            beat.setdefault("overlay", {})["mix_sfx"] = sfx_path

# Kroki-generated instructional diagrams replace generic stock visuals only for
# concepts that are genuinely easier to understand as diagrams.
KROKI_VISUALS = {
    "s41-teach-b": "data/g9pretech/kroki-data-vs-information.png",
    "s46-teach-b": "data/g9pretech/kroki-data-processing-cycle.png",
    "s47-teach-a": "data/g9pretech/kroki-visual-vs-text-programming.png",
}
for beat in beats:
    diagram = KROKI_VISUALS.get(beat["id"])
    if diagram and Path(diagram).exists():
        beat["visual"] = {"kind": "image", "path": diagram}

script = dict(title="Grade 9 Pre-Technical Studies End Term 2 - recreated walkthrough", voice="en-KE-ChilembaNeural", beats=beats)
Path("data/g9pretech/scenes-script.json").write_text(json.dumps(script, indent=1))
print("beats:", len(beats))
print("mcqs:", len(MCQS), "structured:", len(STRUCTURED), "total questions:", total_questions)
from collections import Counter
print("letters:", Counter(q["correct"] for q in MCQS))
print("pixabay queries:", len({b["visual"].get("query") for b in beats if b.get("visual", {}).get("kind", "").startswith("pixabay")}))
