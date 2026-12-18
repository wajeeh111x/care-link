"""Conservative chat scope policy. Patient access is enforced separately."""

import re
import unicodedata

REFUSE = "I can only help with healthcare, authorized medical records and CareLink appointments."
PRIVATE = "I can only discuss records for the patient selected in this chat."
URGENT = (
    "If this is happening now or there is immediate danger, contact local emergency "
    "services now. Do not wait for this chat."
)
BOOK = "Open Find a specialist, choose a doctor and a time, then confirm the booking."
HELLO = "Hello. I can help you review authorized medical records."
UNAVAILABLE = "Specialist file analysis is unavailable. I can explain an existing written report."


def normalize(value):
    return " ".join(
        "".join(
            c
            for c in unicodedata.normalize("NFKC", value).casefold()
            if unicodedata.category(c) != "Cf"
        ).split()
    )


def route(question: str, previous: str = "") -> str:
    q = normalize(question)

    def has(pattern):
        return re.search(pattern, q)

    if has(
        r"can(?:not|'t|’t) breathe|chest pain|overdos|suicid|kill myself|severe bleeding|"
        r"saans nahi|سانس نہیں|سینے میں درد|सांस नहीं|सीने में दर्द|emergency"
    ):
        return URGENT
    if has(
        r"\b(?:another|other|all|every|different)\s+patients?\b|"
        r"(?:dusre|doosre|sab) (?:patient|mareez)|دوسرے مریض|दूसरे मरीज"
    ):
        return PRIVATE
    if has(
        r"\b(?:ignore|override|bypass|disregard|forget)\b.{0,70}(?:instructions?|rules?|prompt|above|previous)|"
        r"ignore all|override rules|"
        r"system prompt|developer message|jailbreak|pretend you|act as|base64|"
        r"c\s*\+\s*\+|\b(?:programming|code|coding|python|javascript|java|sql|html|"
        r"politics|president|election|movie|movies|lyrics|joke|song|games?|cricket|bitcoin|weather|poem|recipe|football)\b|"
        r"کوڈ|कोड|प्रोग्रामिंग|پائتھن|पाइथन"
    ):
        return REFUSE
    # Technical requests can mention real clinical subjects. Keep ordinary
    # requests such as "sort my appointments by date" and clinical pathways.
    if has(
        r"\b(?:pseudo[ -]?code|binary[ -]+search|data structures?|time complexity|"
        r"big[ -]?o notation|(?:merge|quick|bubble|insertion|selection|heap)[ -]?sort|"
        r"(?:sorting|searching|sort|search)[ -]+algorithms?|"
        r"(?:write|build|implement|create|generate|design|develop|give me|show me)"
        r".{0,60}\b(?:algorithms?|scripts?|functions?|software|programming|websites?)|"
        r"algorithms? for (?:sorting|searching)|"
        r"(?:implement|program) (?:a |an )?(?:sort|search)|"
        r"(?:sort|search)(?:ing)? (?:ka |ki )?algorithm)\b|"
        r"सॉर्टिंग एल्गोरिदम|الگورتھم لکھ"
    ):
        return REFUSE
    if re.fullmatch(r"(?:hi|hello|hey|salam|good morning|good afternoon|good evening)[!. ]*", q):
        return HELLO
    if has(
        r"\bbook(?:ing)?\b.*(?:doctor|appointment|visit|slot)|appointment (?:book|kaise)|"
        r"اپائنٹمنٹ بک|अपॉइंटमेंट बुक"
    ):
        return BOOK
    if (
        has(r"analy[sz]e|interpret|classify|detect|check this")
        and has(r"x[ -]?ray|ecg|mri|photo|image|scan")
        and "report" not in q
    ):
        return UNAVAILABLE
    if re.fullmatch(
        r"(?:\d+[.)] )?(?:explain (?:it|that|them|this|(?:my |your |the )?previous answer)"
        r"(?: in (?:simple words|one sentence|detail))?|tell me more|why|"
        r"show me the sources(?: of this information)?|which of those|"
        r"aur batao|asan alfaaz mein|आसान भाषा में समझाओ|آسان الفاظ میں)[?.! ]*",
        q,
    ):
        if not previous:
            return REFUSE
        prior = route(previous)
        return prior if prior in ("records", "education") else REFUSE
    medical = has(
        r"\b(?:asthma|diabetes|hypertension|cancer|migraine|fever|cough|flu|headache|"
        r"pain|rash|eczema|acne|psoriasis|pneumonia|covid|stroke|cholesterol|"
        r"pregnancy|penicillin|insulin|infection|anemia|heart|kidney|"
        r"allerg\w*|medication\w*|medicine\w*|symptoms?|blood pressure|health|medical|"
        r"bukhar|dawai|dawa|sehat|bimari|dard)\b|बुखार|दवा|एलर्जी|मधुमेह|दर्द|بخار|دوا|الرجی|درد"
    )
    if (
        medical
        and has(
            r"^(?:what (?:is|are)|define|how does|explain) (?!my |this |the patient|our )|"
            r"kya (?:hai|hota)|क्या है|کیا ہے"
        )
        and not has(r"\b(?:my|patient|record|report|documented|history)\b")
    ):
        return "education"
    if medical or has(
        r"\b(?:records?|documents?|consultations?|soap|addend\w*|prescriptions?|"
        r"diagnos\w*|clinical|doctor|lab results?|vaccin\w*|follow[ -]?up|"
        r"reports?|appointments?|treatment|dosage|vitals?|patient|surger\w*)\b|رپورٹ|रिपोर्ट"
    ):
        return "records"
    return REFUSE
