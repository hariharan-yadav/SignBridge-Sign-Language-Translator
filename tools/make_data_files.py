"""Generates data/words.txt and data/translations.json (run once; already included)."""
import json, sys
from pathlib import Path
DATA = Path(__file__).resolve().parent.parent / "data"

T = {  # english: (hindi, marathi)
 "hello": ("नमस्ते", "नमस्कार"), "hi": ("नमस्ते", "नमस्कार"),
 "bye": ("अलविदा", "निरोप"), "goodbye": ("अलविदा", "निरोप"),
 "thank you": ("धन्यवाद", "धन्यवाद"), "thanks": ("धन्यवाद", "धन्यवाद"),
 "please": ("कृपया", "कृपया"), "sorry": ("माफ़ कीजिए", "माफ करा"),
 "yes": ("हाँ", "हो"), "no": ("नहीं", "नाही"), "ok": ("ठीक है", "ठीक आहे"),
 "help": ("मदद", "मदत"), "water": ("पानी", "पाणी"), "food": ("खाना", "जेवण"),
 "eat": ("खाना", "खाणे"), "drink": ("पीना", "पिणे"),
 "good": ("अच्छा", "चांगला"), "bad": ("बुरा", "वाईट"),
 "morning": ("सुबह", "सकाळ"), "afternoon": ("दोपहर", "दुपार"),
 "evening": ("शाम", "संध्याकाळ"), "night": ("रात", "रात्र"),
 "good morning": ("शुभ प्रभात", "शुभ सकाळ"), "good afternoon": ("नमस्कार", "शुभ दुपार"),
 "good night": ("शुभ रात्रि", "शुभ रात्री"),
 "how are you": ("आप कैसे हैं", "तुम्ही कसे आहात"),
 "i am fine": ("मैं ठीक हूँ", "मी ठीक आहे"),
 "what is your name": ("आपका नाम क्या है", "तुमचे नाव काय आहे"),
 "nice to meet you": ("आपसे मिलकर खुशी हुई", "तुम्हाला भेटून आनंद झाला"),
 "my name": ("मेरा नाम", "माझे नाव"), "name": ("नाम", "नाव"),
 "where": ("कहाँ", "कुठे"), "what": ("क्या", "काय"), "who": ("कौन", "कोण"),
 "why": ("क्यों", "का"), "when": ("कब", "केव्हा"), "how": ("कैसे", "कसे"),
 "i": ("मैं", "मी"), "you": ("आप", "तुम्ही"), "we": ("हम", "आम्ही"),
 "they": ("वे", "ते"), "he": ("वह", "तो"), "she": ("वह", "ती"),
 "am": ("हूँ", "आहे"), "is": ("है", "आहे"), "are": ("हैं", "आहेत"),
 "love": ("प्यार", "प्रेम"), "i love you": ("मुझे तुमसे प्यार है", "माझे तुझ्यावर प्रेम आहे"),
 "family": ("परिवार", "कुटुंब"), "mother": ("माँ", "आई"), "father": ("पिता", "वडील"),
 "brother": ("भाई", "भाऊ"), "sister": ("बहन", "बहीण"), "friend": ("दोस्त", "मित्र"),
 "school": ("स्कूल", "शाळा"), "college": ("कॉलेज", "महाविद्यालय"), "home": ("घर", "घर"),
 "work": ("काम", "काम"), "doctor": ("डॉक्टर", "डॉक्टर"), "hospital": ("अस्पताल", "रुग्णालय"),
 "medicine": ("दवाई", "औषध"), "emergency": ("आपातकाल", "आणीबाणी"),
 "police": ("पुलिस", "पोलीस"), "danger": ("खतरा", "धोका"),
 "stop": ("रुको", "थांबा"), "go": ("जाओ", "जा"), "come": ("आओ", "ये"), "wait": ("ठहरो", "थांबा"),
 "sleep": ("सोना", "झोप"), "happy": ("खुश", "आनंदी"), "sad": ("दुखी", "दुःखी"),
 "angry": ("गुस्सा", "रागावलेला"), "hungry": ("भूखा", "भुकेला"), "thirsty": ("प्यासा", "तहानलेला"),
 "pain": ("दर्द", "वेदना"), "toilet": ("शौचालय", "शौचालय"), "money": ("पैसे", "पैसे"),
 "phone": ("फ़ोन", "फोन"), "today": ("आज", "आज"), "tomorrow": ("कल", "उद्या"),
 "yesterday": ("कल", "काल"), "welcome": ("स्वागत है", "स्वागत आहे"),
 "understand": ("समझ", "समजले"), "want": ("चाहिए", "हवे"), "need": ("ज़रूरत", "गरज"),
 "like": ("पसंद", "आवडते"), "more": ("और", "अजून"), "my": ("मेरा", "माझा"),
 "i need help": ("मुझे मदद चाहिए", "मला मदत हवी आहे"),
 "i am hungry": ("मुझे भूख लगी है", "मला भूक लागली आहे"),
 "i am thirsty": ("मुझे प्यास लगी है", "मला तहान लागली आहे"),
 "call ambulance": ("एम्बुलेंस बुलाओ", "रुग्णवाहिका बोलवा"),
 "call doctor": ("डॉक्टर को बुलाओ", "डॉक्टरांना बोलवा"),
 "call police": ("पुलिस को बुलाओ", "पोलिसांना बोलवा"),
 "sos": ("आपातकाल! मुझे मदद चाहिए", "आणीबाणी! मला मदत हवी आहे"),
}
out = {k: {"en": k, "hi": v[0], "mr": v[1]} for k, v in T.items()}
(DATA / "translations.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

extra = """the be to of and a in that have i it for not on with he as you do at this but his by from they we say her she or an will my one all would there their what so up out if about who get which go me when make can like time no just him know take people into year your good some could them see other than then now look only come its over think also back after use two how our work first well way even new want because any these give day most us is are was were am been being had has did does done said made went came got
hello hi bye goodbye thanks thank please sorry yes ok okay help water food eat drink morning afternoon evening night family mother father brother sister friend school college home doctor hospital medicine emergency police danger stop wait sleep happy sad angry hungry thirsty pain toilet money phone today tomorrow yesterday welcome understand need love name fine where why meet nice ambulance call mumbai india sign language hand communication project avishkar team student teacher class exam computer learn study book bus train car road market shop price cost open close left right up down big small hot cold sun rain beautiful please excuse again slowly repeat speak listen write read hear see show tell ask answer question idea problem solution problem together always never sometimes very much many few little more less also here there everything nothing something someone everyone""".split()
seen, words = set(), []
for w in extra + [k for k in T if " " not in k]:
    if w not in seen:
        seen.add(w); words.append(w)
(DATA / "words.txt").write_text("\n".join(words), encoding="utf-8")
print(len(out), "translations,", len(words), "words")
