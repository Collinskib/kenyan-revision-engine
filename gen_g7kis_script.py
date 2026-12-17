"""Grade 7 Kiswahili End Term 2 — recreated production script.
Sections: ufahamu technique -> passage briefs + rapid MCQs -> logic table -> dialogue ->
cloze -> grammar MCQs -> insha technique bonus. Narration in Kiswahili."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

LETTERS = ["A", "B", "C", "D"]

def mcq(idnum, q, prefix="q"):
    """rapid-fire beats for one MCQ"""
    n = idnum
    opt_text = "|".join(f"{LETTERS[k]}. {o}" for k, o in enumerate(q["opts"]))
    qtext = q["stem"] + "|" + opt_text
    extra = {}
    if q.get("image"):
        extra["image"] = q["image"]
    if q.get("pre"):
        qtext = q["pre"] + "|" + qtext
    ci = LETTERS.index(q["correct"])
    ans_word = q["opts"][ci]
    beats = []
    narr = f"Swali la {n}. || {q['stem']} || " + " ".join(f"{LETTERS[k]}. {o}." for k, o in enumerate(q["opts"])) + " || Sekunde tano zako zinaanza sasa."
    beats.append(dict(id=f"{prefix}{n:02d}-read", narration=narr, visual={"kind": "none"},
                      overlay=dict(kind="qread", tag=f"SWALI LA {n}", question=qtext, marks="", **extra)))
    for c in range(1, 6):
        beats.append(dict(id=f"{prefix}{n:02d}-count{c}", sfx="data/sfx/tick-1s.mp3", visual={"kind": "none"},
                          overlay=dict(kind="qcount", tag=f"SWALI LA {n}", question=qtext, marks="", number=6 - c, **extra)))
    beats.append(dict(id=f"{prefix}{n:02d}-go", sfx="data/sfx/go.mp3", visual={"kind": "none"},
                      overlay=dict(kind="qcount", tag=f"SWALI LA {n}", question=qtext, marks="", number=0, **extra)))
    narr = f"Jibu ni {q['correct']} — {ans_word}. || {q['why']}"
    beats.append(dict(id=f"{prefix}{n:02d}-answer", narration=narr, visual={"kind": "none"},
                      overlay=dict(kind="qanswer", tag=f"SWALI LA {n}", question=qtext, marks="",
                                   title=f"JIBU - {q['correct']}", lines=[f"{q['correct']}. {ans_word}", q["why"]], **extra)))
    return beats

def teach(bid, narration, query, title, lines):
    return dict(id=bid, narration=narration, visual={"kind": "pixabay", "query": query},
                overlay=dict(kind="list", title=title, lines=lines))

def titlecard(bid, narration, query, lines, chip):
    return dict(id=bid, narration=narration, visual={"kind": "pixabay", "query": query},
                overlay=dict(kind="title", lines=lines, chip=chip))

# ---------------- data: ufahamu passages ----------------
BRIEF1_LINES = [
    "Jiji la Baraka: kamera za CCTV|na huduma za dharura zimewekwa",
    "Polisi + jamii: mpango wa|MLINZI WA MTAA (doria, taarifa)",
    "Vituo vinasaidia wanawake/watoto:|msaada wa kisheria + ushauri",
    "Matokeo: biashara bila hofu,|uchumi na amani vimeimarika",
]
BRIEF1_NARR = "Sikiliza kwa makini — huu ndio muhtasari wa kifungu cha kwanza. || Jiji la Baraka limeimarisha usalama wake. || Kamishna ameweka kamera za ulinzi na kuboresha huduma za dharura. || Polisi wanashirikiana na jamii kupitia mpango uitwao Mlinzi wa Mtaa — wananchi hufanya doria na kutoa taarifa za uhalifu. || Vituo maalum vinawasaidia wanawake na watoto wanaokumbwa na ukatili, kwa msaada wa kisheria na ushauri wa kisaikolojia. || Matokeo yake — watu wanafanya biashara bila hofu, na jiji limeimarika kiuchumi na kwa amani. || Maswali yafuatayo yanatokana na muhtasari huu."

P1 = [
    dict(stem="Ni hatua ipi iliyochukuliwa na Kamishna kuboresha usalama jijini?",
         opts=["Kuwafukuza wahalifu mjini", "Kujenga vituo vingi vya polisi", "Kuweka kamera za ulinzi na huduma za dharura", "Kufunga soko mapema"],
         correct="C", why="Kamera za ulinzi na huduma za dharura ndio hatua kuu zilizotajwa."),
    dict(stem="Mpango wa Mlinzi wa Mtaa unategemea nini?",
         opts=["Kuajiri askari wageni", "Wananchi kufanya doria na kutoa taarifa", "Kutoa zawadi kwa wahalifu", "Kufunga mipaka ya miji"],
         correct="B", why="Mpango huwaweka wananchi katikati ya doria na taarifa za uhalifu."),
    dict(stem="Vituo maalum vinawepo ili kusaidia nani?",
         opts=["Wanawake na watoto wanaokumbwa na ukatili", "Wafanyabiashara wakubwa", "Watalii wa nje", "Mabinafsi mashuhuri"],
         correct="A", why="Vituo hivyo ni kwa ajili ya wanawake na watoto wanaoteseka kwa ukatili."),
    dict(stem="Huduma zinazotolewa vituoni ni zipi?",
         opts=["Huduma za kijeshi", "Msaada wa kisheria na ushauri wa kisaikolojia", "Huduma za uhandisi", "Huduma za kibenki"],
         correct="B", why="Kisheria na kisaikolojia — ndio msaada unaotolewa vituoni."),
    dict(stem="Jiji la Baraka limefanikiwa kuimarika katika vipengele gani?",
         opts=["Kilimo na uvuvi", "Elimu na afya", "Uchumi na amani", "Michezo na sanaa"],
         correct="C", why="Hitimisho la kifungu — uchumi na amani."),
    dict(stem="Kwa nini watu sasa wanafanya biashara bila hofu?",
         opts=["Usalama umeimarika", "Kodi imepungua", "Barabara zimetengenezwa", "Wateja wameongezeka"],
         correct="A", why="Usalama ulipoimarika, hofu ikaondoka."),
    dict(stem="Mafanikio ya jiji yametokana na juhudi za nani?",
         opts=["Serikali pekee", "Polisi pekee", "Kamishna, polisi na jamii kwa pamoja", "Mashirika ya nje"],
         correct="C", why="Ni kazi ya pamoja — hakuna aliyeifanya peke yake."),
    dict(stem="Neno 'doria' lina maana gani kulingana na kifungu?",
         opts=["Matepea ya kuzunguka kulinda usalama", "Kukaa nyumbani bila kazi", "Kuendesha mbio", "Kupiga kelele"],
         correct="A", why="Doria ni matepea — kwenda zungukazunguka kulinda usalama."),
    dict(stem="Ukatili dhidi ya wanawake na watoto unapokonywa vipi kifunguni?",
         opts=["Kwa vituo vya msaada na ushauri", "Kwa kuwafukuza mjini", "Kwa kuziba masikio", "Kwa kutenga jiji"],
         correct="A", why="Vituo maalum ndivyo silaha ya kifungu dhidi ya ukatili."),
]

BRIEF2_LINES = [
    "Kijiji cha Neema: kilitumia|kuni na makaa — ukataji miti, moshi",
    "Mama Zawadi + mwanafunzi wa uhandisi:|walihamasisha nishati safi",
    "Warsha zilifanyika; wafadhili, serikali|na mashirika walitoa vifaa",
    "Matokeo: moshi ulipungua, wanawake|walipata muda, watoto wakasoma usiku",
]
BRIEF2_NARR = "Kifungu cha pili. || Kijiji cha Neema kilitegemea kuni na makaa kwa mapishi — hilo lilisababisha ukataji miti ovyo, moshi majumbani na matatizo ya kiafya. || Mama Zawadi, mkulima na mjasiriamali, kwa kushirikiana na mwanafunzi wa uhandisi, walihamasisha matumizi ya nishati safi — majiko ya gesi na sola. || Warsha ziliandaliwa, wafadhili walitoa vifaa vya mwanzo, serikali ya kata na mashirika ya mazingira yakisaidia. || Matokeo — moshi ulipungua, wanawake wakapata muda wa shughuli za maendeleo, watoto wakasoma usiku bila shida, mazingira yakarejea. || Maswali yafuatayo yanatokana na muhtasari huu."

P2 = [
    dict(stem="Changamoto kuu ya kijiji cha Neema ilikuwa ipi?",
         opts=["Ukosefu wa maji", "Kutegemea kuni na makaa", "Ukosefu wa shule", "Njaa kali"],
         correct="B", why="Kuni na makaa ndio chanzo cha matatizo yote ya kijiji."),
    dict(stem="Matatizo ya kiafya yalitokana na nini?",
         opts=["Maji machafu", "Moshi majumbani", "Magonjwa ya kuambukiza", "Wadudu"],
         correct="B", why="Moshi wa kuni na makaa ndio ulioathiri afya."),
    dict(stem="Ni nani walioongoza mabadiliko ya nishati kijijini?",
         opts=["Kamishna wa polisi", "Mwalimu mkuu", "Mama Zawadi na mwanafunzi wa uhandisi", "Wafanyabiashara"],
         correct="C", why="Wawili hao ndio viongozi wa mapambano ya nishati safi."),
    dict(stem="Nishati safi zilizohamasishwa ni zipi?",
         opts=["Kuni na makaa", "Mafuta ya taa", "Majiko ya gesi na sola", "Umeme wa zima"],
         correct="C", why="Gesi na sola — ndio nishati safi zilizotajwa."),
    dict(stem="Vifaa vya mwanzo vilitolewa na nani?",
         opts=["Wafadhili, serikali ya kata na mashirika ya mazingira", "Benki", "Shule", "Wageni wa nje"],
         correct="A", why="Msaada ulitoka kwa wafadhili na taasisi za mazingira pamoja na serikali ya kata."),
    dict(stem="Wanawake walinufaika vipi?",
         opts=["Walipata muda wa shughuli za maendeleo", "Walipata majumba", "Walipelekwa mjini", "Walipata pesa"],
         correct="A", why="Muda wao wa kuni uligeuka kuwa muda wa maendeleo."),
    dict(stem="Watoto walinufaika vipi?",
         opts=["Walicheza zaidi", "Walisoma usiku bila shida", "Walipata uniform", "Walihama kijijini"],
         correct="B", why="Taa safi ziliwawezesha kusoma usiku."),
    dict(stem="Hatimaye kijiji kikawa ishara ya nini?",
         opts=["Umaskini", "Maendeleo na mshikamano", "Uchafuzi", "Matelezo"],
         correct="B", why="Kijiji kikawa ishara ya maendeleo na mshikamano wa jamii."),
]

# logic table Q18-20
TABLE_IMG = "data/g7kis/table.png"

def draw_table():
    header = ["Mteja", "Jumatatu", "Jumanne", "Jumatano", "Alhamisi", "Ijumaa"]
    rows = [
        ["Achieng", "Spinichi", "Karoti", "Hoho", "Nyanya", "Spinichi"],
        ["Omondi", "Karoti", "Spinichi", "Karoti", "Spinichi", "Karoti"],
        ["Wanjiru", "Hoho", "Karoti", "Spinichi", "Nyanya", "Spinichi"],
        ["Kiptoo", "Nyanya", "Hoho", "Spinichi", "Karoti", "Nyanya"],
    ]
    cw, rh = 150, 56
    Wt = 150 + 5 * 158
    Ht = rh * (len(rows) + 1) + 20
    img = Image.new("RGB", (Wt + 20, Ht), (255, 255, 255))
    d = ImageDraw.Draw(img)
    fnt = ImageFont.truetype("assets/fonts/Oswald-Bold.ttf", 26)
    fnt2 = ImageFont.truetype("assets/fonts/Oswald-Bold.ttf", 24)
    x0, y0 = 10, 10
    widths = [150] + [158] * 5
    # header
    x = x0
    for i, h in enumerate(header):
        d.rectangle((x, y0, x + widths[i], y0 + rh), fill=(11, 30, 51))
        tw = d.textlength(h, font=fnt)
        d.text((x + (widths[i] - tw) / 2, y0 + 12), h, font=fnt, fill=(245, 158, 11))
        x += widths[i]
    for r, row in enumerate(rows):
        y = y0 + rh * (r + 1)
        x = x0
        for c, cell in enumerate(row):
            fill = (235, 245, 238) if r % 2 == 0 else (255, 255, 255)
            if c == 0:
                fill = (215, 232, 222)
            d.rectangle((x, y, x + widths[c], y + rh), fill=fill, outline=(180, 190, 200))
            tw = d.textlength(cell, font=fnt2)
            d.text((x + (widths[c] - tw) / 2, y + 13), cell, font=fnt2, fill=(15, 23, 42))
            x += widths[c]
    img.save("data/g7kis/table.png")

draw_table()

TABLE_MCQS = [
    dict(stem="Mama Abedi anauza mboga sokoni. Jedwali linaonyesha nunuzi za wateja wanne. Mteja yupi anayeunua aina moja ya mboga mara tatu kwa wiki?",
         opts=["Achieng", "Omondi", "Wanjiru", "Kiptoo"],
         correct="B", why="Omondi huagiza karoti Jumatatu, Jumatano na Ijumaa — mara tatu.", image=TABLE_IMG),
    dict(stem="Kwa mujibu wa jedwali, mboga gani inayouzwa kwa wingi zaidi siku ya Ijumaa?",
         opts=["Spinichi", "Karoti", "Hoho", "Nyanya"],
         correct="A", why="Ijumaa — spinichi mara mbili; zingine mara moja tu.", image=TABLE_IMG),
    dict(stem="Ni siku gani ambayo kila mteja hununua mboga tofauti kabisa na wenzake?",
         opts=["Jumatatu", "Jumanne", "Jumatano", "Alhamisi"],
         correct="A", why="Jumatatu: spinichi, karoti, hoho, nyanya — zote tofauti.", image=TABLE_IMG),
]

# dialogue Q21-25 (recreated)
DIALOG_MCQS = [
    dict(stem="Tunapoendelea na mazungumzo — Baraka: 'Habari yako mama!' Mama yupo bustanini. Jibu lifaalo la mama ni lipi?|Mama: '....... unafika salama?'",
         opts=["Je", "Kweli", "Hapana", "Vizuri"],
         correct="A", why="'Je' ndicho kiulizo cha kawaida kinachoanza maswali ya hofu/ukarabati."),
    dict(stem="Baraka anasema: 'Tulifundishwa methali mpya shuleni. Methali ni ..... za jamii.'|Nafasi inapaswa kujazwa neno gani?",
         opts=["mapambo", "vyombo", "hazina", "rasilimali"],
         correct="C", why="Methali ni hazina za jamii — ndio usemi sahihi wa kawaida."),
    dict(stem="Baraka haelewi methali 'Mpanda ovyo hula ovyo.' Maana sahihi ni ipi?",
         opts=["Anayepanda vizuri hulima vibaya", "Anayefanya mambo ovyo hupata matokeo mabaya", "Anayekula ovyo hupanda vizuri", "Mla ovyo hupanda vizuri"],
         correct="B", why="Mpanda ovyo hula ovyo — matendo mabaya huzaa matokeo mabaya."),
    dict(stem="Mama anakubali maelezo ya Baraka kwa semaje ipasavyo?",
         opts=["Vema", "Hivyo", "Mbaya", "Nje"],
         correct="A", why="'Vema' ndio inayotumika kuidhinisha jambo zuri kwa ufupi."),
    dict(stem="Mama anamtakia mwanawe mafanikio akielekea kufanya kazi zake. Neno lipi linakamilisha mazungumzo?",
         opts=["Kaza buti", "Usijali kabisa", "Heshima", "Kaa raha"],
         correct="A", why="'Kaza buti' ni mshikamano wa kawaida wa kumtia moyo mtu."),
]

# cloze passage Q26-35 (recreated tech passage; each MCQ shows the gapped sentence)
CLOZE = [
    dict(stem="Teknolojia ya kidijitali ..... kubadilisha mawasiliano ya watu.",
         opts=["imeweza", "inachangia", "imekuwa", "inalazimisha"], correct="A",
         why="'Imeweza' ndio wakati uliokamilika unaooana na tamko hili."),
    dict(stem="Simu mahiri na kompyuta ..... watu kutuma ujumbe na kufanya mikutano ya video.",
         opts=["hushirikisha", "hufanya", "huwezesha", "huamua"], correct="C",
         why="'Huwezesha' — kuzingatia uwezo unaotolewa na vifaa hivyo."),
    dict(stem="Hali hii ..... mawasiliano kuwa ya haraka na rahisi.",
         opts=["huchelewesha", "huboresha", "huharibu", "hupinga"], correct="B",
         why="'Huboresha' — kuifanya hali iwe nzuri zaidi."),
    dict(stem="Mawasiliano hayo huwatia watu ..... mbali pamoja.",
         opts=["mtaa", "nchi", "maeneo", "sehemu"], correct="C",
         why="'Maeneo mbali' ndiyo kifungu sahihi cha nomino hapa."),
    dict(stem="Mitandao ya kijamii ..... mawasiliano ya papo kwa hapo.",
         opts=["huongeza", "hurahisisha", "huchunguza", "huburudisha"], correct="B",
         why="'Hurahisisha' — kuyafanya yawe rahisi zaidi."),
    dict(stem="Matumizi mabaya ya vifaa hivyo yanaweza ..... changamoto kubwa.",
         opts=["kuleta", "kuzuia", "kupumzisha", "kumaliza"], correct="A",
         why="'Kuleta changamoto' ndio muktadha sahihi wa lugha."),
    dict(stem="Changamoto hizo ni kama uenezaji wa habari za uongo na ..... wa faragha.",
         opts=["upotevu", "uvujaji", "uimarishaji", "uboreshaji"], correct="B",
         why="'Uvujaji wa faragha' — faragha inavyovuja."),
    dict(stem="Ni muhimu kutumia vifaa vya kidijitali kwa .....",
         opts=["nguvu", "tahadhari", "haraka", "pesa"], correct="B",
         why="Teknolojia hitaji 'tahadhari' — matumizi ya busara."),
    dict(stem="Elimu kuhusu matumizi salama ..... kupewa kipaumbele.",
         opts=["inapaswa", "inaweza", "haifai", "imeshindwa"], correct="A",
         why="'Inapaswa' — wajibu unaonyesha hitaji."),
    dict(stem="Hii itasaidia jamii kufaidika bila ..... madhara.",
         opts=["kupunguza", "kujua", "kuepuka", "kupata"], correct="D",
         why="'Kupata madhara' ndio muundo unaooana hapa — kufaidika bila ya kupata madhara."),
]

# grammar Q36-50 (recreated, concepts preserved)
GRAMMAR = [
    dict(stem="Kanusha sentensi hii:|'Angeijali shule yake angefaulu mtihani.'",
         opts=["Asipoijali shule yake hatafaulu mtihani", "Hajaijali shule yake wala mtihani", "Asingaliijali shule yake asingalifaulu mtihani", "Hatakuwa anaijali shule yake"],
         correct="A", why="Kanusho ya '-nge-' ni '-sipo-' — asipofanya, hatafanya."),
    dict(stem="Rafiki akikusihi 'karibu ule' utamjibuje?",
         opts=["sawa", "ahsante", "hewala", "starehe"],
         correct="B", why="'Ahsante' ndio jibu la enzi za sasa kwa mwaliko wa chakula."),
    dict(stem="Chagua nomino zilizo katika ngeli ya U-YA.",
         opts=["ugomvi, uyoga", "uti, ubongo", "ulezi, ugonjwa", "ubele, ufito"],
         correct="C", why="'Ulezi' na 'ugonjwa' — U umoja, YA wingi wake."),
    dict(stem="Msemo upi una maana ya kupiga hatua maendeleoni?",
         opts=["Kujikaza kisabuni", "Kupiga hatua", "Kuenda shoti", "Kuinama segemnege"],
         correct="B", why="'Kupiga hatua' ndio msemo wa maendeleo mazuri."),
    dict(stem="Badilisha kwa usemi wa taarifa:|'Watoto wetu watafika kesho,' mjomba alisema.",
         opts=["Mjomba alisema kuwa watoto wetu wangewasili siku ifuatayo", "Mjomba anasema kuwa watoto watatuja kesho", "Mjomba angesema watoto watafika kesho", "Mjomba amesema watoto wangefika"],
         correct="A", why="Taarifa: '-li-' kwa wakati uliopita na 'siku ifuatayo' badala ya 'kesho'."),
    dict(stem="Andika katika kauli ya kutendwa:|'Kaka alivunja kikombe cha nyumba.'",
         opts=["Kaka alivunjwa kikombe", "Kikombe cha nyumba kilivunjwa na kaka", "Nyumba ilivunja kikombe", "Kikombe kilimvunja kaka"],
         correct="B", why="Kauli ya kutendwa: kitendo kinapokelewa na 'kikombe' — kilivunjwa."),
    dict(stem="Chagua maelezo yaliyo sahihi kuhusu ushairi.",
         opts=["Tathnia ni shairi lenye beti tatu", "Tarbia ni ubeti wenye mishororo minne", "Tathlitha ni kipande cha pili", "Mizani ni maneno mafupi"],
         correct="B", why="Tarbia — ubeti wenye mishororo minne."),
    dict(stem="Chagua sentensi iliyoakifishwa ipasavyo.",
         opts=["Wanafunzi wangu -hasa wa kiume- wanapenda somo la Kiswahili.", "Mama, alipofika alituletea matunda, na mboga.", "Kumbe yeye ndiye aliyekusaidia?", "Je ukikimbizwa na simba utafanya nini."],
         correct="A", why="Nukta pensheni/mabano ya chemchemi hutumika kwa taarifa ya ziada katikati ya sentensi."),
    dict(stem="Tambua maneno yaliyoangaziwa:|'Baiskeli zangu zote zimeharibika.'|Ni aina gani za maneno?",
         opts=["Kivumishi, kiwakilishi", "Nomino, kielezi", "Kiwakilishi, nomino", "Kielezi, kivumishi"],
         correct="A", why="'Zangu' ni kivumishi, 'zote' ni kiwakilishi."),
    dict(stem="Jawabu lipi linaloonyesha nomino za aina moja pekee?",
         opts=["Moshi, wito, uovu", "Viatu, nywele, maziwa", "Kusoma, kuimba, kusudi", "Mwanzo, mwisho, kati"],
         correct="C", why="'Kusoma, kuimba, kusudi' — zote ni nomino za vitenzi (infinitive)."),
    dict(stem="Tambua kivumishi katika sentensi:|'Mkeka mpya umeuzwa tena bila idhini.'",
         opts=["tena", "idhini", "mpya", "bila"],
         correct="C", why="'Mpya' ndicho kivumishi — kinaelezea hali ya nomino 'mkeka'."),
    dict(stem="Kisawe cha neno 'ajuza' ni kipi?",
         opts=["mjukuu", "shaibu", "nyanya", "bikizee"],
         correct="D", why="'Ajuza' na 'bikizee' zina maana moja — mwanamke mzee."),
    dict(stem="Chagua maelezo sahihi kuhusu alama za uakifishaji.",
         opts=["Nukta pacha hutumiwa kabla ya kutaja mifano", "Mabano hutumiwa kunukuu usemi halisi", "Koloni hutumiwa baada ya orodha", "Koma hutumika katikati ya sentensi zote"],
         correct="A", why="Nukta pacha (:) hutangulia orodha na mifano."),
    dict(stem="Ni sentensi ipi isiyoonyesha kauli ya kutendeka?",
         opts=["Maji yalimwagika usiku kucha", "Mgonjwa ametapika baada ya kumeza dawa", "Wengi wamesikika wakikemea ufisadi", "Chakula chake kinalika"],
         correct="B", why="'Ametapika' ni kitendo cha mgonjwa mwenyewe — si kutendeka."),
    dict(stem="Andika wingi wa sentensi:|'Ufagio ulinunuliwa sokoni.'",
         opts=["Fagio zilinunuliwa sokoni", "Ufagio zilinunuliwa sokoni", "Fagio zilinunuliwa masokoni", "Ufagio ulinunuliwa masokoni"],
         correct="A", why="'Ufagio' (ngeli ya U) wingi wake ni 'fagio' — bila u-.") ,
]

# ---------------- build beats ----------------
beats = []
beats.append(titlecard("intro",
    "Karibu sana mwanafunzi! || Leo tunarekebisha mtihani mzima wa Kiswahili — gredi ya saba, mwisho wa muhula wa pili. || Maswali hamsini — kila swali utalijibu mwenyewe kabla ya jibu kutolewa. || Kalamu na karatasi tayari? || Twende kazi.",
    "african students classroom writing", ["GREDI YA 7 KISWAHILI", "Mwisho wa Muhula wa 2"], "MASWALI 50"))

# ufahamu technique section
beats.append(titlecard("sec-ufahamu",
    "Sehemu ya kwanza — ufahamu. || Kabla ya maswali, jifunze siri ya ufahamu. || Hii ndio sehemu wanafunzi wengi hupoteza alama bure.",
    "reading book student", ["UFAHAMU", "Siri ya kujibu"], "MBINU"))
for i, (txt, q, lines) in enumerate([
    ("Siri ya kwanza — soma maswali kabla ya kifungu.||Utakaposoma kifungu, tayari unajua unachotafuta.||Hii hukuokoa muda na mashaka.",
     "student reading book library", ["Soma maswali kwanza", "Jua unachotafuta"]),
    ("Siri ya pili — majibu yote yapo ndani ya kifungu.||Usilete maarifa yako ya nje.||Tafuta maneno ufunguo ya swali ndani ya kifungu.",
     "magnifying glass book", ["Majibu yapo kifunguni", "Tafuta maneno ufunguo"]),
    ("Siri ya tatu — ondoa majibu mabaya kwanza.||Mawili yakibaki — chagua linalojibu swali moja kwa moja, si linalozunguka.",
     "thinking student question", ["Ondoa yasiyowezekana", "Jibu la moja kwa moja"]),
]):
    beats.append(teach(f"ufahamu-tip-{i+1}", txt, q, f"MBINU {i+1} YA 3", lines))

# passage 1: brief then rapid MCQs
beats.append(dict(id="brief1", narration=BRIEF1_NARR, visual={"kind": "none"},
                  overlay=dict(kind="list", title="KIFUNGU 1 — MUHTASARI", lines=BRIEF1_LINES)))
for i, q in enumerate(P1, start=1):
    beats += mcq(i, q)

# passage 2: brief then rapid MCQs
beats.append(dict(id="brief2", narration=BRIEF2_NARR, visual={"kind": "none"},
                  overlay=dict(kind="list", title="KIFUNGU 2 — MUHTASARI", lines=BRIEF2_LINES)))
for i, q in enumerate(P2, start=10):
    beats += mcq(i, q)

# table questions 18-20
for i, q in enumerate(TABLE_MCQS, start=18):
    beats += mcq(i, q)

# dialogue 21-25
for i, q in enumerate(DIALOG_MCQS, start=21):
    beats += mcq(i, q)

# cloze 26-35
for i, q in enumerate(CLOZE, start=26):
    beats += mcq(i, q)

# grammar 36-50
for i, q in enumerate(GRAMMAR, start=36):
    beats += mcq(i, q)

# insha technique bonus
beats.append(titlecard("sec-insha",
    "Bonasi — insha. || Mtihani huu haukuwa na insha, lakini KJSEA itakuwa nayo. || Hizi ndio siri za alama za juu.",
    "student writing essay pen", ["BONASI — INSHA", "Jinsi ya kuandika"], "MBINU"))
for i, (txt, q, lines) in enumerate([
    ("Kabla ya kuandika — panga.||Chagua hoja kuu tatu au nne.||Kila hoja iwe aya yake.||Insha bora ni mpango, si bahati.",
     "writing notes planning", ["Panga hoja zako kwanza", "Aya moja — hoja moja"]),
    ("Utangulizi uvute, na hitimisho liwe na nguvu.||Tumia methali moja au mbili kwa makini.||Lugha safi huinua alama zaidi ya maneno magumu.",
     "book open study", ["Utangulizi wa kuvutia", "Methali kwa makini", "Hitimisho lenye nguvu"]),
    ("Angalia mahitaji ya swali — iko wazi: aina ya insha, idadi ya maneno, na hati.||Hatimilishi kwa kusahihisha — tahajia na uakifishaji hula alama.",
     "proofreading editing paper", ["Soma swali kwa makini", "Sahihisha kabla ya kuwasilisha"]),
]):
    beats.append(teach(f"insha-tip-{i+1}", txt, q, f"MBINU {i+1} YA 3", lines))

beats.append(titlecard("outro",
    "Huo ndio mwisho — maswali hamsini yamekamilika. || Hesabu alama zako uandiko kwenye maoni. || Endelea kufanya marejeleo kwa akili. || Tuonane katika karatasi inayofuata.",
    "happy students africa", ["ANDIKO ALAMA ZAKO", "Jisajili kwa karatasi nyingine"], "UFAHAMU + SARUFI"))

script = dict(title="Grade 7 Kiswahili End Term 2 - recreated walkthrough", voice="sw-KE-RafikiNeural", beats=beats)
Path("data/g7kis/scenes-script.json").write_text(json.dumps(script, indent=1))
print("beats:", len(beats))
