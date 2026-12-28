"""Made-up Indian papers of the kind a citizen hands over at a service counter.

Every name, number, office and company here is invented. Each template returns the page as HTML in which every
value a clerk would type carries a data-f="field" mark, so the exact answer and its place on the page are known.
"""

import random

FIRST = [
    "Anjali",
    "Bikram",
    "Chandana",
    "Debasish",
    "Farida",
    "Gopal",
    "Harpreet",
    "Ishita",
    "Jyotsna",
    "Kiran",
    "Lakshmi",
    "Manoj",
    "Nafisa",
    "Omkar",
    "Pallavi",
    "Rakesh",
    "Sunita",
    "Tapan",
    "Usha",
    "Vikas",
    "Yamini",
    "Zubair",
    "Meenakshi",
    "Prakash",
    "Rekha",
    "Santosh",
    "Thangam",
    "Rukmini",
]
LAST = [
    "Behera",
    "Chakma",
    "Das",
    "Ekka",
    "Fernandes",
    "Gowda",
    "Hembram",
    "Iyer",
    "Jamatia",
    "Kulkarni",
    "Lepcha",
    "Mahato",
    "Nayak",
    "Oraon",
    "Patel",
    "Reang",
    "Sahoo",
    "Tripathi",
    "Usmani",
    "Verma",
    "Yadav",
    "Bhuyan",
    "Pillai",
    "Rathod",
    "Saikia",
    "Munda",
    "Kaur",
    "Shaikh",
]
VILLAGE = [
    "Kamalpur",
    "Bara Pokhari",
    "Devgaon",
    "Sonapur",
    "Rajnagar",
    "Melaghar",
    "Chandrapur",
    "Nuagaon",
    "Palasbari",
    "Haripur",
    "Ambagada",
    "Madhupur",
]
BLOCK = [
    "Uttar Nandipur",
    "Jirania Road",
    "Balijhar",
    "Kendupada",
    "Ratanpur",
    "Suryamani",
    "Teliamura West",
    "Mohanpur East",
]
DISTRICT = ["Nandipur", "Suryanagar", "Madhavgarh", "Chandrakona North", "Devipur"]
ONES = "Zero One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen Fourteen Fifteen Sixteen Seventeen Eighteen Nineteen".split()
TENS = "x x Twenty Thirty Forty Fifty Sixty Seventy Eighty Ninety".split()
MONTHS = "January February March April May June July August September October November December".split()


def words(n):
    """Whole number in Indian English words: 124850 -> One Lakh Twenty Four Thousand Eight Hundred Fifty."""
    n = int(n)
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])
    for size, name in ((10**7, "Crore"), (10**5, "Lakh"), (1000, "Thousand"), (100, "Hundred")):
        if n >= size:
            return words(n // size) + " " + name + ("" if n % size == 0 else " " + words(n % size))


def inr(x, dec=2):
    """Indian digit grouping: 1248500.5 -> 12,48,500.50"""
    s = f"{abs(x):.{dec}f}"
    whole, _, frac = s.partition(".")
    head, tail = whole[:-3], whole[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ("-" if x < 0 else "") + ",".join(parts + [tail]) + ("." + frac if frac else "")


def gstin(r, state="27"):
    """A GSTIN with a correct check character, built from an invented PAN-shaped middle."""
    cs = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    body = (
        state
        + "".join(r.choice(cs[10:]) for _ in range(5))
        + "".join(r.choice(cs[:10]) for _ in range(4))
        + r.choice(cs[10:])
        + r.choice("123456789")
        + "Z"
    )
    tot = 0
    for i, c in enumerate(body):
        p = cs.index(c) * (1 if i % 2 == 0 else 2)
        tot += p // 36 + p % 36
    return body + cs[(36 - tot % 36) % 36]


class Page:
    """Collects the fields of one page. f() writes a value into the HTML and remembers it as the answer."""

    def __init__(self, kind, r, hand=False):
        self.kind, self.r, self.hand, self.fields, self.absent, self.pairs, self.note = kind, r, hand, {}, [], {}, ""

    def f(self, key, ask, value, typ="text", shown=None, cls=""):
        self.fields[key] = dict(key=key, ask=ask, truth=str(value), type=typ)
        return f'<span data-f="{key}" class="v {cls}">{shown if shown is not None else value}</span>'

    def money(self, key, ask, x, sym="", dec=2):
        return self.f(key, ask, f"{x:.2f}", "money", sym + inr(x, dec))

    def in_words(self, key, text):
        self.pairs[key] = "words"
        return f'<span data-w="{key}" class="v">{text}</span>'

    def missing(self, *asks):
        self.absent += list(asks)

    def name(self):
        return self.r.choice(FIRST) + " " + self.r.choice(LAST)

    def date(self, y0=2024, y1=2026):
        return f"{self.r.randint(1, 28):02d}", self.r.randint(1, 12), self.r.randint(y0, y1)

    def digits(self, n):
        return str(self.r.randint(1, 9)) + "".join(str(self.r.randint(0, 9)) for _ in range(n - 1))


def dmy(d, sep="/"):
    return f"{d[0]}{sep}{d[1]:02d}{sep}{d[2]}"


def iso(d):
    return f"{d[2]}-{d[1]:02d}-{d[0]}"


def long_date(d):
    return f"{int(d[0])} {MONTHS[d[1]-1]} {d[2]}"


def later(d, days=15):
    import datetime as t

    x = t.date(d[2], d[1], int(d[0])) + t.timedelta(days=days)
    return f"{x.day:02d}", x.month, x.year


def electricity_bill(p):
    r = p.r
    prev = r.randint(4000, 48000)
    used = r.randint(62, 940)
    rate = r.choice([5.15, 5.8, 6.25, 6.9])
    en = round(used * rate, 2)
    fx = r.choice([60, 90, 120, 180])
    duty = round(en * 0.05, 2)
    arr = r.choice([0, 0, round(r.uniform(80, 900), 2)])
    tot = round(en + fx + duty + arr)
    late = tot + r.choice([18, 25, 36, 42])
    d = p.date()
    due = later(d, 15)
    bars = "".join(f'<div style="height:{r.randint(18,64)}px"></div>' for _ in range(8))
    p.missing("consumer's mobile number", "transformer number")
    last = r.randint(400, 5200)
    return f"""<div class="sheet bill" style="width:1180px;--c:#0b5d5a"><header><div class="logo">NV</div><div><h1>Nandipur Vidyut Vitaran Limited</h1><p>Regd. office: Shakti Bhavan, {r.choice(DISTRICT)} &nbsp;|&nbsp; Helpline 1912</p></div><div class="r"><b>ELECTRICITY BILL</b><br>बिजली बिल</div></header>
<div class="cols"><section><h3>Consumer details / उपभोक्ता विवरण</h3><table class="kv"><tr><td>Name / नाम</td><td>{p.f('consumer_name','name of the consumer',p.name(),'name')}</td></tr><tr><td>Consumer No.</td><td>{p.f('consumer_no','consumer number',p.digits(11),'id')}</td></tr><tr><td>Address</td><td>{r.choice(VILLAGE)}, {r.choice(BLOCK)}</td></tr><tr><td>Tariff</td><td>DOMESTIC LT-1</td></tr><tr><td>Meter No.</td><td>{p.f('meter_no','meter number','NV'+p.digits(7),'id')}</td></tr></table></section>
<section><h3>Reading / रीडिंग</h3><table class="kv"><tr><td>Bill date</td><td>{p.f('bill_date','bill date',iso(d),'date',dmy(d))}</td></tr><tr><td>Previous reading</td><td>{p.f('prev_reading','previous meter reading',prev,'number')}</td></tr><tr><td>Present reading</td><td>{p.f('present_reading','present meter reading',prev+used,'number')}</td></tr><tr><td>Units consumed</td><td>{p.f('units','units consumed',used,'number')}</td></tr></table></section></div>
<table class="grid"><tr><th>Charges</th><th>Amount (Rs.)</th></tr><tr><td>Energy charges ({used} units x Rs. {rate})</td><td>{inr(en)}</td></tr><tr><td>Fixed charges</td><td>{inr(fx)}</td></tr><tr><td>Electricity duty (5%)</td><td>{inr(duty)}</td></tr><tr><td>Arrears</td><td>{inr(arr)}</td></tr><tr><td>Last payment received</td><td>{inr(last)}</td></tr></table>
<div class="pay"><div><small>Amount payable by due date</small><b>{p.money('amount_payable','amount payable by the due date',tot,'Rs. ')}</b></div><div><small>Due date / अंतिम तिथि</small><b>{p.f('due_date','due date for payment',iso(due),'date',dmy(due))}</b></div><div><small>Amount after due date</small><b>{p.money('amount_late','amount payable after the due date',late,'Rs. ')}</b></div></div>
<p>Amount in words: Rupees {p.in_words('amount_payable', words(tot))} Only</p><div class="bars">{bars}</div>{p.note}</div>"""


def marksheet(p):
    r = p.r
    subs = r.sample(
        ["English", "Mathematics", "Physics", "Chemistry", "Biology", "Computer Science", "Economics", "History"], 5
    )
    ms = [r.randint(38, 98) for _ in subs]
    tot = sum(ms)
    d = p.date(2006, 2008)
    rd = p.date(2025, 2026)
    rows = "".join(
        f"<tr><td>{301+i*4}</td><td>{s}</td><td>100</td><td>33</td><td>{p.f('m_'+s.split()[0].lower(), 'marks obtained in '+s, m, 'number', f'{m:03d}')}</td><td>{p.in_words('m_'+s.split()[0].lower(), words(m))}</td></tr>"
        for i, (s, m) in enumerate(zip(subs, ms))
    )
    p.missing("candidate's blood group", "marks obtained in Sanskrit")
    return f"""<div class="sheet cert" style="width:1180px;--c:#5b1d2e"><div class="frame"><h1>Suryoday Board of Senior Secondary Education</h1><p class="c">Madhavgarh</p><h2>STATEMENT OF MARKS</h2><p class="c">Senior Secondary Examination (Class XII), {rd[2]}</p>
<table class="kv wide"><tr><td>Name of candidate</td><td>{p.f('name','name of the candidate',p.name(),'name')}</td><td>Roll No.</td><td>{p.f('roll','roll number',p.digits(7),'id')}</td></tr><tr><td>Father's name</td><td>{p.f('father',"father's name",p.name(),'name')}</td><td>Date of birth</td><td>{p.f('dob','date of birth',iso(d),'date',dmy(d,'-'))}</td></tr><tr><td>School</td><td colspan="3">{r.choice(VILLAGE)} Vidyapith, {r.choice(DISTRICT)}</td></tr></table>
<table class="grid"><tr><th>Code</th><th>Subject</th><th>Full marks</th><th>Pass marks</th><th>Marks obtained</th><th>In words</th></tr>{rows}<tr class="tot"><td colspan="2">GRAND TOTAL</td><td>500</td><td></td><td>{p.f('total','grand total of marks obtained',tot,'number')}</td><td>{p.in_words('total', words(tot))}</td></tr></table>
<p>Result: <b>{'FIRST DIVISION' if tot >= 300 else 'SECOND DIVISION'}</b> &nbsp;&nbsp; Date of issue: {long_date(rd)}</p><div class="sign"><span class="scrawl">{r.choice(FIRST)}</span><br>Controller of Examinations</div>{p.note}</div></div>"""


def income_certificate(p):
    r = p.r
    inc = r.choice([48000, 60000, 72000, 84000, 96000, 108000, 125000, 144000, 180000, 236000]) + r.choice(
        [0, 0, 500, 1200, 2400]
    )
    d = p.date()
    v = later(d, 365)
    p.missing("applicant's caste", "applicant's PAN")
    return f"""<div class="sheet cert" style="width:1120px;--c:#24407a"><div class="frame"><p class="c">OFFICE OF THE TEHSILDAR, {r.choice(BLOCK).upper()}</p><h2>INCOME CERTIFICATE<br><small>आय प्रमाण पत्र</small></h2><table class="kv wide"><tr><td>Certificate No.</td><td>{p.f('cert_no','certificate number',f'IC/{d[2]}/{p.digits(6)}','id')}</td><td>Date of issue</td><td>{p.f('issue_date','date of issue',iso(d),'date',dmy(d))}</td></tr></table>
<p class="para">This is to certify that Shri / Smt. {p.f('name','name of the person the certificate is for',p.name(),'name')}, son / daughter / wife of {p.f('father',"name of the father or husband",p.name(),'name')}, resident of village {p.f('village','village',r.choice(VILLAGE),'text')}, Block {r.choice(BLOCK)}, District {r.choice(DISTRICT)}, has been found on local enquiry to have a total annual family income from all sources of</p>
<p class="big">{p.money('income','annual family income',inc,'Rs. ',0)}/-</p><p class="para c">(Rupees {p.in_words('income', words(inc))} Only)</p><p class="para">This certificate is valid up to {p.f('valid_till','date until which the certificate is valid',iso(v),'date',dmy(v))} and is issued on the request of the applicant for a scholarship.</p>
<div class="sign"><span class="scrawl">{r.choice(LAST)}</span><br>Tehsildar</div>{p.note}</div></div>"""


def fee_receipt(p):
    r = p.r
    h = [
        ("Tuition fee", r.randrange(18000, 92000, 500)),
        ("Examination fee", r.randrange(900, 3600, 100)),
        ("Library and laboratory", r.randrange(1200, 6400, 100)),
        ("Hostel and mess", r.randrange(15000, 48000, 500)),
    ]
    tot = sum(x for _, x in h)
    d = p.date()
    rows = "".join(
        f"<tr><td>{i+1}</td><td>{n}</td><td>{p.money('h_'+n.split()[0].lower(), n.lower(), x) if i in (0, 3) else inr(x)}</td></tr>"
        for i, (n, x) in enumerate(h)
    )
    p.missing("scholarship amount deducted", "balance fee still due")
    return f"""<div class="sheet" style="width:1000px;--c:#7a3b10;font-family:Georgia"><header><div class="logo">RI</div><div><h1>Rukmini Institute of Technology</h1><p>{r.choice(DISTRICT)} &nbsp;|&nbsp; accounts@rit.example</p></div><div class="r"><b>FEE RECEIPT</b><br>Student copy</div></header>
<table class="kv wide"><tr><td>Receipt No.</td><td>{p.f('receipt_no','receipt number',f'RIT/{d[2]%100}-{d[2]%100+1}/{p.digits(5)}','id')}</td><td>Date</td><td>{p.f('date','receipt date',iso(d),'date',dmy(d,'-'))}</td></tr><tr><td>Received from</td><td>{p.f('student','name of the student',p.name(),'name')}</td><td>Reg. No.</td><td>{p.f('reg','registration number',p.digits(8),'id')}</td></tr><tr><td>Programme</td><td>B.Tech {r.choice(['CSE','ECE','Civil','Mechanical'])}, Semester {r.randint(1,8)}</td><td>Mode</td><td>{r.choice(['UPI','NEFT','Demand draft'])}</td></tr><tr><td>Transaction ref.</td><td colspan="3">{p.f('txn','transaction reference number','T'+p.digits(12),'id')}</td></tr></table>
<table class="grid"><tr><th>Sl.</th><th>Particulars</th><th>Amount (Rs.)</th></tr>{rows}<tr class="tot"><td></td><td>TOTAL RECEIVED</td><td>{p.money('total','total amount received',tot)}</td></tr></table><p>Rupees {p.in_words('total', words(tot))} Only</p><div class="sign"><span class="scrawl">{r.choice(FIRST)}</span><br>Cashier</div>{p.note}</div>"""


def gst_invoice(p):
    r = p.r
    items = r.sample(
        [
            ("LED bulb 9W", "8539", 95),
            ("Ceiling fan 1200mm", "8414", 1650),
            ("PVC wire 90m coil", "8544", 1290),
            ("Water pump 0.5HP", "8413", 3150),
            ("Switch board 6M", "8536", 340),
            ("Extension box", "8536", 425),
            ("Table fan", "8414", 1180),
            ("Tube light 20W", "9405", 260),
        ],
        4,
    )
    q = [r.randint(1, 9) for _ in items]
    am = [n * i[2] for n, i in zip(q, items)]
    tax = sum(am)
    g = round(tax * 0.09, 2)
    raw = tax + 2 * g
    tot = round(raw)
    d = p.date()
    rows = "".join(
        f"<tr><td>{k+1}</td><td>{i[0]}</td><td>{i[1]}</td><td>{n}</td><td>{inr(i[2])}</td><td>{inr(a)}</td></tr>"
        for k, (n, i, a) in enumerate(zip(q, items, am))
    )
    p.missing("e-way bill number", "purchase order number")
    return f"""<div class="sheet" style="width:1120px;--c:#1f2937;font-family:Arial"><h2 class="c" style="margin:0">TAX INVOICE</h2><div class="cols box"><section><h1 style="font-size:30px">{r.choice(['Shree Balaji','Maa Tarini','New Bharat','Annapurna'])} Electricals</h1><p>Station Road, {r.choice(VILLAGE)}<br>GSTIN: {p.f('gstin','GSTIN of the seller',gstin(r),'id')}</p></section><section><table class="kv"><tr><td>Invoice No.</td><td>{p.f('invoice_no','invoice number',f'{r.choice("ABK")}{p.digits(5)}','id')}</td></tr><tr><td>Invoice date</td><td>{p.f('date','invoice date',iso(d),'date',dmy(d))}</td></tr><tr><td>Bill to</td><td>{p.f('buyer','name of the buyer',p.name(),'name')}</td></tr></table></section></div>
<table class="grid"><tr><th>#</th><th>Description</th><th>HSN</th><th>Qty</th><th>Rate</th><th>Amount</th></tr>{rows}<tr><td colspan="5" class="ra">Taxable value</td><td>{p.money('taxable','taxable value',tax)}</td></tr><tr><td colspan="5" class="ra">CGST @ 9%</td><td>{p.money('cgst','CGST amount',g)}</td></tr><tr><td colspan="5" class="ra">SGST @ 9%</td><td>{inr(g)}</td></tr><tr><td colspan="5" class="ra">Round off</td><td>{tot-raw:+.2f}</td></tr><tr class="tot"><td colspan="5" class="ra">GRAND TOTAL</td><td>{p.money('total','grand total of the invoice',tot)}</td></tr></table>
<p>Amount in words: Rupees {p.in_words('total', words(tot))} Only</p><p class="tiny">Goods once sold will not be taken back. Subject to {r.choice(DISTRICT)} jurisdiction.</p><div class="sign"><span class="scrawl">{r.choice(LAST)}</span><br>Authorised signatory</div>{p.note}</div>"""


def hospital_bill(p):
    r = p.r
    days = r.randint(2, 9)
    rate = r.choice([1200, 1800, 2400])
    h = [
        ("Room charges ({} days x {})".format(days, rate), days * rate),
        ("Consultation and visits", r.randrange(1500, 9000, 250)),
        ("Investigations", r.randrange(1800, 14000, 50)),
        ("Pharmacy", round(r.uniform(2200, 19000), 2)),
        ("Procedure charges", r.randrange(4000, 42000, 500)),
    ]
    gross = round(sum(x for _, x in h), 2)
    disc = r.choice([0, 500, 1000, 1500])
    adv = r.choice([5000, 10000, 15000])
    net = round(gross - disc - adv, 2)
    a = p.date()
    dd = later(a, days)
    rows = "".join(f"<tr><td>{n}</td><td>{inr(x)}</td></tr>" for n, x in h)
    p.missing("insurance policy number", "patient's blood group")
    return f"""<div class="sheet" style="width:1080px;--c:#0f4c81;font-family:Verdana;font-size:19px"><header><div class="logo">+</div><div><h1>Sanjeevani Mission Hospital</h1><p>{r.choice(DISTRICT)} &nbsp;|&nbsp; Reg. No. SMH-{p.digits(4)}</p></div><div class="r"><b>FINAL BILL</b><br>In-patient</div></header>
<table class="kv wide"><tr><td>Patient name</td><td>{p.f('patient','name of the patient',p.name(),'name')}</td><td>UHID</td><td>{p.f('uhid','UHID','SM'+p.digits(8),'id')}</td></tr><tr><td>Bill No.</td><td>{p.f('bill_no','bill number',f'IP{p.digits(6)}','id')}</td><td>Consultant</td><td>Dr. {p.name()}</td></tr><tr><td>Admitted on</td><td>{p.f('admitted','date of admission',iso(a),'date',dmy(a,'-'))}</td><td>Discharged on</td><td>{p.f('discharged','date of discharge',iso(dd),'date',dmy(dd,'-'))}</td></tr></table>
<table class="grid"><tr><th>Particulars</th><th>Amount (Rs.)</th></tr>{rows}<tr class="tot"><td>Gross amount</td><td>{p.money('gross','gross amount',gross)}</td></tr><tr><td>Less: discount</td><td>{inr(disc)}</td></tr><tr><td>Less: advance paid</td><td>{p.money('advance','advance paid',adv)}</td></tr><tr class="tot"><td>Net payable</td><td>{p.money('net','net amount payable',net)}</td></tr></table>
<div class="sign"><span class="scrawl">{r.choice(FIRST)}</span><br>Billing desk</div>{p.note}</div>"""


def passbook(p):
    r = p.r
    d = p.date(2012, 2024)
    p.missing("account holder's PAN", "name of the nominee")
    return f"""<div class="sheet" style="width:1180px;--c:#8a1538;font-family:'Courier New';font-size:23px"><header><div class="logo">NG</div><div><h1 style="font-family:Arial">Navgram Gramin Bank</h1><p style="font-family:Arial">Savings Bank Pass Book / बचत खाता पासबुक</p></div></header>
<table class="kv wide"><tr><td>Branch</td><td>{r.choice(VILLAGE).upper()}</td><td>IFSC</td><td>{p.f('ifsc','IFSC code',f'NVGB0{p.digits(6)}','id')}</td></tr><tr><td>Account No.</td><td>{p.f('account','savings account number',p.digits(14),'id')}</td><td>CIF No.</td><td>{p.f('cif','CIF number',p.digits(11),'id')}</td></tr><tr><td>Name</td><td colspan="3">{p.f('holder','name of the account holder',p.name().upper(),'name')}</td></tr><tr><td>S/o, D/o, W/o</td><td colspan="3">{p.f('relation','name of the father or husband',p.name().upper(),'name')}</td></tr><tr><td>Address</td><td colspan="3">{r.choice(VILLAGE).upper()}, {r.choice(BLOCK).upper()}, {r.choice(DISTRICT).upper()} - {p.f('pin','PIN code',p.digits(6),'id')}</td></tr><tr><td>A/c opened on</td><td>{p.f('opened','date the account was opened',iso(d),'date',dmy(d))}</td><td>MICR</td><td>{p.digits(9)}</td></tr><tr><td>Loan A/c (closed)</td><td>{p.digits(14)}</td><td>Mode</td><td>SINGLE</td></tr></table>
<div class="photo">Photo</div><div class="sign"><span class="scrawl">{r.choice(LAST)}</span><br>Branch Manager</div>{p.note}</div>"""


def land_record(p):
    r = p.r
    n = 4
    pl = [r.randint(100, 1900) for _ in range(n)]
    ar = [round(r.uniform(0.05, 1.9), 3) for _ in range(n)]
    crops = [r.choice(["Paddy", "Mustard", "Jute", "Maize", "Fallow", "Sugarcane"]) for _ in range(n)]
    rows = "".join(
        f"<tr><td>{i+1}</td><td>{pl[i]}/{r.randint(1,4)}</td><td>{ar[i]:.3f}</td><td>{crops[i]}</td><td>{r.choice(['Canal','Well','Rain-fed'])}</td></tr>"
        for i in range(n)
    )
    d = p.date()
    p.missing("mutation case number", "amount of loan on the land")
    return f"""<div class="sheet" style="width:1180px;--c:#3f5a1c;font-family:'Times New Roman';font-size:23px"><h2 class="c">RECORD OF RIGHTS (KHATIAN)<br><small>भूमि अभिलेख</small></h2><table class="kv wide"><tr><td>District</td><td>{p.f('district','district',r.choice(DISTRICT),'text')}</td><td>Mouza / Village</td><td>{p.f('village','village (mouza)',r.choice(VILLAGE),'text')}</td></tr><tr><td>Khatian No.</td><td>{p.f('khatian','khatian number',p.digits(4),'id')}</td><td>J.L. No.</td><td>{r.randint(11,199)}</td></tr><tr><td>Name of raiyat</td><td>{p.f('owner','name of the raiyat (land owner)',p.name(),'name')}</td><td>Father / husband</td><td>{p.f('father',"name of the owner's father or husband",p.name(),'name')}</td></tr><tr><td>Previous raiyat</td><td>{p.name()}</td><td>Land revenue</td><td>{p.money('revenue','yearly land revenue',r.randint(12,240),'Rs. ')}</td></tr></table>
<table class="grid"><tr><th>Sl.</th><th>Plot No.</th><th>Area (hectare)</th><th>Crop</th><th>Irrigation</th></tr>{rows}<tr class="tot"><td></td><td>Total area</td><td>{p.f('area','total area in hectares',f'{sum(ar):.3f}','number')}</td><td></td><td></td></tr></table><p>Certified copy issued on {p.f('issued','date the certified copy was issued',iso(d),'date',dmy(d,'.'))}</p><div class="sign"><span class="scrawl">{r.choice(FIRST)}</span><br>Revenue Inspector</div>{p.note}</div>"""


def crop_insurance(p):
    r = p.r
    area = round(r.uniform(0.4, 3.8), 2)
    per = r.choice([42000, 56000, 64500, 78000])
    s = round(area * per)
    prem = round(s * r.choice([0.015, 0.02]), 2)
    d = p.date(2024, 2026)
    crop = r.choice(["Paddy (Kharif)", "Wheat (Rabi)", "Mustard (Rabi)", "Maize (Kharif)", "Potato (Rabi)"])
    p.missing("claim amount paid", "farmer's date of birth")
    return f"""<div class="sheet" style="width:1080px;--c:#14632b;font-family:Tahoma;font-size:21px"><header><div class="logo">KS</div><div><h1>Krishi Suraksha Yojana</h1><p>Crop insurance: farmer's acknowledgement / किसान पावती</p></div></header><table class="kv wide big2"><tr><td>Application No.</td><td>{p.f('app_no','application number',f'KS{d[2]%100}{p.digits(10)}','id')}</td></tr><tr><td>Date of enrolment</td><td>{p.f('date','date of enrolment',iso(d),'date',dmy(d))}</td></tr><tr><td>Farmer's name</td><td>{p.f('farmer','name of the farmer',p.name(),'name')}</td></tr><tr><td>Village</td><td>{p.f('village','village',r.choice(VILLAGE),'text')}</td></tr><tr><td>Notified crop</td><td>{p.f('crop','crop that is insured',crop,'text')}</td></tr><tr><td>Survey / plot No.</td><td>{r.randint(100,1900)}/{r.randint(1,9)}</td></tr><tr><td>Area insured (hectare)</td><td>{p.f('area','area insured in hectares',f'{area:.2f}','number')}</td></tr><tr><td>Sum insured</td><td>{p.money('sum','sum insured',s,'Rs. ')}</td></tr><tr><td>Premium paid by farmer</td><td>{p.money('premium','premium paid by the farmer',prem,'Rs. ')}</td></tr><tr><td>Government share of premium</td><td>Rs. {inr(round(s*.08,2))}</td></tr><tr><td>Bank account for claims</td><td>{p.f('account','bank account number for claims',p.digits(13),'id')}</td></tr></table>
<p class="tiny">Report crop loss within 72 hours of the event. Keep this slip until the claim is settled.</p>{p.note}</div>"""


def ration_card(p):
    r = p.r
    head = p.name()
    sur = head.split()[-1]
    age = r.randint(38, 58)
    d = p.date(2015, 2025)
    kin = [("Wife", age - r.randint(1, 6))] + r.sample(
        [
            ("Son", age - r.randint(22, 30)),
            ("Daughter", age - r.randint(22, 31)),
            ("Son", age - r.randint(24, 33)),
            ("Mother", age + r.randint(19, 26)),
            ("Father", age + r.randint(22, 30)),
        ],
        r.randint(1, 4),
    )
    fam = len(kin) + 1
    people = [(head, "Head", age)] + [
        (n + " " + sur, rel, a) for n, (rel, a) in zip(r.sample([x for x in FIRST if x not in head], len(kin)), kin)
    ]
    rows = "".join(
        f"<tr><td>{i+1}</td><td>{n}</td><td>{rel}</td><td>{a}</td></tr>" for i, (n, rel, a) in enumerate(people)
    )
    p.missing("gas connection number", "bank account number")
    return f"""<div class="sheet" style="width:1080px;--c:#a34a00;font-family:Calibri;font-size:24px"><h2 class="c">FOOD AND CIVIL SUPPLIES DEPARTMENT<br><small>Household ration card / राशन कार्ड</small></h2><table class="kv wide"><tr><td>Card No.</td><td>{p.f('card','ration card number',f'NP{p.digits(10)}','id')}</td><td>Category</td><td>{p.f('category','card category',r.choice(['PHH','AAY','APL']),'text')}</td></tr><tr><td>Head of family</td><td>{p.f('head','name of the head of the family',head,'name')}</td><td>Issued on</td><td>{p.f('issued','date of issue',iso(d),'date',dmy(d))}</td></tr><tr><td>Address</td><td>{r.choice(VILLAGE)}, {r.choice(BLOCK)}</td><td>Fair price shop</td><td>{p.f('fps','fair price shop number',p.digits(7),'id')}</td></tr></table>
<table class="grid"><tr><th>Sl.</th><th>Name of member</th><th>Relation</th><th>Age</th></tr>{rows}<tr class="tot"><td></td><td>Total members</td><td>{p.f('members','total number of family members',fam,'number')}</td><td></td></tr></table><table class="kv wide"><tr><td>Rice entitlement (kg per month)</td><td>{p.f('rice','monthly rice entitlement in kg',fam*5,'number')}</td><td>Wheat</td><td>{fam*2}</td></tr></table><div class="sign"><span class="scrawl">{r.choice(LAST)}</span><br>Supply Inspector</div>{p.note}</div>"""


KINDS = {
    f.__name__: f
    for f in (
        electricity_bill,
        marksheet,
        income_certificate,
        fee_receipt,
        gst_invoice,
        hospital_bill,
        passbook,
        land_record,
        crop_insurance,
        ration_card,
    )
}

CSS = """*{box-sizing:border-box}body{margin:0;background:#fff;color:#161616}.sheet{padding:44px 52px 34px;background:#fff;font:21px/1.45 Arial,'Nirmala UI',sans-serif;position:relative}
header{display:flex;gap:22px;align-items:center;border-bottom:4px solid var(--c);padding-bottom:14px;margin-bottom:18px}header h1{margin:0;color:var(--c);font-size:34px}header p{margin:2px 0;color:#444;font-size:18px}.r{margin-left:auto;text-align:right}
.logo{width:74px;height:74px;border-radius:50%;background:var(--c);color:#fff;display:grid;place-items:center;font:700 28px Arial}h2{color:var(--c);font-size:30px}h3{margin:0 0 8px;color:var(--c);font-size:20px}.c{text-align:center}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:26px}.box{border:1.5px solid #333;padding:14px;margin:10px 0}.kv{border-collapse:collapse;width:100%}.kv td{padding:7px 8px;vertical-align:top;border-bottom:1px dotted #aaa}.kv td:nth-child(odd){color:#444;width:25%}.kv td:nth-child(even){font-weight:600}
.big2 td{padding:12px 10px}.big2 td:nth-child(odd){width:44%}.grid{border-collapse:collapse;width:100%;margin:18px 0}.grid th,.grid td{border:1.4px solid #555;padding:8px 10px;text-align:left}.grid th{background:color-mix(in srgb,var(--c) 14%,#fff)}.grid td:last-child{text-align:right}.ra{text-align:right!important}.tot td{font-weight:700}
.pay{display:grid;grid-template-columns:repeat(3,1fr);gap:0;border:2px solid var(--c);margin:14px 0}.pay div{padding:12px 16px;border-right:1px solid var(--c)}.pay small{display:block;color:#444}.pay b{font-size:27px}
.bars{display:flex;gap:10px;align-items:flex-end;height:70px;margin-top:8px}.bars div{width:26px;background:color-mix(in srgb,var(--c) 55%,#fff)}.cert .frame{border:7px double var(--c);padding:34px 40px}.cert h1{text-align:center;color:var(--c);font:700 33px Georgia;margin:0}.cert h2{text-align:center;font-family:Georgia}
.para{font:23px/1.9 Georgia,'Nirmala UI'}.big{text-align:center;font:700 38px Georgia;margin:10px 0}.sign{text-align:right;margin-top:34px;font-size:18px}.scrawl{font:32px 'Segoe Script';color:#1c2f73}.tiny{font-size:14px;color:#555}.photo{position:absolute;right:60px;top:58px;width:120px;height:140px;border:1.5px solid #777;color:#888;display:grid;place-items:center;font:16px Arial}
.note{border:1px solid #888;padding:8px 12px;margin-top:16px;font-size:16px;color:#333}.faint{color:#b9b9b9;font-size:13px;margin-top:12px}.foot{font:12px Arial;color:#9a9a9a;text-align:center;margin-top:18px}
.hand .v{font-family:'Segoe Print','Ink Free';font-weight:400;color:#1b2a7a;font-size:1.12em;display:inline-block;transform:rotate(var(--t,-1deg))}"""


def build(kind, seed, hand=False, note=None, page=Page):
    """Returns (html, fields, absent, pairs) for one page."""
    p = page(kind, random.Random(seed), hand)
    p.note = note(p) if note else ""
    body = KINDS[kind](p)
    html = f"<!doctype html><meta charset=utf-8><style>{CSS}</style><body class=\"{'hand' if hand else ''}\">{body}<div class=foot>Made-up sample for testing. Not a real document.</div></body>"
    return html, p.fields, p.absent, p.pairs
