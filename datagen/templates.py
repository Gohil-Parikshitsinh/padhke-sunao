"""Four fictional document families, two layouts each.

Every renderer returns (Page, values) where values has all six FIELD_NAMES
normalised per padhke_sunao.schema (amount "1240.00", dates ISO, None if absent).
All organisations, people and schemes are fictional. No real logos.
"""
from __future__ import annotations

import datetime as dt
import random

from padhke_sunao.schema import DocType

from .canvas import GREY, INK, Page

FIRST = ["Ramesh", "Sunita", "Mahesh", "Kokila", "Bharat", "Hetal", "Arvind", "Jayshree", "Imran",
         "Farida", "Dinesh", "Manjula", "Prakash", "Savita", "Rakesh", "Geeta", "Harish", "Nirmala"]
LAST = ["Patel", "Solanki", "Parmar", "Chauhan", "Desai", "Makwana", "Shaikh", "Rathod", "Joshi",
        "Vaghela", "Prajapati", "Trivedi", "Thakor", "Mistry", "Pandya", "Bhatt"]
PLACES = [("Gandhidham", "Kachchh", "370201"), ("Anand", "Anand", "388001"), ("Morbi", "Morbi", "363641"),
          ("Palanpur", "Banaskantha", "385001"), ("Navsari", "Navsari", "396445"),
          ("Gondal", "Rajkot", "360311"), ("Dahod", "Dahod", "389151"), ("Mehsana", "Mehsana", "384002")]
STREETS = ["Shivam Society", "Gokuldham Apartments", "Station Road", "Jalaram Nagar", "Sector 7",
           "Ambika Park", "Kailash Chawl", "Old Bazaar Lane", "Sardar Patel Marg", "Indira Colony"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def inr(x: float, sym: str = "₹", dec: bool = True) -> str:
    """Indian digit grouping: 124560.5 -> 1,24,560.50"""
    s = f"{x:.2f}" if dec else f"{round(x):d}"
    whole, _, frac = s.partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    out = whole + ("." + frac if frac else "")
    return f"{sym}{out}" if sym else out


def fmt_date(d: dt.date, style: int) -> str:
    return [f"{d:%d/%m/%Y}", f"{d:%d-%m-%Y}", f"{d.day:02d} {MONTHS[d.month - 1]} {d.year}",
            f"{d:%d.%m.%Y}"][style]


def person(rng):
    return f"{rng.choice(FIRST)} {rng.choice(LAST)}"


def address(rng):
    city, dist, pin = rng.choice(PLACES)
    return [f"{rng.randint(1, 240)}, {rng.choice(STREETS)}", f"{city}, Dist. {dist} - {pin}"], city


def rand_date(rng, start=dt.date(2027, 1, 5), span=60):
    return start + dt.timedelta(days=rng.randint(0, span))


def money(rng, lo, hi, step=1.0):
    return round(rng.randint(int(lo / step), int(hi / step)) * step, 2)


def _lc(s: str) -> str:
    return s[:1].lower() + s[1:]


def _fineprint(p: Page, y, lines, size=15, x=80, maxw=1080):
    for ln in lines:
        y = p.wrap((x, y), ln, maxw, "sans", size, GREY, lh=1.3)
    return y


def _val(doc_type, issuer, amount, due, action, penalty):
    return {"doc_type": doc_type.value, "issuer": issuer,
            "amount": None if amount is None else f"{amount:.2f}",
            "due_date": None if due is None else due.isoformat(), "action": action, "penalty": penalty}


# --------------------------------------------------------------------------- electricity
POWER = [("Navjeevan Power Distribution Ltd", "NPDL", (20, 90, 160)),
         ("Suryodaya Vidyut Vitaran Ltd", "SVVL", (190, 100, 20)),
         ("Kshitij Electricity Supply Co Ltd", "KESC", (30, 120, 70))]


def electricity_bill(rng: random.Random, note: str | None = None):
    issuer, abbr, color = rng.choice(POWER)
    p = Page()
    layout = rng.randint(0, 1)
    ds = rng.choice([0, 1, 2])
    name = person(rng)
    addr, city = address(rng)
    bill_date = rand_date(rng)
    due = bill_date + dt.timedelta(days=rng.choice([10, 14, 15, 21]))
    prev = rng.randint(1000, 9000)
    units = rng.randint(60, 650)
    rate = rng.choice([3.05, 3.5, 4.15, 5.2])
    energy = round(units * rate, 2)
    fixed = float(rng.choice([25, 40, 55, 70]))
    fuel = round(units * rng.choice([0.24, 0.29, 0.31]), 2)
    duty = round((energy + fixed) * 0.15, 2)
    arrears = rng.choice([0.0, 0.0, money(rng, 50, 900, 0.5)])
    rebate = -round(rng.choice([0, 0, 5, 10]), 2)
    total = round(energy + fixed + fuel + duty + arrears + rebate, 0)  # bills round to rupee
    surcharge = round(max(10, total * 0.015), 2)
    action = "Pay the bill by the due date"
    penalty = f"Late payment surcharge Rs {surcharge:.2f}"
    cons_no = f"{rng.randint(10, 99)}{rng.randint(100000, 999999)}"

    # header band
    p.draw.rectangle([0, 0, p.w, 150], fill=color)
    p.logo(70, 32, abbr[:2], tuple(min(255, c + 60) for c in color))
    p.text((180, 40), issuer, "sans-bold", 40, fill=(255, 255, 255), field="issuer")
    p.text((180, 95), f"Regd. Office: Urja Bhavan, Ring Road, {rng.choice(['Vadodara', 'Rajkot', 'Surat'])}"
           f"  |  Helpline 1800-000-{rng.randint(1000, 9999)} (toll free)", "sans", 18, fill=(235, 240, 245))
    y = 180
    p.text((p.w // 2, y), "ELECTRICITY BILL - LT RESIDENTIAL (LTMD-1)", "sans-bold", 28, anchor="ma")
    y += 60
    left = [("Consumer Name", name), ("Address", addr[0]), ("", addr[1]), ("Consumer No.", cons_no),
            ("Meter No.", f"M{rng.randint(1000000, 9999999)}")]
    right = [("Bill No.", f"{abbr}/{bill_date.year}/{rng.randint(100000, 999999)}"),
             ("Bill Date", fmt_date(bill_date, ds)),
             ("Billing Period", f"{fmt_date(bill_date - dt.timedelta(days=61), ds)} to "
                                f"{fmt_date(bill_date - dt.timedelta(days=1), ds)}"),
             ("Tariff", "RGP (Residential)"), ("Sanctioned Load", f"{rng.choice([1, 2, 3, 4])}.0 kW")]
    for i, (k, v) in enumerate(left):
        if k:
            p.text((80, y + i * 34), k, "sans", 20, fill=GREY)
        p.text((280, y + i * 34), ": " + v if k else "  " + v, "sans", 20)
    for i, (k, v) in enumerate(right):
        p.text((660, y + i * 34), k, "sans", 20, fill=GREY)
        p.text((840, y + i * 34), ": " + v, "sans", 19 if k == "Billing Period" else 20)
    y += 5 * 34 + 25
    p.hline(y)
    y += 25
    p.text((80, y), "Meter Reading Details", "sans-bold", 22)
    y += 40
    y = p.table(80, y, [270, 270, 270, 270],
                [["Previous Reading", "Present Reading", "Units Consumed", "Multiplying Factor"],
                 [str(prev), str(prev + units), str(units), "1"]], size=19)
    y += 35
    rows = [["Particulars", "Amount (₹)"],
            [f"Energy Charges ({units} units @ {rate:.2f})", inr(energy, "")],
            ["Fixed Charges", inr(fixed, "")],
            ["Fuel & Power Purchase Adjustment", inr(fuel, "")],
            ["Electricity Duty (15%)", inr(duty, "")],
            ["Arrears / Previous Dues", inr(arrears, "")],
            ["Prompt Payment Rebate", inr(rebate, "") if rebate else "0.00"]]
    if layout == 0:
        p.text((80, y), "Bill Calculation", "sans-bold", 22)
        y += 40
        rows.append(["NET AMOUNT PAYABLE (rounded)", inr(total, "")])
        y = p.table(80, y, [760, 320], rows, size=19, fields={(len(rows) - 1, 1): "amount"})
        y += 30
        p.rect([80, y, 1160, y + 110], outline=color, width=3, fill=(245, 248, 252))
        p.runs((105, y + 18), [("Pay by (Due Date): ", None, "sans-bold"),
                                (fmt_date(due, ds), "due_date", "sans-bold")], size=28)
        p.runs((105, y + 66), [("Amount after due date: ", None, None),
                                (inr(total + surcharge), None, None)], size=21)
        y += 140
    else:
        # summary boxes on top of the calculation (amount appears in a box, table repeats it)
        bw = 340
        for i, (lab, val, fld) in enumerate([("Total Amount Payable", inr(total), "amount"),
                                              ("Due Date", fmt_date(due, ds), "due_date"),
                                              ("After Due Date", inr(total + surcharge), None)]):
            bx = 80 + i * (bw + 30)
            p.rect([bx, y, bx + bw, y + 100], outline=color, width=3, fill=(245, 248, 252))
            p.text((bx + bw // 2, y + 14), lab, "sans", 19, fill=GREY, anchor="ma")
            p.text((bx + bw // 2, y + 46), val, "sans-bold", 32, field=fld, anchor="ma")
        y += 130
        rows.append(["Total", inr(total, "")])
        y = p.table(80, y, [760, 320], rows, size=18, row_h=32, fields={(len(rows) - 1, 1): "amount"})
        y += 30
    p.runs((80, y), [("Please ", None, None), ("pay the bill by the due date", "action", None),
                     (" at any collection centre, UPI or net banking.", None, None)], size=20)
    y += 34
    p.runs((80, y), [("If paid after the due date, a ", None, None),
                     (f"late payment surcharge of {inr(surcharge)}", "penalty", None),
                     (" will be levied.", None, None)], size=20)
    y += 45
    y = _fineprint(p, y, [
        "1. Supply is liable to be disconnected without further notice if the bill remains unpaid 15 days after the due date, "
        "under the applicable supply code. Reconnection charges extra.",
        "2. Cheques are subject to realisation. A dishonoured cheque will attract a charge and the bill will be treated as unpaid.",
        "3. For complaints regarding wrong billing contact the sub-division office within 7 days of receipt of this bill.",
        "4. This is a computer generated bill. Save electricity: switch off appliances when not in use."])
    p.stamp(980, y + 70, f"* {abbr} * SUB-DIVISION {city.upper()} ", "BILL\nVERIFIED", rng, r=80)
    p.signature(820, y + 140, rng, w=180, h=40)
    p.text((820, y + 200), "Asst. Engineer (Billing)", "sans", 17, fill=GREY)
    if note:
        p.handwriting(90, y + 130, note, rng)
    # tear-off payment counterfoil (repeats amount and due date; both are marked)
    cy = p.h - 230
    for xx in range(70, p.w - 70, 22):
        p.draw.line([(xx, cy), (xx + 11, cy)], fill=GREY, width=2)
    p.text((80, cy - 26), "- - cut here - -", "sans-italic", 15, fill=GREY)
    p.runs((80, cy + 22), [("PAYMENT COUNTERFOIL  -  ", None, None), (issuer, "issuer", None)], size=20, fnt="sans-bold")
    cells = [("Consumer No.", cons_no, None), ("Bill Month", f"{MONTHS[bill_date.month - 1]} {bill_date.year}", None),
             ("Amount Payable", inr(total), "amount"), ("Due Date", fmt_date(due, ds), "due_date")]
    for i, (k, v, fld) in enumerate(cells):
        bx = 80 + i * 270
        p.rect([bx, cy + 60, bx + 255, cy + 140], outline=INK, width=1)
        p.text((bx + 10, cy + 68), k, "sans", 16, fill=GREY)
        p.text((bx + 10, cy + 96), v, "sans-bold", 24, field=fld)
    p.text((80, cy + 160), "Received with thanks (Cashier's signature & date)  ____________________", "sans", 16, fill=GREY)
    p.synthetic_mark()
    return p, _val(DocType.ELECTRICITY_BILL, issuer, total, due, action, penalty)


# --------------------------------------------------------------------------- bank letter
BANKS = [("Sahyog Co-operative Bank Ltd", "SCB", (120, 30, 60)),
         ("Pragati Urban Co-operative Bank", "PUCB", (20, 70, 110)),
         ("Dhanlaxmi Sahakari Bank Ltd", "DSB", (90, 60, 20))]


def bank_letter(rng: random.Random, note: str | None = None):
    issuer, abbr, color = rng.choice(BANKS)
    p = Page()
    kind = rng.choice(["emi", "kyc", "locker"])
    ds = rng.choice([0, 2, 3])
    name = person(rng)
    addr, city = address(rng)
    date = rand_date(rng, span=45)
    due = date + dt.timedelta(days=rng.choice([7, 10, 15, 30]))
    acct = f"XXXXXX{rng.randint(1000, 9999)}"
    # letterhead
    p.logo(80, 50, abbr[:2], color, r=48)
    p.text((200, 55), issuer, "serif-bold", 40, fill=color, field="issuer")
    p.text((200, 108), f"(A fictional co-operative bank, Regd. No. FIC/{rng.randint(100, 999)})  "
           f"Branch: {city} Main  |  IFSC: FAKE0{rng.randint(100000, 999999)}", "sans", 17, fill=GREY)
    p.hline(160, width=4, fill=color)
    y = 195
    p.text((80, y), f"Ref: {abbr}/{city[:3].upper()}/{date.year}/{rng.randint(1000, 9999)}", "sans", 20)
    p.text((1160, y), f"Date: {fmt_date(date, ds)}", "sans", 20, anchor="ra")
    y += 55
    for ln in ["To,", f"Shri/Smt. {name}", *addr]:
        p.text((80, y), ln, "sans", 21)
        y += 32
    y += 25
    if kind == "emi":
        overdue_emis = rng.randint(1, 4)
        emi = money(rng, 1800, 14000, 50)
        amount = round(emi * overdue_emis + money(rng, 0, 600, 0.5), 2)
        action = "Pay the overdue loan amount"
        penalty = f"Penal interest {rng.choice([2, 2.5, 3])}% per month"
        subj = f"Sub: Reminder for overdue instalments - Loan A/c {acct}"
    elif kind == "kyc":
        amount = None
        action = "Submit updated KYC documents at the branch"
        penalty = "Account operations will be restricted"
        subj = f"Sub: Periodic updation of KYC - Savings A/c {acct}"
    else:
        amount = float(rng.choice([1500, 2200, 3000, 3500, 4800])) * 1.18
        amount = round(amount, 2)
        action = "Pay the annual locker rent"
        penalty = f"Late fee Rs {rng.choice([250, 500, 750])}.00"
        subj = f"Sub: Annual locker rent due - Locker No. {rng.randint(10, 400)}"
    p.text((80, y), subj, "sans-bold", 22)
    y += 50
    p.text((80, y), "Dear Customer,", "sans", 21)
    y += 42
    if kind == "emi":
        y = p.wrap((80, y), f"This is to inform you that {overdue_emis} monthly instalment(s) of {inr(emi)} each on "
                   f"your loan account remain unpaid. The details of the outstanding amount as on "
                   f"{fmt_date(date, ds)} are given below:", 1080, "sans", 21)
        y += 15
        rows = [["Description", "Amount (₹)"], ["Instalments overdue", inr(emi * overdue_emis, "")],
                ["Overdue interest / charges", inr(amount - emi * overdue_emis, "")],
                ["Total Overdue Amount", inr(amount, "")]]
        y = p.table(160, y, [600, 320], rows, fields={(3, 1): "amount"})
        y += 30
        p.runs((80, y), [("You are requested to ", None, None), ("pay the overdue loan amount", "action", None),
                         (" on or before ", None, None), (fmt_date(due, ds), "due_date", "sans-bold"), (".", None, None)],
               size=21)
        y += 36
        p.runs((80, y), [("Failing this, ", None, None), (_lc(penalty), "penalty", None),
                         (" will be charged on the overdue amount", None, None)], size=21)
        y += 32
        p.text((80, y), "and the account may be classified as NPA as per bank policy.", "sans", 21)
        y += 50
    elif kind == "kyc":
        y = p.wrap((80, y), "As per the guidelines applicable to banks, customers are required to update their "
                   "KYC (Know Your Customer) records periodically. Our records show that the KYC for your account "
                   "is due for updation.", 1080, "sans", 21)
        y += 10
        p.runs((80, y), [("You are requested to ", None, None),
                         ("submit updated KYC documents at the branch", "action", None)], size=21)
        y += 34
        p.runs((80, y), [("on or before ", None, None), (fmt_date(due, ds), "due_date", "sans-bold"),
                         (". Documents: identity proof, address proof and one photograph.", None, None)], size=21)
        y += 40
        p.runs((80, y), [("If KYC is not updated, ", None, None), (_lc(penalty), "penalty", None),
                         (" until compliance.", None, None)], size=21)
        y += 55
    else:
        base = amount / 1.18
        rows = [["Particulars", "Amount (₹)"], ["Annual locker rent", inr(base, "")],
                ["GST @ 18%", inr(amount - base, "")], ["Total Payable", inr(amount, "")]]
        y = p.wrap((80, y), "The annual rent for the safe deposit locker held in your name has fallen due. "
                   "Kindly arrange to pay as per the details below.", 1080, "sans", 21)
        y += 15
        y = p.table(160, y, [600, 320], rows, fields={(3, 1): "amount"})
        y += 30
        p.runs((80, y), [("Please ", None, None), ("pay the annual locker rent", "action", None),
                         (" by ", None, None), (fmt_date(due, ds), "due_date", "sans-bold"),
                         (" by keeping balance in your linked account.", None, None)], size=21)
        y += 36
        p.runs((80, y), [("Delayed payment attracts a ", None, None), (_lc(penalty), "penalty", None),
                         (" per quarter.", None, None)], size=21)
        y += 55
    y = p.wrap((80, y), "Please ignore this letter if already complied with. For any clarification, contact "
               "the Branch Manager during working hours (10:00 am to 4:00 pm, Monday to Saturday).", 1080, "sans", 20)
    y += 40
    p.text((80, y), "Yours faithfully,", "sans", 21)
    p.runs((80, y + 32), [("For ", None, None), (issuer, "issuer", None)], size=21, fnt="sans-bold")
    p.signature(90, y + 80, rng)
    p.text((80, y + 160), "Branch Manager", "sans", 21)
    p.stamp(560, y + 100, f"* {abbr} * {city.upper()} BRANCH * ", "BRANCH\nMANAGER", rng, r=85)
    if note:
        p.handwriting(720, y + 60, note, rng)
    _fineprint(p, 1560, ["This letter is system generated and sent to the address registered with the bank. "
                         "Never share your PIN, OTP or password with anyone, including bank staff. "
                         "Grievances: write to the Nodal Officer at the registered office."], size=15)
    p.synthetic_mark()
    return p, _val(DocType.BANK_LETTER, issuer, amount, due, action, penalty)


# --------------------------------------------------------------------------- scheme notice
DISTRICTS = ["Rajnagar", "Sonpur", "Devgadh", "Haripura"]


def scheme_notice(rng: random.Random, note: str | None = None):
    dist = rng.choice(DISTRICTS)
    issuer = f"District Welfare Office {dist}"
    p = Page(paper=(250, 249, 240))
    kind = rng.choice(["housing", "scholarship", "crop"])
    ds = rng.choice([0, 1, 2])
    name = person(rng)
    addr, city = address(rng)
    date = rand_date(rng, span=40)
    due = date + dt.timedelta(days=rng.choice([15, 20, 30, 45]))
    if kind == "housing":
        scheme = "Navnirman Gram Awas Sahay Yojana"
        amount = float(rng.choice([30000, 40000, 50000, 60000]))
        action = "Submit house construction photo and documents at the taluka office"
        penalty = "Next instalment will be cancelled"
        what = f"the second instalment under the scheme has been sanctioned in your favour"
    elif kind == "scholarship":
        scheme = "Vidya Deep Scholarship Scheme"
        amount = float(rng.choice([6000, 8500, 12000, 15000]))
        action = "Submit renewal form with marksheet at the school"
        penalty = None
        what = f"your scholarship for the year 2026-27 is due for renewal"
    else:
        scheme = "Dhanya Raksha Crop Cover Scheme"
        amount = money(rng, 600, 4500, 10)
        action = "Pay farmer share of premium at the bank"
        penalty = "Crop will not be covered for this season"
        what = f"the farmer share of premium for the Rabi season is now payable"
    p.rect([40, 40, p.w - 40, p.h - 40], outline=INK, width=3)
    p.rect([50, 50, p.w - 50, p.h - 50], outline=INK, width=1)
    p.logo(p.w // 2 - 45, 75, "DW", (80, 80, 90), r=45)
    p.text((p.w // 2, 185), "OFFICE OF THE", "serif", 22, anchor="ma")
    p.text((p.w // 2, 215), issuer.upper(), "serif-bold", 36, anchor="ma", field="issuer")
    p.text((p.w // 2, 262), f"Jilla Seva Sadan, Block B, {dist} (fictional district)", "serif", 20, fill=GREY, anchor="ma")
    p.hline(300, 80, p.w - 80, 2)
    y = 325
    p.text((90, y), f"No. DWO/{dist[:3].upper()}/{rng.randint(100, 999)}/{date.year}", "serif", 21)
    p.text((p.w - 90, y), f"Date: {fmt_date(date, ds)}", "serif", 21, anchor="ra")
    y += 60
    p.text((p.w // 2, y), "NOTICE TO BENEFICIARY", "serif-bold", 30, anchor="ma")
    p.text((p.w // 2, y + 40), f"({scheme})", "serif-italic", 22, anchor="ma")
    y += 100
    p.text((90, y), f"Beneficiary: {name}", "serif", 22)
    p.text((90, y + 32), f"Beneficiary ID: {dist[:2].upper()}{rng.randint(100000, 999999)}", "serif", 22)
    p.text((90, y + 64), "Address: " + ", ".join(addr), "serif", 22)
    y += 120
    y = p.wrap((90, y), f"This is to inform you that {what}. To complete the process, the following must be "
               f"done within the time limit mentioned below.", 1060, "serif", 23)
    y += 20
    layout = rng.randint(0, 1)
    if layout == 0:
        rows = [["Item", "Details"], ["Scheme", scheme], ["Amount", inr(amount)],
                ["Last date", fmt_date(due, ds)], ["Required action", ""]]
        y0 = y
        y = p.table(90, y, [300, 760], rows, size=21, row_h=40, fnt="sans", bold="sans-bold",
                    fields={(2, 1): "amount", (3, 1): "due_date"})
        p.text((90 + 310, y0 + 4 * 40 + 20), action, "sans", 19, field="action", anchor="lm")
        y += 35
    else:
        p.runs((90, y), [("Required action: ", None, "serif-bold"), (action, "action", "serif")], size=22)
        y += 40
        p.runs((90, y), [("Amount: ", None, "serif-bold"), (inr(amount, "Rs. "), "amount", "serif-bold")], size=24)
        y += 40
        p.runs((90, y), [("Last date: ", None, "serif-bold"), (fmt_date(due, ds), "due_date", "serif-bold")], size=24)
        y += 55
    if penalty:
        p.runs((90, y), [("Note: If not done by the last date, ", None, "serif-bold"),
                         (_lc(penalty), "penalty", "serif-bold"), (".", None, "serif-bold")], size=21)
        y += 50
    y = _fineprint(p, y, [
        "Instructions: Carry the original of this notice, identity proof and bank passbook. No fee is charged by "
        "this office for any service under the scheme. Do not pay any middleman. Complaints may be made at the "
        "helpline 1800-000-1100 (fictional).",
        "Amounts are credited only by direct transfer to the beneficiary's bank account."], size=17, x=90, maxw=1060)
    y += 40
    p.signature(820, y, rng, w=200, h=50)
    p.text((800, y + 80), "District Welfare Officer", "serif-bold", 21)
    p.text((800, y + 110), dist, "serif", 21)
    p.stamp(600, y + 60, f"* DISTRICT WELFARE OFFICE * {dist.upper()} ", "OFFICIAL\nSEAL", rng, r=90)
    if note:
        p.handwriting(110, y + 40, note, rng)
    p.text((90, p.h - 90), "Copy to: Taluka Development Officer, for information and necessary action.", "serif", 18, fill=GREY)
    p.synthetic_mark()
    return p, _val(DocType.SCHEME_NOTICE, issuer, amount, due, action, penalty)


# --------------------------------------------------------------------------- legal notice
ADVOCATES = ["Adv. K. R. Dholakia", "Adv. Meena S. Rawal", "Adv. Yusuf A. Kadri", "Adv. P. N. Vyas"]
CLAIMANTS = ["Shubh Laxmi Finance Pvt Ltd", "Ganesh Traders", "Aarohi Housing Society", "Vasundhara Agro Inputs"]


def legal_notice(rng: random.Random, note: str | None = None):
    p = Page(paper=(253, 253, 250))
    kind = rng.choice(["demand", "summons"])
    ds = rng.choice([0, 2])
    name = person(rng)
    addr, city = address(rng)
    date = rand_date(rng, span=40)
    if kind == "demand":
        adv = rng.choice(ADVOCATES)
        client = rng.choice(CLAIMANTS)
        issuer = adv
        due = date + dt.timedelta(days=15)
        amount = money(rng, 8000, 350000, 1)
        action = f"Pay the outstanding dues to {client}"
        penalty = "Legal proceedings will be initiated"
        p.text((80, 60), adv, "serif-bold", 38, field="issuer")
        p.text((80, 108), "B.Com., LL.B.  |  Advocate, High Court (fictional enrolment no. G/0000/2011)", "serif", 19, fill=GREY)
        p.text((80, 136), f"Office: 14, Nyay Complex, Near Court Road, {city}", "serif", 19, fill=GREY)
        p.hline(175, width=3)
        y = 205
        p.text((80, y), "REGD. A.D. / SPEED POST", "serif-bold", 20)
        p.text((1160, y), f"Date: {fmt_date(date, ds)}", "serif", 21, anchor="ra")
        y += 50
        for ln in ["To,", name, *addr]:
            p.text((80, y), ln, "serif", 22)
            y += 32
        y += 30
        p.text((p.w // 2, y), "LEGAL NOTICE", "serif-bold", 34, anchor="ma")
        y += 70
        y = p.wrap((80, y), f"Under instructions from and on behalf of my client, {client}, having its office at "
                   f"{city}, I hereby serve upon you the following legal notice:", 1080, "serif", 22)
        y += 15
        paras = [f"1. That you had availed goods/services/credit from my client and had agreed to pay the dues "
                 f"within the agreed period. Despite repeated reminders you have failed to pay.",
                 f"2. That as per the statement of account maintained by my client, the following amount is "
                 f"outstanding against you:"]
        for para in paras:
            y = p.wrap((80, y), para, 1080, "serif", 22)
            y += 10
        rows = [["Head", "Amount (Rs.)"], ["Principal outstanding", inr(amount * 0.82, "")],
                ["Interest @ 18% p.a.", inr(amount - amount * 0.82, "")], ["Total amount due", inr(amount, "")]]
        y = p.table(160, y, [580, 320], rows, size=20, fnt="serif", bold="serif-bold", fields={(3, 1): "amount"})
        y += 30
        p.runs((80, y), [("3. I therefore call upon you to ", None, None),
                         (f"pay the outstanding dues to {client}", "action", None)], size=22, fnt="serif")
        y += 34
        p.runs((80, y), [("on or before ", None, None), (fmt_date(due, ds), "due_date", "serif-bold"),
                         (" (within 15 days of receipt of this notice), failing which", None, None)], size=22, fnt="serif")
        y += 34
        p.runs((80, y), [("legal proceedings will be initiated", "penalty", None),
                         (" against you at your risk as to costs and consequences.", None, None)], size=22, fnt="serif")
        y += 50
        y = p.wrap((80, y), "4. A copy of this notice is retained in my office for further necessary action. "
                   "Notice charges of Rs. 2,500/- are also payable by you.", 1080, "serif", 22)
        y += 40
        p.signature(860, y, rng, w=200)
        p.text((850, y + 80), adv, "serif-bold", 21, field="issuer")
        p.text((850, y + 108), "Advocate for the client", "serif", 19)
        p.stamp(650, y + 50, f"* ADVOCATE * {city.upper()} ", "NOTARY &\nADVOCATE", rng, r=85,
                color=(40, 60, 170) if rng.random() < 0.3 else (200, 30, 40))
    else:
        court = f"Court of the Civil Judge (Junior Division) {rng.choice(DISTRICTS)}"
        issuer = court
        due = date + dt.timedelta(days=rng.choice([21, 28, 35]))
        amount = money(rng, 15000, 500000, 1)
        plaintiff = rng.choice(CLAIMANTS)
        action = "Appear before the court on the hearing date"
        penalty = "Case will be decided ex parte"
        p.text((p.w // 2, 70), "SUMMONS TO DEFENDANT", "serif-bold", 26, anchor="ma")
        p.text((p.w // 2, 110), "(Order V, Rules 1 and 5 - Code of Civil Procedure)", "serif-italic", 19, anchor="ma")
        p.text((p.w // 2, 160), "IN THE " + court.upper(), "serif-bold", 28, anchor="ma", field="issuer")
        y = 215
        p.text((p.w // 2, y), f"Regular Civil Suit No. {rng.randint(10, 999)} of {date.year - 1}", "serif", 22, anchor="ma")
        y += 60
        p.text((80, y), f"{plaintiff}", "serif-bold", 22)
        p.text((1160, y), "... Plaintiff", "serif", 22, anchor="ra")
        y += 40
        p.text((p.w // 2, y), "Versus", "serif-italic", 22, anchor="ma")
        y += 40
        p.text((80, y), f"{name}, " + ", ".join(addr), "serif-bold", 21)
        p.text((1160, y + 32), "... Defendant", "serif", 22, anchor="ra")
        y += 90
        y = p.wrap((80, y), f"WHEREAS the plaintiff has instituted a suit against you for recovery of a sum of "
                   f"money as detailed below, together with interest and costs:", 1080, "serif", 22)
        y += 10
        rows = [["Claim", "Amount (Rs.)"], ["Suit claim with interest till filing", inr(amount, "")]]
        y = p.table(160, y, [580, 320], rows, size=20, fnt="serif", bold="serif-bold", fields={(1, 1): "amount"})
        y += 30
        p.runs((80, y), [("You are hereby summoned to ", None, None),
                         ("appear before the court on the hearing date", "action", None)], size=22, fnt="serif")
        y += 34
        p.runs((80, y), [("i.e. on ", None, None), (fmt_date(due, ds), "due_date", "serif-bold"),
                         (" at 11:00 a.m., in person or by a duly instructed pleader, and to", None, None)],
               size=22, fnt="serif")
        y += 34
        p.text((80, y), "answer the claim and file your written statement.", "serif", 22)
        y += 45
        p.runs((80, y), [("Take notice that in default of your appearance, the ", None, None),
                         ("case will be decided ex parte", "penalty", None), (".", None, None)], size=22, fnt="serif")
        y += 50
        y = p.wrap((80, y), f"Given under my hand and the seal of the court on {fmt_date(date, ds)}.", 1080, "serif", 22)
        y += 50
        p.signature(860, y, rng, w=200)
        p.text((830, y + 80), "By order, Registrar / Sheristedar", "serif", 20)
        p.stamp(600, y + 50, "* CIVIL COURT * SEAL OF THE COURT ", "SEAL", rng, r=90)
    if note:
        p.handwriting(100, 1500, note, rng)
    _fineprint(p, p.h - 120, ["This document is a fictional synthetic sample produced for testing a document "
                              "reading system. It has no legal effect."], size=14)
    p.synthetic_mark()
    return p, _val(DocType.LEGAL_NOTICE, issuer, amount, due, action, penalty)


RENDERERS = {
    DocType.ELECTRICITY_BILL: electricity_bill,
    DocType.BANK_LETTER: bank_letter,
    DocType.SCHEME_NOTICE: scheme_notice,
    DocType.LEGAL_NOTICE: legal_notice,
}

NOTES = ["Ask Mahesh bhai", "Paid? check passbook", "Call office Monday", "Show to son", "Important!!"]
