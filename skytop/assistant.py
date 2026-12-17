"""Bounded voice intents. Provider output is display/speech data only."""
from dataclasses import dataclass
import json
import re
import urllib.request
from . import model

PROFILE = "Skytop.Local.PreferredName.v1"
APPS = {"क्रोम":"chrome", "गूगल क्रोम":"google chrome", "यूट्यूब":"youtube",
        "यू ट्यूब":"youtube", "गूगल":"google", "नोटपैड":"notepad", "नोट पैड":"notepad",
        "कैलकुलेटर":"calculator", "पेंट":"paint", "फाइल एक्सप्लोरर":"file explorer",
        "जीमेल":"gmail", "डाउनलोड्स":"downloads"}
WATCH = {"notepad":"Notepad", "paint":"Paint", "calculator":"Calculator",
         "chrome":"Chrome", "edge":"Edge", "file explorer":"File Explorer",
         "word":"Word", "excel":"Excel", "powerpoint":"PowerPoint"}
LAUNCH = set(WATCH) | {"youtube","google","gmail","downloads","documents","pictures"}


@dataclass(frozen=True)
class Request:
    kind: str
    value: str


def normalize(text):
    words = " ".join(text.casefold().strip(" .,!?।").split())
    words = re.sub(r"^(?:(?:hey |हे )?(?:jarvis|जार्विस|skytop)[, ]+)?(?:please |कृपया )?", "", words)
    fixed = {"समय क्या है":"what time is it", "कितने बजे हैं":"what time is it",
             "time kya hai":"what time is it", "kitne baje hain":"what time is it",
             "आज कौन सा दिन है":"what day is it", "मेरा नाम क्या है":"what is my name",
             "mera naam kya hai":"what is my name", "सुनना बंद करो":"stop listening",
             "वॉइस बंद करो":"stop listening", "रद्द करो":"cancel","स्टडी मोड शुरू करो":"start study mode",
             "कन्फर्म रूटीन":"confirm routine","कंफर्म रूटीन":"confirm routine"}
    if words in fixed:
        return fixed[words]
    m = re.fullmatch(r"(?:(क्रोम|chrome) (?:में|mein|me) )?(.+?) (?:खोलो|खोल दो|ओपन करो|kholo|khol do|open karo)", words)
    if m:
        app = APPS.get(m[2], m[2])
        if app in LAUNCH | {"google chrome"}:
            return "open "+app+(" in chrome" if m[1] else "")
    return words


def intent(words):
    if words == "forget study mode":
        return Request("forget_study","")
    if words.startswith(("save study mode ","save study mode,")):
        plan = words[16:].lstrip(", ")
        if not plan.startswith("open "):
            plan = "open "+plan
        if routine(plan):
            return Request("save_study",plan)
    if words in ("what's my name","what is my name"):
        return Request("recall","")
    if words in ("forget my name","मेरा नाम भूल जाओ"):
        return Request("forget","")
    name = re.fullmatch(r"(?:remember my name is|call me|मेरा नाम है|mera naam hai) (.{1,40})", words)
    if name and re.fullmatch(r"[a-z\u0900-\u097f '-]+", name[1]):
        return Request("save", name[1].title())
    if words.startswith("watch ") and words[6:] in WATCH:
        return Request("watch", WATCH[words[6:]])
    question = re.fullmatch(r"(?:ask ai|ask a i|एआई से पूछो) (.{2,200})",words)
    if question:
        return Request("ask", question[1])
    return None


def routine(words):
    parts = re.split(r",? (?:and then|then|and) ",words)
    if not 2 <= len(parts) <= 3:
        return None
    names = [p.removeprefix("open ") for p in parts]
    if not parts[0].startswith("open ") or len(set(names)) != len(names) or not set(names) <= LAUNCH:
        return None
    return tuple("open "+n for n in names)


def memory(kind, value="", vault=None):
    if vault is None:
        import win32cred as vault
    t = vault.CRED_TYPE_GENERIC
    if kind == "save":
        if not re.fullmatch(r"[a-zA-Z\u0900-\u097f '-]{1,40}", value):
            raise ValueError()
        vault.CredWrite({"Type":t,"TargetName":PROFILE,"UserName":"Skytop",
                         "CredentialBlob":value.encode("utf-16-le"),
                         "Persist":vault.CRED_PERSIST_LOCAL_MACHINE},0)
        return "I'll remember your name on this PC."
    try:
        if kind == "forget":
            vault.CredDelete(PROFILE,t,0)
            return "I've forgotten your name."
        if kind != "recall":
            raise ValueError()
        blob = vault.CredRead(PROFILE,t,0)["CredentialBlob"]
        return "Your name is " + (blob if isinstance(blob,str) else blob.decode("utf-16-le")) + "."
    except Exception as exc:
        if getattr(exc,"winerror",None) == 1168:
            return "I don't have a name saved."
        raise


def answer(config, question, stopped):
    base, selected, key, native = config
    url = model.endpoint_url(base)
    if native:
        url = base.rstrip("/")+"/api/chat"
    body = {"model":selected, "stream":False, "messages":[
        {"role":"system","content":"Answer in two brief natural spoken sentences in the user's language. You cannot take actions. No markup."},
        {"role":"user","content":question}]}
    headers = {"Content-Type":"application/json"}
    if key:
        headers["Authorization"] = "Bearer "+key
    request = urllib.request.Request(url,json.dumps(body).encode(),headers)
    if stopped():
        raise InterruptedError()
    with urllib.request.build_opener(model.NoRedirect()).open(request,timeout=15) as response:
        data = json.loads(response.read(131072))
    text = (data if native else data["choices"][0])["message"]["content"]
    if not isinstance(text,str) or not text.strip():
        raise ValueError()
    return " ".join(text.split())[:500]


STUDY = "Skytop.Local.StudyApps.v1"


def study(kind, value="", vault=None):
    """Persist labels only. Resolve again against the current catalog on every use."""
    if vault is None:
        import win32cred as vault
    t = vault.CRED_TYPE_GENERIC
    if kind == "save_study":
        if not routine(value):
            raise ValueError()
        vault.CredWrite({"Type":t,"TargetName":STUDY,"UserName":"Skytop",
                         "CredentialBlob":value.encode("utf-16-le"),
                         "Persist":vault.CRED_PERSIST_LOCAL_MACHINE},0)
        return "Study mode saved. Say start study mode when you're ready."
    try:
        if kind == "forget_study":
            vault.CredDelete(STUDY,t,0)
            return "Study mode deleted."
        if kind != "start":
            raise ValueError()
        raw = vault.CredRead(STUDY,t,0)["CredentialBlob"]
        return routine(raw if isinstance(raw,str) else raw.decode("utf-16-le"))
    except Exception as exc:
        if getattr(exc,"winerror",None) == 1168:
            return None if kind=="start" else "No study mode saved."
        raise
