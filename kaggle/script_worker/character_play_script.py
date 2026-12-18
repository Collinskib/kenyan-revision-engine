import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

TOPIC = "__TOPIC__"
MODEL_ID = "Qwen/Qwen2.5-3B-Instruct"
OUT = Path("/kaggle/working/output")
OUT.mkdir(parents=True, exist_ok=True)

subprocess.run([
    sys.executable, "-m", "pip", "install", "-q",
    "transformers==4.47.1", "accelerate==1.2.1"
], check=True)

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

SPEAKERS = ["beka", "mama_soil", "professor_worm", "kuku"]
VISUALS = ["farm", "rain", "definition", "runoff", "wind", "types", "effects", "control", "recap"]

PROMPT = """Write a funny Kenyan middle-school revision mini-play about {topic}.
It must not be a lecture. Use recurring characters, conflict, jokes, dialogue and accurate curriculum facts.

Characters:
- beka: curious student who asks the questions learners would ask
- mama_soil: warm anthropomorphic topsoil character
- professor_worm: funny but precise science investigator
- kuku: chaotic chicken comic relief, but never at the expense of learning

Required learning arc for soil erosion:
1. hook: topsoil appears to have escaped
2. definition: removal plus transportation of topsoil
3. water erosion and runoff on bare ground
4. wind erosion on dry loose exposed soil
5. sheet, rill and gully erosion distinctions
6. effects: lower fertility, exposed roots, sediment in rivers/dams
7. control: vegetation cover, mulching, grass strips, contour farming, terracing
8. concise memorable recap

Return ONLY valid JSON in exactly this shape:
{{
  "title": "short episode title",
  "beats": [
    {{"id":"snake_case_unique", "speaker":"beka", "text":"4 to 34 words", "visual":"farm", "emotion":"neutral"}}
  ]
}}

Rules:
- 18 to 22 beats
- use only these speakers: {speakers}
- use only these visuals: {visuals}
- every speaker must speak at least twice
- dialogue should sound like people talking, not a textbook
- include at least three jokes, but keep facts precise
- no option letters, no markdown, no commentary outside JSON
- emotions may be neutral or shocked
""".format(topic=TOPIC, speakers=SPEAKERS, visuals=VISUALS)


def extract_json(text):
    match = re.search(r"\{.*\}", text, flags=re.S)
    if not match:
        raise ValueError("model did not return a JSON object")
    return json.loads(match.group(0))


def validate(data):
    errors=[]
    beats=data.get("beats")
    if not isinstance(beats,list) or not 15<=len(beats)<=24:
        errors.append("beats must be a list of 15-24 rows")
        beats=beats if isinstance(beats,list) else []
    counts={name:0 for name in SPEAKERS}
    ids=set()
    combined=[]
    for i,row in enumerate(beats,1):
        if not isinstance(row,dict):
            errors.append(f"beat {i} is not an object"); continue
        bid=str(row.get("id",""))
        speaker=str(row.get("speaker",""))
        text=str(row.get("text","")).strip()
        visual=str(row.get("visual",""))
        if not bid or bid in ids: errors.append(f"beat {i} missing/duplicate id")
        ids.add(bid)
        if speaker not in SPEAKERS: errors.append(f"beat {i} bad speaker {speaker}")
        else: counts[speaker]+=1
        if visual not in VISUALS: errors.append(f"beat {i} bad visual {visual}")
        if not 4<=len(text.split())<=42: errors.append(f"beat {i} text length invalid")
        combined.append(text.lower())
    for speaker,count in counts.items():
        if count<2: errors.append(f"{speaker} speaks fewer than twice")
    corpus=" ".join(combined)
    for term in ["removal","transportation","topsoil","runoff","wind","sheet","rill","gully","mulch","contour","terrace"]:
        if term not in corpus: errors.append(f"missing curriculum term {term}")
    return errors


def main():
    tokenizer=AutoTokenizer.from_pretrained(MODEL_ID)
    model=AutoModelForCausalLM.from_pretrained(
        MODEL_ID,
        torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
        device_map="auto" if torch.cuda.is_available() else None,
    )
    messages=[
        {"role":"system","content":"You write tightly structured valid JSON for educational video production. You never invent unsafe facts."},
        {"role":"user","content":PROMPT},
    ]
    model_input=tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,return_tensors="pt").to(model.device)
    generated=model.generate(model_input,max_new_tokens=2600,do_sample=True,temperature=0.75,top_p=0.9)
    text=tokenizer.decode(generated[0][model_input.shape[-1]:],skip_special_tokens=True)
    (OUT/"raw-model-output.txt").write_text(text,encoding="utf-8")
    data=extract_json(text)
    errors=validate(data)
    manifest={
        "model":MODEL_ID,
        "topic":TOPIC,
        "generated_at":datetime.now(timezone.utc).isoformat(),
        "validation_errors":errors,
        "requires_human_review":True,
    }
    (OUT/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    (OUT/"episode.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
    Path("/kaggle/working/episode.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
    Path("/kaggle/working/manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    if errors:
        raise SystemExit("invalid episode: "+"; ".join(errors))
    print(json.dumps({"beats":len(data["beats"]),"model":MODEL_ID,"topic":TOPIC},indent=2))


if __name__=="__main__":
    main()
