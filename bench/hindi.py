"""The same papers as a Hindi office prints them: labels, names and places in Devanagari, figures in Latin digits.

These pages are a test outside the limits. Patram 1.5 is made for "English and code-mixed pages", and Jirah's bar is tuned on papers in English.
"""

import re

import india_forms as F
from jirah.match import from_words

KINDS = (
    "electricity_bill",
    "marksheet",
    "income_certificate",
    "passbook",
    "land_record",
    "crop_insurance",
    "ration_card",
)
CONDITIONS = ("clean", "phone", "photocopy", "folded")

NAMES = dict(
    zip(
        [*F.FIRST, *F.LAST, *F.VILLAGE, *F.BLOCK, *F.DISTRICT, *F.MONTHS],
        "अंजलि बिक्रम चंदना देबाशीष फरीदा गोपाल हरप्रीत इशिता ज्योत्सना किरण लक्ष्मी मनोज नफीसा ओंकार पल्लवी राकेश सुनीता तपन उषा विकास "
        "यामिनी जुबैर मीनाक्षी प्रकाश रेखा संतोष तंगम रुक्मिणी "
        "बेहरा चकमा दास एक्का फर्नांडिस गौड़ा हेम्ब्रम अय्यर जमातिया कुलकर्णी लेप्चा महतो नायक उरांव पटेल रियांग साहू त्रिपाठी उस्मानी वर्मा "
        "यादव भुइयां पिल्लई राठौड़ सैकिया मुंडा कौर शेख "
        "कमलपुर बड़ा_पोखरी देवगांव सोनापुर राजनगर मेलाघर चंद्रपुर नुआगांव पलासबाड़ी हरिपुर अंबागड़ा मधुपुर "
        "उत्तर_नंदीपुर जिरानिया_रोड बालीझार केंदुपाड़ा रतनपुर सूर्यमणि तेलियामुड़ा_पश्चिम मोहनपुर_पूर्व "
        "नंदीपुर सूर्यनगर माधवगढ़ चंद्रकोना_उत्तर देवीपुर "
        "जनवरी फरवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split(),
        strict=True,
    )
)
PRINT = {
    # electricity bill
    "Nandipur Vidyut Vitaran Limited": "नंदीपुर विद्युत वितरण लिमिटेड",
    "Regd. office: Shakti Bhavan": "पंजीकृत कार्यालय: शक्ति भवन",
    "Helpline": "हेल्पलाइन",
    "ELECTRICITY BILL": "विद्युत देयक",
    "Consumer details / उपभोक्ता विवरण": "उपभोक्ता विवरण",
    "Name / नाम": "नाम",
    "Consumer No.": "उपभोक्ता संख्या",
    "Address": "पता",
    "Tariff": "टैरिफ",
    "DOMESTIC LT-1": "घरेलू LT-1",
    "Meter No.": "मीटर संख्या",
    "Reading / रीडिंग": "रीडिंग",
    "Bill date": "बिल की तिथि",
    "Previous reading": "पिछली रीडिंग",
    "Present reading": "वर्तमान रीडिंग",
    "Units consumed": "खपत यूनिट",
    "Charges": "प्रभार",
    "Amount (Rs.)": "राशि (रु.)",
    "Energy charges": "ऊर्जा प्रभार",
    "units x Rs.": "यूनिट x रु.",
    "Fixed charges": "नियत प्रभार",
    "Electricity duty": "विद्युत शुल्क",
    "Arrears": "बकाया",
    "Last payment received": "पिछला भुगतान",
    "Amount payable by due date": "नियत तिथि तक देय राशि",
    "Due date / अंतिम तिथि": "अंतिम तिथि",
    "Amount after due date": "नियत तिथि के बाद देय राशि",
    "Amount in words: Rupees": "शब्दों में: रुपये",
    "Only": "मात्र",
    # marksheet
    "Suryoday Board of Senior Secondary Education": "सूर्योदय उच्चतर माध्यमिक शिक्षा बोर्ड",
    "STATEMENT OF MARKS": "अंक पत्र",
    "Senior Secondary Examination (Class XII)": "उच्चतर माध्यमिक परीक्षा (कक्षा XII)",
    "Name of candidate": "परीक्षार्थी का नाम",
    "Roll No.": "अनुक्रमांक",
    "Father's name": "पिता का नाम",
    "Date of birth": "जन्म तिथि",
    "School": "विद्यालय",
    "Vidyapith": "विद्यापीठ",
    "Code": "कोड",
    "Subject": "विषय",
    "Full marks": "पूर्णांक",
    "Pass marks": "उत्तीर्णांक",
    "Marks obtained": "प्राप्तांक",
    "In words": "शब्दों में",
    "English": "अंग्रेजी",
    "Mathematics": "गणित",
    "Physics": "भौतिक विज्ञान",
    "Chemistry": "रसायन विज्ञान",
    "Biology": "जीव विज्ञान",
    "Computer Science": "कंप्यूटर विज्ञान",
    "Economics": "अर्थशास्त्र",
    "History": "इतिहास",
    "GRAND TOTAL": "कुल योग",
    "Result:": "परिणाम:",
    "FIRST DIVISION": "प्रथम श्रेणी",
    "SECOND DIVISION": "द्वितीय श्रेणी",
    "Date of issue": "जारी करने की तिथि",
    "Controller of Examinations": "परीक्षा नियंत्रक",
    # income certificate
    "OFFICE OF THE TEHSILDAR": "कार्यालय तहसीलदार",
    "INCOME CERTIFICATE": "राजस्व विभाग",
    "Certificate No.": "प्रमाण पत्र संख्या",
    "This is to certify that Shri / Smt.": "प्रमाणित किया जाता है कि श्री / श्रीमती",
    "son / daughter / wife of": "पुत्र / पुत्री / पत्नी",
    "resident of village": "निवासी ग्राम",
    "Block": "विकास खंड",
    "District": "जिला",
    "has been found on local enquiry to have a total annual family income from all sources of": "की सभी स्रोतों से कुल वार्षिक पारिवारिक आय स्थानीय जांच में इतनी पाई गई",
    "Rupees": "रुपये",
    "This certificate is valid up to": "यह प्रमाण पत्र इस तिथि तक मान्य है:",
    "and is issued on the request of the applicant for a scholarship.": "और आवेदक के अनुरोध पर छात्रवृत्ति हेतु जारी किया गया है।",
    "Tehsildar": "तहसीलदार",
    # passbook
    "Navgram Gramin Bank": "नवग्राम ग्रामीण बैंक",
    "Savings Bank Pass Book / बचत खाता पासबुक": "बचत खाता पासबुक",
    "Branch": "शाखा",
    "Account No.": "खाता संख्या",
    "CIF No.": "CIF संख्या",
    "Name": "नाम",
    "S/o, D/o, W/o": "पिता / पति का नाम",
    "A/c opened on": "खाता खोलने की तिथि",
    "Loan A/c (closed)": "ऋण खाता (बंद)",
    "Mode": "संचालन",
    "SINGLE": "एकल",
    "Photo": "फोटो",
    "Branch Manager": "शाखा प्रबंधक",
    # land record
    "RECORD OF RIGHTS (KHATIAN)": "अधिकार अभिलेख (खतियान)",
    "Mouza / Village": "मौजा / ग्राम",
    "Khatian No.": "खतियान संख्या",
    "J.L. No.": "जे.एल. संख्या",
    "Name of raiyat": "रैयत का नाम",
    "Father / husband": "पिता / पति",
    "Previous raiyat": "पूर्व रैयत",
    "Land revenue": "भू-लगान",
    "Sl.": "क्रम",
    "Plot No.": "प्लॉट संख्या",
    "Area (hectare)": "रकबा (हेक्टेयर)",
    "Crop": "फसल",
    "Irrigation": "सिंचाई",
    "Paddy": "धान",
    "Mustard": "सरसों",
    "Jute": "जूट",
    "Maize": "मक्का",
    "Fallow": "परती",
    "Sugarcane": "गन्ना",
    "Canal": "नहर",
    "Well": "कुआं",
    "Rain-fed": "वर्षा आधारित",
    "Total area": "कुल रकबा",
    "Certified copy issued on": "प्रमाणित प्रति जारी करने की तिथि",
    "Revenue Inspector": "राजस्व निरीक्षक",
    # crop insurance
    "Krishi Suraksha Yojana": "कृषि सुरक्षा योजना",
    "Crop insurance: farmer's acknowledgement / किसान पावती": "फसल बीमा: किसान पावती",
    "Application No.": "आवेदन संख्या",
    "Date of enrolment": "नामांकन की तिथि",
    "Farmer's name": "किसान का नाम",
    "Village": "ग्राम",
    "Notified crop": "अधिसूचित फसल",
    "Kharif": "खरीफ",
    "Rabi": "रबी",
    "Wheat": "गेहूं",
    "Potato": "आलू",
    "Survey / plot No.": "सर्वे / प्लॉट संख्या",
    "Area insured (hectare)": "बीमित क्षेत्र (हेक्टेयर)",
    "Sum insured": "बीमित राशि",
    "Premium paid by farmer": "किसान द्वारा दिया गया प्रीमियम",
    "Government share of premium": "प्रीमियम में सरकारी अंश",
    "Bank account for claims": "दावे के लिए बैंक खाता",
    "Report crop loss within 72 hours of the event. Keep this slip until the claim is settled.": "फसल हानि की सूचना 72 घंटे के भीतर दें। दावा निपटने तक यह पर्ची सुरक्षित रखें।",
    # ration card
    "FOOD AND CIVIL SUPPLIES DEPARTMENT": "खाद्य एवं नागरिक आपूर्ति विभाग",
    "Household ration card / राशन कार्ड": "पारिवारिक राशन कार्ड",
    "Card No.": "कार्ड संख्या",
    "Category": "श्रेणी",
    "Head of family": "परिवार का मुखिया",
    "Issued on": "जारी करने की तिथि",
    "Fair price shop": "उचित मूल्य की दुकान",
    "Name of member": "सदस्य का नाम",
    "Relation": "संबंध",
    "Age": "आयु",
    "Head": "मुखिया",
    "Wife": "पत्नी",
    "Son": "पुत्र",
    "Daughter": "पुत्री",
    "Mother": "माता",
    "Father": "पिता",
    "Total members": "कुल सदस्य",
    "Rice entitlement (kg per month)": "चावल की मात्रा (किग्रा प्रति माह)",
    "Supply Inspector": "आपूर्ति निरीक्षक",
    # everywhere
    "Rs.": "रु.",
    "Made-up sample for testing. Not a real document.": "परीक्षण के लिए बनाया गया नमूना। वास्तविक दस्तावेज नहीं।",
}
WORDS = {k.lower(): v.replace("_", " ") for k, v in {**NAMES, **PRINT}.items()}
_ANY = re.compile(
    r"(?<![\w.])(" + "|".join(re.escape(k) for k in sorted(WORDS, key=len, reverse=True)) + r")(?!\w)", re.I
)
NUMBERS = (
    "शून्य एक दो तीन चार पांच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस "
    "सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चौवालीस पैंतालीस "
    "छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ "
    "सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी "
    "सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पंचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे"
).split()


def devanagari(text):
    """Every known name, place and printed label in Hindi. All else stays as it is."""
    return _ANY.sub(lambda m: WORDS[m[1].lower()], text)


def words(n):
    """124850 -> एक लाख चौबीस हजार आठ सौ पचास"""
    n = int(n)
    if n < 100:
        return NUMBERS[n]
    size, name = next((s, w) for s, w in ((10**7, "करोड़"), (10**5, "लाख"), (1000, "हजार"), (100, "सौ")) if n >= s)
    return f"{words(n // size)} {name}" + (f" {words(n % size)}" if n % size else "")


class HindiPage(F.Page):
    def f(self, key, ask, value, typ="text", shown=None, cls=""):
        if typ in ("name", "text"):
            value = shown = devanagari(value)
        return super().f(key, ask, value, typ, shown, cls)

    def in_words(self, key, text):
        return super().in_words(key, words(from_words(text)))


def build(kind, seed, hand=False, note=None):
    html, *rest = F.build(kind, seed, hand, note, page=HindiPage)
    style, body = html.split("</style>", 1)
    body = re.sub(r">([^<]+)<", lambda m: ">" + devanagari(m[1]) + "<", body)
    return style + ".sheet, .sheet h1, .sheet p { font-family: 'Nirmala UI', Arial !important }</style>" + body, *rest
