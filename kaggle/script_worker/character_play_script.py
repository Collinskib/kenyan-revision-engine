import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

TOPIC = "__TOPIC__"
MODEL_ID = "Qwen/Qwen2.5-3B-Instruct"
MAX_ATTEMPTS = 4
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
REQUIRED_TERMS = [
    "removal", "transportation", "topsoil", "runoff", "wind",
    "sheet", "rill", "gully", "mulch", "contour", "terrace"
]

BASE_PROMPT = """Write a funny Kenyan middle-school revision mini-play about {topic}.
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
- every speaker must speak at least twice, including kuku
- the exact curriculum words {terms} must each appear at least once in dialogue
- dialogue should sound like people talking, not a textbook
- include at least three jokes, but keep facts precise
- use only the emotions neutral or shocked
- speaker values must use underscores exactly: mama_soil and professor_worm
- sheet, rill and gully are curriculum words, not visual values; use visual "types" for that section
- no option letters, no markdown, no commentary outside JSON

Example definition beat, rephrase it but preserve the exact science:
{{"id":"definition_exact", "speaker":"professor_worm", "text":"Soil erosion is the removal and transportation of topsoil by water or wind.", "visual":"definition", "emotion":"neutral"}}

Example control beat, rephrase it but preserve the exact methods:
{{"id":"control_exact", "speaker":"professor_worm", "text":"Mulch bare ground, plant grass strips, use contour farming, and build terraces on steep slopes.", "visual":"control", "emotion":"neutral"}}
"""


def build_prompt(feedback=""):
    prompt = BASE_PROMPT.format(topic=TOPIC, speakers=SPEAKERS, visuals=VISUALS, terms=REQUIRED_TERMS)
    if feedback:
        prompt += "\nThe previous attempt failed validation. Rewrite the whole JSON and fix every listed problem:\n" + feedback + "\n"
    return prompt


def extract_json(text):
    match = re.search(r"\{.*\}", text, flags=re.S)
    if not match:
        raise ValueError("model did not return a JSON object")
    return json.loads(match.group(0))


def normalize(data):
    rows=data.get("beats") if isinstance(data,dict) else []
    if not isinstance(rows,list):
        return data
    definition_assigned=False
    for i,row in enumerate(rows,1):
        if not isinstance(row,dict):
            continue
        row["id"]=str(row.get("id") or row.get("beat_id") or row.get("scene_id") or f"beat_{i:02d}").strip().lower().replace("-","_").replace(" ","_")
        speaker=str(row.get("speaker","")).strip().lower().replace("-","_").replace(" ","_")
        speaker_aliases={
            "mamasoil":"mama_soil", "mama":"mama_soil", "soil":"mama_soil",
            "professor":"professor_worm", "professorworm":"professor_worm", "prof_worm":"professor_worm", "worm":"professor_worm",
            "chicken":"kuku",
        }
        row["speaker"]=speaker_aliases.get(speaker,speaker)
        visual=str(row.get("visual","farm")).strip().lower().replace("-","_").replace(" ","_")
        text=str(row.get("text","")).strip()
        visual_aliases={
            "erosion_types":"types", "water_erosion_types":"types",
            "water":"runoff", "rain_runoff":"runoff", "erosion_definition":"definition",
            "solution":"control", "solutions":"control", "prevention":"control", "damage":"effects", "damages":"effects",
        }
        visual=visual_aliases.get(visual,visual)
        lower=text.lower()
        if visual not in VISUALS:
            if any(term in lower for term in ["sheet","rill","gull"]): visual="types"
            elif "runoff" in lower: visual="runoff"
            elif "wind" in lower: visual="wind"
            elif any(term in lower for term in ["mulch","contour","terrace","grass strip","vegetation"]): visual="control"
            elif any(term in lower for term in ["fertility","sediment","roots","rivers","dams"]): visual="effects"
            elif any(term in lower for term in ["remember","recap"]): visual="recap"
            else: visual="farm"
        if not definition_assigned and ("soil erosion is" in lower or lower.startswith("erosion is")):
            visual="definition"
            definition_assigned=True
        row["visual"]=visual
        row["text"]=text
        if str(row.get("emotion","neutral")) not in {"neutral","shocked"}:
            row["emotion"]="neutral"
    return data


def unique_id(rows,base):
    existing={str(row.get("id","")) for row in rows if isinstance(row,dict)}
    candidate=base
    n=2
    while candidate in existing:
        candidate=f"{base}_{n}"
        n+=1
    return candidate


def insert_beat(rows,index,beat):
    beat["id"]=unique_id(rows,beat["id"])
    rows.insert(max(0,min(index,len(rows))),beat)


def term_present(corpus,term):
    patterns={
        "removal":r"\bremoval\b",
        "transportation":r"\btransportation\b",
        "topsoil":r"\btopsoil\b",
        "runoff":r"\brun-?off\b",
        "wind":r"\bwinds?\b",
        "sheet":r"\bsheets?\b",
        "rill":r"\brills?\b",
        "gully":r"\bgull(?:y|ies)\b",
        "mulch":r"\bmulch(?:es|ing)?\b",
        "contour":r"\bcontour(?:ing)?\b",
        "terrace":r"\bterrac(?:e|es|ing)\b",
    }
    return re.search(patterns.get(term,re.escape(term)),corpus) is not None


def curriculum_repair(data):
    """Deterministic curriculum-editor repairs; every repair is disclosed in the manifest."""
    rows=data.get("beats") if isinstance(data,dict) else []
    repairs=[]
    if not isinstance(rows,list) or not rows:
        return data,repairs

    canonical_definition="Soil erosion is the removal and transportation of topsoil by water and wind."
    definition_rows=[row for row in rows if isinstance(row,dict) and row.get("visual")=="definition"]
    definition_text=" ".join(str(row.get("text","")).lower() for row in definition_rows)
    if "removal" not in definition_text or "transportation" not in definition_text:
        if definition_rows:
            definition_rows[0]["text"]=canonical_definition
            definition_rows[0]["speaker"]="professor_worm"
            repairs.append("replaced imprecise definition with precise curriculum definition")
        else:
            insert_beat(rows,2,{
                "id":"curriculum_definition_anchor",
                "speaker":"professor_worm",
                "text":canonical_definition,
                "visual":"definition",
                "emotion":"neutral",
            })
            repairs.append("inserted precise definition anchor")

    if not any(isinstance(row,dict) and row.get("visual")=="runoff" for row in rows):
        definition_index=next((i for i,row in enumerate(rows) if isinstance(row,dict) and row.get("visual")=="definition"),1)
        insert_beat(rows,definition_index+1,{
            "id":"curriculum_runoff_anchor",
            "speaker":"professor_worm",
            "text":"Runoff is rainwater flowing over bare ground, carrying loosened topsoil downhill.",
            "visual":"runoff",
            "emotion":"neutral",
        })
        repairs.append("inserted runoff section anchor")

    if not any(isinstance(row,dict) and row.get("visual")=="wind" for row in rows):
        runoff_index=next((i for i,row in enumerate(rows) if isinstance(row,dict) and row.get("visual")=="runoff"),2)
        insert_beat(rows,runoff_index+1,{
            "id":"curriculum_wind_anchor",
            "speaker":"mama_soil",
            "text":"Wind also blows away dry loose topsoil when vegetation does not protect the surface.",
            "visual":"wind",
            "emotion":"neutral",
        })
        repairs.append("inserted wind section anchor")

    corpus=" ".join(str(row.get("text","")).lower() for row in rows if isinstance(row,dict))
    if not any(isinstance(row,dict) and row.get("visual")=="types" for row in rows) or not all(term_present(corpus,term) for term in ["sheet","rill","gully"]):
        wind_index=next((i for i,row in enumerate(rows) if isinstance(row,dict) and row.get("visual")=="wind"),3)
        insert_beat(rows,wind_index+1,{
            "id":"curriculum_types_anchor",
            "speaker":"professor_worm",
            "text":"Sheet erosion removes a thin layer, rill erosion cuts small channels, and gully erosion digs large deep channels.",
            "visual":"types",
            "emotion":"neutral",
        })
        repairs.append("inserted erosion-types section anchor")

    if not any(isinstance(row,dict) and row.get("visual")=="effects" for row in rows):
        types_index=next((i for i,row in enumerate(rows) if isinstance(row,dict) and row.get("visual")=="types"),4)
        insert_beat(rows,types_index+1,{
            "id":"curriculum_effects_anchor",
            "speaker":"mama_soil",
            "text":"Erosion lowers soil fertility, exposes plant roots, and dumps sediment into rivers and dams.",
            "visual":"effects",
            "emotion":"neutral",
        })
        repairs.append("inserted effects section anchor")

    control_rows=[row for row in rows if isinstance(row,dict) and row.get("visual")=="control"]
    control_corpus=" ".join(str(row.get("text","")).lower() for row in control_rows)
    missing_methods=[]
    if not term_present(control_corpus,"mulch"): missing_methods.append("mulching bare ground")
    if not term_present(control_corpus,"contour"): missing_methods.append("contour farming")
    if not term_present(control_corpus,"terrace"): missing_methods.append("terracing steep slopes")
    if not control_rows:
        effects_index=next((i for i,row in enumerate(rows) if isinstance(row,dict) and row.get("visual")=="effects"),len(rows)-1)
        insert_beat(rows,effects_index+1,{
            "id":"curriculum_control_anchor",
            "speaker":"professor_worm",
            "text":"Mulch bare ground, plant grass strips, use contour farming, and build terraces on steep slopes.",
            "visual":"control",
            "emotion":"neutral",
        })
        repairs.append("inserted control section anchor")
    elif missing_methods:
        single_additions={
            "mulching bare ground":"Mulching bare ground protects the topsoil.",
            "contour farming":"Contour farming means ploughing across the slope.",
            "terracing steep slopes":"Terracing steep slopes slows runoff.",
        }
        if len(missing_methods)==1:
            addition=single_additions[missing_methods[0]]
        else:
            addition="Also protect soil with "+", ".join(missing_methods[:-1])+(" and " if len(missing_methods)>1 else "")+missing_methods[-1]+"."
        target=control_rows[0]
        if len((str(target.get("text",""))+" "+addition).split())<=42:
            base=str(target.get("text","")).strip().rstrip(".!")
            target["text"]=base+". "+addition
            repairs.append("extended existing control beat with missing methods")
        else:
            control_index=rows.index(target)
            insert_beat(rows,control_index+1,{
                "id":"curriculum_control_anchor",
                "speaker":"professor_worm",
                "text":"Mulch bare ground, plant grass strips, use contour farming, and build terraces on steep slopes.",
                "visual":"control",
                "emotion":"neutral",
            })
            repairs.append("inserted soil-control anchor")

    if not any(isinstance(row,dict) and row.get("visual")=="recap" for row in rows):
        rows.append({
            "id":unique_id(rows,"curriculum_recap_anchor"),
            "speaker":"professor_worm",
            "text":"Remember: erosion is removal plus transportation. Cover soil and slow runoff before rills become gullies.",
            "visual":"recap",
            "emotion":"neutral",
        })
        repairs.append("inserted recap anchor")

    character_lines={
        "beka":"So what should a farmer do first?",
        "mama_soil":"Please cover me before the next storm, my friend.",
        "professor_worm":"Exactly, and that small action protects fertile topsoil.",
        "kuku":"So the rain was the matatu driver all along? I demand a fare refund!",
    }
    recap_index=next((i for i,row in enumerate(rows) if isinstance(row,dict) and row.get("visual")=="recap"),len(rows))
    for speaker in SPEAKERS:
        count=sum(1 for row in rows if isinstance(row,dict) and row.get("speaker")==speaker)
        if count<2:
            insert_beat(rows,recap_index,{
                "id":f"character_balance_{speaker}",
                "speaker":speaker,
                "text":character_lines[speaker],
                "visual":"farm",
                "emotion":"neutral",
            })
            recap_index+=1
            repairs.append(f"added character-balance line for {speaker}")
    return data,repairs


def validate(data):
    errors=[]
    beats=data.get("beats")
    if not isinstance(beats,list) or not 10<=len(beats)<=24:
        errors.append("beats must be a list of 10-24 rows")
        beats=beats if isinstance(beats,list) else []
    counts={name:0 for name in SPEAKERS}
    ids=set()
    combined=[]
    visual_positions={}
    for i,row in enumerate(beats,1):
        if not isinstance(row,dict):
            errors.append(f"beat {i} is not an object"); continue
        bid=str(row.get("id",""))
        speaker=str(row.get("speaker",""))
        text=str(row.get("text","")).strip()
        visual=str(row.get("visual",""))
        emotion=str(row.get("emotion","neutral"))
        if not bid or bid in ids: errors.append(f"beat {i} missing/duplicate id")
        ids.add(bid)
        if speaker not in SPEAKERS: errors.append(f"beat {i} bad speaker {speaker}")
        else: counts[speaker]+=1
        if visual not in VISUALS: errors.append(f"beat {i} bad visual {visual}")
        else: visual_positions.setdefault(visual,i)
        if emotion not in {"neutral","shocked"}: errors.append(f"beat {i} bad emotion {emotion}")
        if not 4<=len(text.split())<=42: errors.append(f"beat {i} text length invalid")
        combined.append(text.lower())
    for speaker,count in counts.items():
        if count<2: errors.append(f"{speaker} speaks fewer than twice")
    corpus=" ".join(combined)
    for term in REQUIRED_TERMS:
        if not term_present(corpus,term): errors.append(f"missing curriculum term {term}")
    definition_text=" ".join(str(row.get("text","")).lower() for row in beats if isinstance(row,dict) and row.get("visual")=="definition")
    if "removal" not in definition_text or "transportation" not in definition_text:
        errors.append("definition beat must include removal and transportation")
    order=["definition","runoff","wind","types","effects","control","recap"]
    positions=[visual_positions.get(v,999) for v in order]
    if positions != sorted(positions):
        errors.append("learning arc visuals are out of order")
    return errors

def generate(model, tokenizer, prompt, temperature):
    messages=[
        {"role":"system","content":"You write tightly structured valid JSON for educational video production. You obey schema constraints exactly and never invent unsafe facts."},
        {"role":"user","content":prompt},
    ]
    model_input=tokenizer.apply_chat_template(messages,add_generation_prompt=True,return_tensors="pt",return_dict=True).to(model.device)
    generated=model.generate(**model_input,max_new_tokens=2600,do_sample=True,temperature=temperature,top_p=0.9)
    return tokenizer.decode(generated[0][model_input["input_ids"].shape[-1]:],skip_special_tokens=True)


def main():
    tokenizer=AutoTokenizer.from_pretrained(MODEL_ID)
    print(json.dumps({"torch_cuda_available":torch.cuda.is_available(),"cuda_device_count":torch.cuda.device_count(),"cuda_device_names":[torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())] if torch.cuda.is_available() else []}))
    model=AutoModelForCausalLM.from_pretrained(
        MODEL_ID,
        torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
        device_map="auto" if torch.cuda.is_available() else None,
    )
    attempts=[]
    feedback=""
    best_data=None
    best_errors=["no generation attempted"]
    best_repairs=[]
    for attempt in range(1,MAX_ATTEMPTS+1):
        temperature=0.75 if attempt==1 else 0.45
        raw=generate(model,tokenizer,build_prompt(feedback),temperature)
        (OUT/f"raw-model-output-attempt-{attempt}.txt").write_text(raw,encoding="utf-8")
        try:
            data=normalize(extract_json(raw))
            data,repairs=curriculum_repair(data)
            errors=validate(data)
        except Exception as exc:
            data={"title":"unparseable generation","beats":[]}
            errors=[f"json extraction failed: {exc}"]
        attempts.append({"attempt":attempt,"errors":errors,"curriculum_repairs":repairs})
        if not errors:
            best_data=data
            best_errors=[]
            best_repairs=repairs
            break
        best_data=data
        best_errors=errors
        best_repairs=repairs
        feedback="\n".join(f"- {error}" for error in errors)

    valid=not best_errors
    manifest={
        "model":MODEL_ID,
        "topic":TOPIC,
        "generated_at":datetime.now(timezone.utc).isoformat(),
        "valid":valid,
        "attempts":attempts,
        "validation_errors":best_errors,
        "curriculum_repairs":best_repairs,
        "requires_human_review":True,
    }
    (OUT/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    (OUT/"episode.json").write_text(json.dumps(best_data,indent=2),encoding="utf-8")
    Path("/kaggle/working/episode.json").write_text(json.dumps(best_data,indent=2),encoding="utf-8")
    Path("/kaggle/working/manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    if not valid:
        raise SystemExit("invalid episode after retries: "+"; ".join(best_errors))
    print(json.dumps({"beats":len(best_data["beats"]),"model":MODEL_ID,"topic":TOPIC,"attempts":len(attempts)},indent=2))


if __name__=="__main__":
    main()
