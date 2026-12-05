"""Bank account statements: one period of transactions whose totals and running balances add up."""

from __future__ import annotations

import datetime as dt
import random

from .. import values as V
from ..core import Family, FieldSpec, Record, Value, strip_marks
from ..render import kv_lines, pad, pick, table, vlen

FIELDS = (
    FieldSpec(
        "bank_name",
        "string",
        ("bank_name", "bank", "issuing_bank"),
        (
            "Name of the bank, building society or credit union that issued the statement.",
            "The financial institution whose statement this is.",
        ),
    ),
    FieldSpec(
        "account_holder",
        "string",
        ("account_holder", "account_holder_name", "account_owner"),
        ("Name of the account holder as printed on the statement.", "Whose account the statement is for."),
    ),
    FieldSpec(
        "account_holder_address",
        "string",
        ("account_holder_address", "holder_address", "mailing_address"),
        ("Postal address of the account holder as printed on the statement (not the branch address).",),
    ),
    FieldSpec(
        "customer_number",
        "string",
        ("customer_number", "customer_id", "client_number"),
        ("The bank's customer or client number for the holder, without its label; not the account number.",),
    ),
    FieldSpec(
        "account_number",
        "string",
        ("account_number", "account_no", "acct_number"),
        (
            "The account number exactly as printed (masked or not), without its label; not the IBAN, the sort "
            "code or the customer number.",
        ),
    ),
    FieldSpec(
        "account_type",
        "enum",
        ("account_type", "type_of_account"),
        ("Kind of account: checking (a current, checking, chequing or everyday transaction account) or savings.",),
        options=("checking", "savings"),
    ),
    FieldSpec(
        "iban", "string", ("iban", "iban_number", "international_account_number"), ("The account's IBAN as printed.",)
    ),
    FieldSpec("bic", "string", ("bic", "swift_code", "bic_swift"), ("The bank's BIC (SWIFT) code.",)),
    FieldSpec(
        "sort_code_or_routing",
        "string",
        ("sort_code_or_routing", "routing_code", "domestic_bank_code"),
        (
            "The domestic bank code printed as its own item: UK sort code, US routing number, Canadian transit "
            "number, Australian BSB, Indian IFSC or German BLZ. Not the BIC and not read out of the IBAN.",
        ),
    ),
    FieldSpec(
        "statement_number",
        "integer",
        ("statement_number", "statement_no", "sheet_number"),
        ("The statement's sequence number (statement or sheet number), not a page number.",),
    ),
    FieldSpec(
        "statement_date",
        "date",
        ("statement_date", "date_of_statement", "statement_issued_on"),
        ("Date the statement was issued or produced, not the first or last day of the period it covers.",),
    ),
    FieldSpec(
        "statement_period_start",
        "date",
        ("statement_period_start", "period_start", "period_from"),
        ("First day covered by the statement.",),
    ),
    FieldSpec(
        "statement_period_end",
        "date",
        ("statement_period_end", "period_end", "period_to"),
        ("Last day covered by the statement.",),
    ),
    FieldSpec(
        "opening_balance",
        "number",
        ("opening_balance", "starting_balance", "balance_brought_forward"),
        ("Balance at the start of the statement period (brought forward).",),
    ),
    FieldSpec(
        "closing_balance",
        "number",
        ("closing_balance", "ending_balance", "balance_carried_forward"),
        ("Balance at the end of the statement period (carried forward).",),
    ),
    FieldSpec(
        "total_credits",
        "number",
        ("total_credits", "money_in", "total_deposits"),
        ("Total of all money paid into the account during the period, as a positive number.",),
    ),
    FieldSpec(
        "total_debits",
        "number",
        ("total_debits", "money_out", "total_withdrawals"),
        ("Total of all money paid out of the account during the period, as a positive number.",),
    ),
    FieldSpec(
        "overdraft_limit",
        "number",
        ("overdraft_limit", "arranged_overdraft", "overdraft_facility"),
        ("The arranged overdraft limit or overdraft line of credit on the account.",),
    ),
    FieldSpec(
        "interest_paid",
        "number",
        ("interest_paid", "credit_interest", "interest_earned"),
        (
            "Credit interest paid into the account in this period; not overdraft interest charged and not a "
            "year-to-date total.",
        ),
    ),
    FieldSpec(
        "branch_address",
        "string",
        ("branch_address", "branch_location", "home_branch_address"),
        ("Address of the account's branch; not the holder's address and not the bank's registered or head office.",),
    ),
    FieldSpec(
        "customer_service_phone",
        "string",
        ("customer_service_phone", "bank_phone", "helpline_number"),
        ("The bank's general customer service telephone number; not a lost or stolen card or fraud line.",),
    ),
)

# ---------- reference data ----------

# local-currency scale of a US-dollar amount (purchasing power, not the exchange rate, so rupee amounts look Indian)
_SCALE = {"USD": 1.0, "GBP": 0.8, "EUR": 0.92, "INR": 28.0, "CAD": 1.36, "AUD": 1.52, "SGD": 1.34}
_FEES = {
    "USD": [12.0, 15.0, 5.0, 25.0],
    "GBP": [3.0, 13.0, 17.0, 2.0],
    "EUR": [4.95, 6.9, 9.9, 3.5],
    "INR": [17.7, 590.0, 354.0, 118.0],
    "CAD": [16.95, 11.95, 4.0],
    "AUD": [4.0, 5.0, 6.0],
    "SGD": [2.0, 7.5, 5.0],
}
_CASH = {
    "USD": [20, 40, 60, 80, 100, 200],
    "GBP": [10, 20, 30, 50, 100],
    "EUR": [20, 50, 100, 150, 200],
    "INR": [500, 1000, 2000, 5000, 10000],
    "CAD": [20, 40, 60, 100],
    "AUD": [20, 50, 100, 200],
    "SGD": [50, 100, 200, 300],
}
_OD = {
    "USD": [500, 1000, 1500, 2500],
    "GBP": [250, 500, 750, 1000, 1500, 2000],
    "EUR": [500, 1000, 1500, 2000, 3000],
    "CAD": [500, 1000, 2000, 5000],
    "AUD": [500, 1000, 2000],
    "SGD": [500, 1000, 3000],
    "INR": [25000, 50000],
}
# how often each optional item appears, per country
_P = {
    "US": {"iban": 0, "routing": 0.5, "cust": 0.1, "stno": 0.1, "od": 0.2, "branch": 0.25, "bic": 0.0, "mask": 0.5},
    "UK": {"iban": 0.5, "routing": 1.0, "cust": 0.15, "stno": 0.45, "od": 0.55, "branch": 0.5, "bic": 0.7, "mask": 0},
    "DE": {"iban": 1.0, "routing": 0.4, "cust": 0.45, "stno": 0.85, "od": 0.55, "branch": 0.3, "bic": 0.85, "mask": 0},
    "FR": {"iban": 1.0, "routing": 0, "cust": 0.5, "stno": 0.6, "od": 0.45, "branch": 0.6, "bic": 0.85, "mask": 0},
    "NL": {"iban": 1.0, "routing": 0, "cust": 0.2, "stno": 0.3, "od": 0.3, "branch": 0.1, "bic": 0.75, "mask": 0},
    "IN": {"iban": 0, "routing": 0.9, "cust": 0.8, "stno": 0.1, "od": 0.0, "branch": 0.95, "bic": 0.2, "mask": 0},
    "CA": {"iban": 0, "routing": 0.7, "cust": 0.15, "stno": 0.1, "od": 0.4, "branch": 0.4, "bic": 0, "mask": 0.3},
    "AU": {"iban": 0, "routing": 0.95, "cust": 0.2, "stno": 0.15, "od": 0.25, "branch": 0.25, "bic": 0.05, "mask": 0},
    "SG": {"iban": 0, "routing": 0, "cust": 0.4, "stno": 0.1, "od": 0.15, "branch": 0.3, "bic": 0.35, "mask": 0},
}
_BANK_FORMS = {
    "US": ["{a} Bank", "{a} National Bank", "{a} Bank, N.A.", "{a} Federal Credit Union", "First {a} Bank"],
    "UK": ["{a} Bank plc", "{a} Bank", "{a} Building Society", "Bank of {a}"],
    "DE": ["{a} Bank AG", "Sparkasse {city}", "Volksbank {city} eG", "{a}bank AG"],
    "FR": ["Banque {a}", "Crédit {a}", "{a} Banque S.A.", "Caisse d'Epargne {city}"],
    "NL": ["{a} Bank N.V.", "{a}bank N.V."],
    "IN": ["{a} Bank Ltd.", "{a} Bank", "{a} Co-operative Bank Ltd."],
    "CA": ["{a} Bank of Canada", "{a} Trust", "{a} Credit Union"],
    "AU": ["{a} Bank", "{a} Bank Limited", "{a} Building Society"],
    "SG": ["{a} Bank (Singapore) Limited", "{a} Bank Ltd"],
}
_BANK_CITY = {
    "DE": ["Berlin", "Hamburg", "München", "Köln", "Leipzig", "Hannover", "Bremen", "Nürnberg"],
    "FR": ["Lyon", "Nantes", "Lille", "Toulouse", "Bordeaux", "Rennes"],
}
_TLD = {
    "US": "com",
    "UK": "co.uk",
    "DE": "de",
    "FR": "fr",
    "NL": "nl",
    "IN": "co.in",
    "CA": "ca",
    "AU": "com.au",
    "SG": "com.sg",
}
_ACCOUNT_TYPES = {
    "checking": {
        "UK": ["Current Account", "Classic Current Account", "Select Current Account", "Premier Current Account"],
        "US": ["Everyday Checking", "Total Checking", "Advantage Checking", "Interest Checking"],
        "DE": ["Girokonto (current account)", "Current account", "Privatgirokonto (current account)"],
        "FR": ["Compte courant (current account)", "Compte chèques (current account)", "Current account"],
        "NL": ["Betaalrekening (current account)", "Current account"],
        "IN": ["Current Account", "Regular Current Account"],
        "CA": ["Chequing Account", "Everyday Chequing", "Unlimited Chequing"],
        "AU": ["Everyday Account", "Transaction Account", "Everyday Transaction Account"],
        "SG": ["Current Account", "Everyday Current Account"],
    },
    "savings": {
        "UK": ["Instant Access Savings", "Easy Access Savings Account", "Online Savings Account"],
        "US": ["High Yield Savings", "Statement Savings", "Premier Savings"],
        "DE": ["Tagesgeldkonto (savings account)", "Savings account", "Sparkonto (savings account)"],
        "FR": ["Livret d'épargne (savings account)", "Compte d'épargne (savings account)"],
        "NL": ["Spaarrekening (savings account)", "Savings account"],
        "IN": ["Savings Account", "Regular Savings Account", "Savings Bank Account", "Savings Max Account"],
        "CA": ["High Interest Savings Account", "eSavings Account", "Savings Account"],
        "AU": ["Online Saver", "Bonus Saver Account", "Savings Account"],
        "SG": ["Savings Account", "eSavings Account", "Bonus Savings Account"],
    },
}
_CITIES = {
    "US": ["AUSTIN TX", "DENVER CO", "PORTLAND OR", "COLUMBUS OH", "RALEIGH NC", "TAMPA FL", "BOISE ID"],
    "UK": ["LONDON", "LEEDS", "BRISTOL", "MANCHESTER", "GLASGOW", "CARDIFF", "YORK"],
    "DE": ["BERLIN", "HAMBURG", "MUENCHEN", "KOELN", "FRANKFURT", "LEIPZIG"],
    "FR": ["PARIS", "LYON", "NANTES", "LILLE", "TOULOUSE", "BORDEAUX"],
    "NL": ["AMSTERDAM", "UTRECHT", "ROTTERDAM", "EINDHOVEN", "LEIDEN"],
    "IN": ["BENGALURU", "MUMBAI", "PUNE", "HYDERABAD", "CHENNAI", "GURUGRAM"],
    "CA": ["TORONTO ON", "OTTAWA ON", "CALGARY AB", "HALIFAX NS", "VANCOUVER BC"],
    "AU": ["SYDNEY NSW", "MELBOURNE VIC", "BRISBANE QLD", "PERTH WA", "ADELAIDE SA"],
    "SG": ["ORCHARD", "TAMPINES", "JURONG EAST", "ANG MO KIO", "RAFFLES PLACE"],
}
_MERCHANTS = {
    "UK": [
        "TESCO STORES",
        "SAINSBURYS",
        "PRET A MANGER",
        "BOOTS",
        "ARGOS",
        "TFL TRAVEL CH",
        "COSTA COFFEE",
        "AMAZON.CO.UK",
        "DELIVEROO",
        "GREGGS",
        "WAITROSE",
    ],
    "US": [
        "WHOLE FOODS MKT",
        "TARGET",
        "STARBUCKS",
        "CVS/PHARMACY",
        "AMAZON.COM",
        "UBER TRIP",
        "WALGREENS",
        "HOME DEPOT",
        "CHIPOTLE",
        "COSTCO WHSE",
        "TRADER JOE'S",
    ],
    "DE": [
        "REWE",
        "EDEKA",
        "ALDI SUED",
        "DM-DROGERIE",
        "LIDL",
        "DB VERTRIEB",
        "ARAL",
        "ROSSMANN",
        "AMAZON EU",
        "LIEFERANDO",
    ],
    "FR": ["CARREFOUR", "MONOPRIX", "FNAC", "SNCF", "TOTALENERGIES", "PHARMACIE", "LECLERC", "DECATHLON", "PICARD"],
    "NL": ["ALBERT HEIJN", "JUMBO", "HEMA", "NS GROEP", "KRUIDVAT", "BOL.COM", "ACTION", "THUISBEZORGD"],
    "IN": [
        "SWIGGY",
        "ZOMATO",
        "BIGBASKET",
        "AMAZON PAY",
        "FLIPKART",
        "IRCTC",
        "RELIANCE SMART",
        "APOLLO PHARMACY",
        "BPCL FUEL",
    ],
    "CA": ["LOBLAWS", "TIM HORTONS", "SHOPPERS DRUG MART", "CANADIAN TIRE", "PETRO-CANADA", "METRO", "SOBEYS"],
    "AU": ["WOOLWORTHS", "COLES", "BUNNINGS", "OPAL TRAVEL", "AMPOL", "CHEMIST WAREHOUSE", "JB HI-FI", "KMART"],
    "SG": ["NTUC FAIRPRICE", "COLD STORAGE", "GRAB", "BUS/MRT", "GUARDIAN", "SHENG SIONG", "KOPITIAM", "WATSONS"],
}
_BILLERS = {
    "UK": ["THAMES WATER", "BRITISH GAS", "OCTOPUS ENERGY", "COUNCIL TAX", "VODAFONE", "BT GROUP", "TV LICENCE"],
    "US": ["COMCAST", "PG&E", "VERIZON WIRELESS", "GEICO", "STATE FARM", "AT&T", "DUKE ENERGY"],
    "DE": ["STADTWERKE {c}", "TELEKOM DEUTSCHLAND", "VODAFONE GMBH", "RUNDFUNKBEITRAG", "HUK-COBURG"],
    "FR": ["EDF", "ENGIE", "ORANGE", "FREE MOBILE", "SFR", "MAIF", "VEOLIA EAU"],
    "NL": ["ZIGGO", "VATTENFALL", "ENECO", "KPN", "ZILVEREN KRUIS", "WATERNET"],
    "IN": ["TATA POWER", "BESCOM", "AIRTEL", "JIO", "LIC PREMIUM", "ACT FIBERNET"],
    "CA": ["HYDRO ONE", "ROGERS", "BELL CANADA", "ENBRIDGE GAS", "TELUS"],
    "AU": ["AGL ENERGY", "ORIGIN ENERGY", "TELSTRA", "OPTUS", "MEDIBANK", "SYDNEY WATER"],
    "SG": ["SP SERVICES", "SINGTEL", "STARHUB", "M1 LIMITED", "AIA SINGAPORE"],
}
# booking texts: {e} employer, {p} other person, {m} merchant, {b} biller, {c} city, {r} reference,
# {n} cheque number, {u} payment reference, {a} the holder's other account
_TX = {
    "UK": {
        "salary": ["BGC {e} SALARY", "{e} PAYROLL"],
        "transfer_in": ["FPI {p} {r}", "FASTER PAYMENT FROM {p}"],
        "refund": ["REFUND {m}"],
        "card": ["{m} {c}", "CONTACTLESS {m}", "CARD PAYMENT TO {m}"],
        "bill": ["DD {b}", "DIRECT DEBIT {b}"],
        "rent": ["SO {p} RENT", "STANDING ORDER {p}"],
        "cash": ["CASH WITHDRAWAL {c}", "LINK ATM {c}"],
        "transfer_out": ["FPO {p} {r}", "FASTER PAYMENT TO {p}"],
        "cheque": ["CHEQUE {n}"],
        "fee": ["MONTHLY ACCOUNT FEE", "PACKAGED ACCOUNT FEE"],
        "od_interest": ["OVERDRAFT INTEREST", "ARRANGED OVERDRAFT INTEREST"],
        "interest": ["INTEREST PAID", "GROSS INTEREST"],
    },
    "US": {
        "salary": ["DIRECT DEP {e} PAYROLL", "ACH CREDIT {e} PAYROLL PPD"],
        "transfer_in": ["ZELLE FROM {p}", "ONLINE TRANSFER FROM {p}"],
        "refund": ["{m} REFUND"],
        "card": ["POS PURCHASE {m} {c}", "DEBIT CARD {m} {c}"],
        "bill": ["ACH DEBIT {b} BILL PAY", "{b} AUTOPAY"],
        "rent": ["BILL PAY {p} RENT"],
        "cash": ["ATM WITHDRAWAL {c}", "NON-BANK ATM {c}"],
        "transfer_out": ["ZELLE TO {p}", "ONLINE TRANSFER TO {p}"],
        "cheque": ["CHECK {n}"],
        "fee": ["MONTHLY SERVICE FEE", "MAINTENANCE FEE"],
        "od_interest": ["OVERDRAFT LINE INTEREST"],
        "interest": ["INTEREST PAYMENT", "INTEREST EARNED"],
    },
    "DE": {
        "salary": ["GEHALT {e}", "LOHN/GEHALT {e}"],
        "transfer_in": ["GUTSCHRIFT {p}", "UEBERWEISUNG VON {p}"],
        "refund": ["RUECKERSTATTUNG {m}"],
        "card": ["KARTENZAHLUNG {m} {c}", "GIROCARD {m} {c}"],
        "bill": ["SEPA-LASTSCHRIFT {b}", "LASTSCHRIFT {b}"],
        "rent": ["DAUERAUFTRAG MIETE {p}"],
        "cash": ["BARGELDAUSZAHLUNG GA {c}", "GELDAUTOMAT {c}"],
        "transfer_out": ["UEBERWEISUNG AN {p}", "ONLINE-UEBERWEISUNG {p}"],
        "cheque": [],
        "fee": ["KONTOFUEHRUNGSENTGELT", "ENTGELT KONTOFUEHRUNG"],
        "od_interest": ["SOLLZINSEN", "DISPOZINSEN"],
        "interest": ["HABENZINSEN", "ZINSGUTSCHRIFT"],
    },
    "FR": {
        "salary": ["VIR SEPA RECU /DE {e} /MOTIF SALAIRE", "VIREMENT SALAIRE {e}"],
        "transfer_in": ["VIR INST RECU {p}", "VIR SEPA RECU /DE {p}"],
        "refund": ["AVOIR CB {m}"],
        "card": ["CB {m} {c}", "PAIEMENT CB {m}"],
        "bill": ["PRLV SEPA {b}"],
        "rent": ["VIR PERMANENT LOYER {p}"],
        "cash": ["RETRAIT DAB {c}"],
        "transfer_out": ["VIR INST EMIS {p}", "VIR SEPA EMIS /A {p}"],
        "cheque": ["CHEQUE N {n}"],
        "fee": ["COTISATION CARTE", "FRAIS TENUE DE COMPTE"],
        "od_interest": ["INTERETS DEBITEURS"],
        "interest": ["INTERETS CREDITEURS", "INTERETS ACQUIS"],
    },
    "NL": {
        "salary": ["SALARIS {e}", "SEPA OVERBOEKING {e} SALARIS"],
        "transfer_in": ["SEPA OVERBOEKING VAN {p}", "TIKKIE {p}"],
        "refund": ["TERUGBOEKING {m}"],
        "card": ["BEA BETAALPAS {m} {c}", "APPLE PAY {m} {c}"],
        "bill": ["SEPA INCASSO {b}"],
        "rent": ["PERIODIEKE OVERB HUUR {p}"],
        "cash": ["GEA GELDAUTOMAAT {c}"],
        "transfer_out": ["SEPA OVERBOEKING AAN {p}", "IDEAL BETALING {m}"],
        "cheque": [],
        "fee": ["KOSTEN BETAALPAKKET"],
        "od_interest": ["DEBETRENTE"],
        "interest": ["CREDITRENTE", "RENTE"],
    },
    "IN": {
        "salary": ["NEFT CR-{e}-SALARY", "SALARY CREDIT {e}"],
        "transfer_in": ["UPI/{u}/{p}/RECEIVED", "IMPS/{u}/{p}"],
        "refund": ["UPI/{u}/REFUND/{m}"],
        "card": ["POS {m} {c}", "UPI/{u}/{m}/PAY"],
        "bill": ["ACH D- {b}", "BILLPAY {b}"],
        "rent": ["UPI/{u}/{p}/RENT"],
        "cash": ["ATM WDL {c}", "NWD-ATM {c}"],
        "transfer_out": ["UPI/{u}/{p}/SENT", "NEFT DR-{p}"],
        "cheque": ["CHQ PAID {n} {p}"],
        "fee": ["SMS ALERT CHARGES", "DEBIT CARD ANNUAL FEE"],
        "od_interest": ["OD INTEREST"],
        "interest": ["INT.PD", "SB INTEREST CREDIT", "CREDIT INTEREST"],
    },
    "CA": {
        "salary": ["PAYROLL DEP {e}", "DIRECT DEPOSIT {e}"],
        "transfer_in": ["E-TRANSFER RECEIVED {p}", "INTERAC E-TRF FROM {p}"],
        "refund": ["REFUND {m}"],
        "card": ["INTERAC PURCHASE {m}", "DEBIT {m} {c}"],
        "bill": ["PRE-AUTH DEBIT {b}", "BILL PAYMENT {b}"],
        "rent": ["E-TRANSFER SENT {p} RENT"],
        "cash": ["ATM WITHDRAWAL {c}"],
        "transfer_out": ["E-TRANSFER SENT {p}", "INTERAC E-TRF TO {p}"],
        "cheque": ["CHEQUE #{n}"],
        "fee": ["MONTHLY FEE", "PLAN FEE"],
        "od_interest": ["OVERDRAFT INTEREST"],
        "interest": ["INTEREST PAID", "INTEREST"],
    },
    "AU": {
        "salary": ["SALARY {e}", "PAY/SALARY FROM {e}"],
        "transfer_in": ["OSKO PAYMENT FROM {p}", "TRANSFER FROM {p}"],
        "refund": ["REFUND {m}"],
        "card": ["EFTPOS {m} {c}", "VISA PURCHASE {m} {c}"],
        "bill": ["DIRECT DEBIT {b}", "BPAY {b}"],
        "rent": ["TRANSFER TO {p} RENT"],
        "cash": ["ATM WITHDRAWAL {c}"],
        "transfer_out": ["OSKO PAYMENT TO {p}", "TRANSFER TO {p}"],
        "cheque": [],
        "fee": ["ACCOUNT FEE", "MONTHLY ACCOUNT FEE"],
        "od_interest": ["OVERDRAFT INTEREST"],
        "interest": ["CREDIT INTEREST", "INTEREST CREDIT"],
    },
    "SG": {
        "salary": ["GIRO - SALARY {e}", "SALARY {e}"],
        "transfer_in": ["PAYNOW TRANSFER FROM {p}", "FAST PAYMENT FROM {p}"],
        "refund": ["REFUND {m}"],
        "card": ["NETS {m}", "DEBIT CARD {m} SI SGP"],
        "bill": ["GIRO {b}", "BILL PAYMENT {b}"],
        "rent": ["PAYNOW TO {p} RENT"],
        "cash": ["ATM CASH WITHDRAWAL {c}"],
        "transfer_out": ["PAYNOW TRANSFER TO {p}", "FAST PAYMENT TO {p}"],
        "cheque": [],
        "fee": ["FALL BELOW FEE", "SERVICE CHARGE"],
        "od_interest": ["OVERDRAFT INTEREST"],
        "interest": ["INTEREST CREDIT", "INTEREST EARNED"],
    },
}
_SAVINGS_TX = {"sav_in": ["TRANSFER FROM {a}", "STANDING ORDER FROM {a}"], "sav_out": ["TRANSFER TO {a}"]}
_REFS = ["RENT SHARE", "DINNER", "THANKS", "BILLS", "HOLIDAY", "GIFT", "TICKETS", "SPLIT", "LOAN REPAY"]
_ROUTING_LABEL = {
    "UK": ("Sort code", "Sort Code", "S/C"),
    "US": ("Routing number", "ABA routing number", "Routing (ABA)"),
    "CA": ("Transit number", "Branch transit", "Transit no."),
    "AU": ("BSB", "BSB number"),
    "IN": ("IFSC", "IFSC Code", "RTGS/NEFT IFSC"),
    "DE": ("BLZ", "Bank code (BLZ)", "Bankleitzahl"),
}
_ACCOUNT_LABEL = {
    "DE": ("Account no.", "Kontonummer", "Konto-Nr."),
    "FR": ("Account no.", "N° de compte", "Compte n°"),
    "IN": ("Account No", "A/c No.", "Account Number"),
    "US": ("Account number", "Account Number", "Acct #"),
}
_CUSTOMER_LABEL = {
    "IN": ("Cust ID", "Customer ID"),
    "DE": ("Customer no.", "Kundennummer"),
    "FR": ("Client no.", "N° client"),
}
_CUSTOMER_PATTERN = {
    "IN": "999999999",
    "DE": "999 999 999",
    "FR": "99999999",
    "NL": "99999999",
    "SG": "C9999999",
    "UK": "9999999999",
    "US": "AA-9999999",
    "CA": "9999-999",
    "AU": "99999999",
}
_SHORT_STYLES = {
    "US": ("us_slash", "us_mon"),
    "CA": ("us_slash", "us_mon"),
    "DE": ("dotted",),
    "FR": ("eu_slash",),
    "NL": ("eu_dash",),
}
_FULL_STYLE = {"US": "us", "CA": "iso", "DE": "dotted", "FR": "eu", "NL": "iso"}
# deposit protection wording differs per layout so train and eval share no sentences
_PROTECTION_PAPER = {
    "UK": "Your eligible deposits are protected by the Financial Services Compensation Scheme (FSCS).",
    "US": "Member FDIC. Equal Housing Lender.",
    "DE": "Deposits are protected by the statutory deposit guarantee scheme (Einlagensicherung).",
    "FR": "Your deposits are covered by the Fonds de Garantie des Dépôts et de Résolution (FGDR).",
    "NL": "Your deposits are covered by the Dutch deposit guarantee scheme (DGS).",
    "IN": "Deposits are insured by DICGC up to the limit specified by the Reserve Bank of India.",
    "CA": "Eligible deposits are protected by the Canada Deposit Insurance Corporation (CDIC).",
    "AU": "Deposits may be protected under the Australian Government's Financial Claims Scheme.",
    "SG": "Singapore dollar deposits of non-bank depositors are insured by the Singapore Deposit Insurance "
    "Corporation (SDIC).",
}
_PROTECTION_SHEET = {
    "UK": "FSCS: compensation cover applies to eligible deposits held with us.",
    "US": "FDIC insurance applies up to the standard maximum deposit insurance amount.",
    "DE": "Deposit guarantee: see the depositor information sheet (Informationsbogen für den Einleger).",
    "FR": "Garantie des dépôts: voir le formulaire d'information du FGDR.",
    "NL": "Depositogarantiestelsel: zie het informatieblad voor deposanten.",
    "IN": "DICGC cover: please refer to the bank's website for current insurance limits.",
    "CA": "CDIC coverage information is available at every branch.",
    "AU": "Financial Claims Scheme information is available on request.",
    "SG": "SDIC deposit insurance scheme information is available on request.",
}


# ---------- small helpers ----------


def _add_month(d: dt.date) -> dt.date:
    y, m = divmod(d.month, 12)
    return dt.date(d.year + y, m + 1, d.day)


def _plain(c: V.Country, cents: int) -> str:
    return V.money_text(cents / 100, c, plain=True)


def _wrap_for(c: V.Country, style: str) -> tuple[str, str]:
    return {
        "symbol": (c.symbol, ""),
        "code_prefix": (c.currency + " ", ""),
        "code_suffix": ("", " " + c.currency),
        "eu_suffix": ("", " €"),
        "fr_suffix": ("", " €"),
        "eu_prefix": ("€ ", ""),
        "code_prefix_eu": ("EUR ", ""),
        "eu_suffix_code": ("", " EUR"),
        "inr_symbol": ("₹", ""),
        "inr_rs": ("Rs. ", ""),
        "inr_code": ("INR ", ""),
        "ca_symbol": ("C$", ""),
        "au_symbol": ("A$", ""),
        "sg_symbol": ("S$", ""),
    }[style]


def _cash(r: Record, text: str) -> str:
    """An amount's text (marked or not) with the document's currency sign or code around it."""
    pre, suf = r.context["wrap"]
    return f"{pre}{text}{suf}"


def _amt(r: Record, cents: int, signed: bool = False) -> str:
    c = r.context["country"]
    text = _plain(c, abs(cents))
    if signed:
        return ("-" if cents < 0 else "+") + text
    return ("-" if cents < 0 else "") + text


def _bal(r: Record, cents: int) -> str:
    """A running balance; overdrawn balances read as UK/IN banks print them."""
    c = r.context["country"]
    if cents >= 0:
        return _plain(c, cents)
    return (
        f"{_plain(c, -cents)} {'OD' if c.code == 'UK' else 'DR'}"
        if c.code in ("UK", "IN")
        else "-" + _plain(c, -cents)
    )


def _short(r: Record, d: dt.date) -> str:
    mon = V.MONTHS[d.month - 1][:3]
    return {
        "us_slash": f"{d.month:02d}/{d.day:02d}",
        "us_mon": f"{mon} {d.day:02d}",
        "eu_mon": f"{d.day:02d} {mon}",
        "eu_slash": f"{d.day:02d}/{d.month:02d}",
        "dotted": f"{d.day:02d}.{d.month:02d}.",
        "eu_dash": f"{d.day:02d}-{d.month:02d}",
    }[r.context["short_style"]]


def _full(r: Record, d: dt.date) -> str:
    return {
        "us": f"{d.month:02d}/{d.day:02d}/{d.year}",
        "eu": f"{d.day:02d}/{d.month:02d}/{d.year}",
        "dotted": f"{d.day:02d}.{d.month:02d}.{d.year}",
        "iso": d.isoformat(),
    }[r.context["full_style"]]


def _iban(cc: str, bban: str) -> str:
    country = "GB" if cc == "UK" else cc
    digits = "".join(str(int(ch, 36)) for ch in bban + country + "00")
    raw = f"{country}{98 - int(digits) % 97:02d}{bban}"
    return " ".join(raw[i : i + 4] for i in range(0, len(raw), 4))


def _aba(rng: random.Random) -> str:
    d = [int(x) for x in f"{rng.choice([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 21, 22, 26, 31, 32]):02d}"]
    d += [rng.randint(0, 9) for _ in range(6)]
    s = 3 * (d[0] + d[3] + d[6]) + 7 * (d[1] + d[4] + d[7]) + d[2] + d[5]
    return "".join(map(str, d + [(10 - s % 10) % 10]))


def _hotline(rng: random.Random, c: V.Country) -> str:
    d = lambda n: V.ident(rng, "9" * n)  # noqa: E731
    return {
        "US": f"1-{rng.choice(['800', '866', '877', '888'])}-{d(3)}-{d(4)}",
        "CA": f"1-{rng.choice(['800', '866', '888'])}-{d(3)}-{d(4)}",
        "UK": f"0{rng.choice(['345', '300', '800'])} {d(3)} {d(4)}",
        "DE": (lambda area: rng.choice([f"+49 {area} {d(3)} {d(4)}", f"0{area} {d(3)}-{d(4)}"]))(
            rng.choice(["30", "40", "69", "89", "221", "211", "711", "341"])
        ),
        "FR": f"09 69 {d(2)} {d(2)} {d(2)}",
        "NL": rng.choice([f"020 {d(3)} {d(4)}", f"+31 {rng.randint(10, 79)} {d(3)} {d(4)}"]),
        "IN": rng.choice([f"1800 {d(3)} {d(4)}", f"1860 {d(3)} {d(4)}", f"+91 22 {d(4)} {d(4)}"]),
        "AU": rng.choice([f"13 {d(2)} {d(2)}", f"1300 {d(3)} {d(3)}"]),
        "SG": rng.choice([f"1800 {d(3)} {d(4)}", f"+65 6{d(3)} {d(4)}"]),
    }[c.code]


def _grid(headers: list[str], rows: list[list[str]], right: tuple[int, ...]) -> list[str]:
    """Columns separated by two spaces: text columns left-aligned, the `right` (amount) columns right-aligned."""
    widths = [max([len(h)] + [vlen(row[i]) for row in rows]) for i, h in enumerate(headers)]

    def line(cells: list[str]) -> str:
        return "  ".join(pad(cell, widths[i], right=i in right) for i, cell in enumerate(cells)).rstrip()

    return [line(headers), "-" * (sum(widths) + 2 * (len(widths) - 1))] + [line(row) for row in rows]


def _clash(decoy: int, field: int, cc: str) -> bool:
    """A printed decoy amount that reads as the field's amount: equal, or (French space grouping) ending in it, as
    "3 827,84" ends in the token "827,84"."""
    if decoy == field:
        return True
    return cc == "FR" and field < 100000 and decoy > field and (decoy - field) % 100000 == 0


def _labeled(label: str, marked: str, block: bool) -> list[str]:
    return [f"{label}:", marked] if block else [f"{label}: {marked}"]


def _groups(txs: list[dict]) -> list[tuple[str, list[dict]]]:
    """Debit groups as a US-style statement sections them (empty groups left out)."""
    names = [
        ("cheques", ("cheque",)),
        ("card", ("card", "cash")),
        ("electronic", ("bill", "rent", "transfer_out", "sav_out")),
        ("fees", ("fee", "od_interest")),
    ]
    out = []
    for name, cats in names:
        rows = [t for t in txs if t["cat"] in cats]
        if rows:
            out.append((name, rows))
    return out


# ---------- sampling ----------


def _slug(s: str) -> str:
    s = s.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), ("é", "e"), ("è", "e"), ("ç", "c")):
        s = s.replace(a, b)
    return "".join(ch for ch in s if ch.isalnum())


def _bank(rng: random.Random, c: V.Country) -> tuple[str, str, str, str]:
    """Name, four-letter bank code (for BIC and IBAN), the name's distinctive word, and the bank's web site."""
    a = rng.choice(V.COMPANY_A)
    form = rng.choice(_BANK_FORMS[c.code])
    city = rng.choice(_BANK_CITY.get(c.code, ["x"]))
    name = form.format(a=a, city=city)
    stem = a if "{a}" in form else form.split()[0]
    code = "".join(ch for ch in stem.upper() if "A" <= ch <= "Z")[:4].ljust(4, "X")
    host = f"{_slug(a)}{rng.choice(['', 'bank', '-bank'])}" if "{a}" in form else f"{_slug(stem)}-{_slug(city)}"
    return name, code, stem, f"www.{host}.{_TLD[c.code]}"


def _draw(
    rng: random.Random,
    c: V.Country,
    profile: str,
    start: dt.date,
    end: dt.date,
    od: int,
    rate: float | None,
    names: dict,
) -> tuple[int, list[dict]] | None:
    """Opening balance and transactions (strictly inside the period), or None if this draw breaks a constraint."""
    scale = _SCALE[c.currency]
    inner = (end - start).days - 1
    tx = _TX[c.code]
    billers = rng.sample(_BILLERS[c.code], len(_BILLERS[c.code]))

    def day(lo: int = 1, hi: int | None = None) -> dt.date:
        return start + dt.timedelta(days=rng.randint(lo, hi or inner))

    def amt(lo: float, hi: float) -> int:
        return round(rng.uniform(lo, hi) * scale * 100)

    def text(cat: str) -> str:
        options = tx.get(cat) or _SAVINGS_TX.get(cat) or []
        return rng.choice(options).format(
            e=names["employer"],
            p=rng.choice(names["people"]),
            m=rng.choice(_MERCHANTS[c.code]),
            b=(billers.pop() if cat == "bill" else billers[0]).format(c=rng.choice(_CITIES[c.code])),
            c=rng.choice(_CITIES[c.code]),
            r=rng.choice(_REFS),
            n=V.ident(rng, "000999") if c.code != "US" else str(rng.randint(1001, 1499)),
            u=V.ident(rng, "999999999999"),
            a=names["other_account"],
        )

    items: list[tuple[dt.date, str, int]] = []
    if profile == "everyday":
        pay = amt(1800, 6500)
        if c.code in ("US", "CA", "AU") and rng.random() < 0.5 and inner > 16:
            d1 = day(1, inner - 14)
            items += [(d1, "salary", pay), (d1 + dt.timedelta(days=14), "salary", pay)]
        else:
            items.append((day(), "salary", pay))
        for _ in range(rng.choice([0, 0, 1, 1, 2])):
            items.append((day(), "transfer_in", amt(20, 600)))
        if rng.random() < 0.3:
            items.append((day(), "refund", amt(5, 150)))
        for _ in range(rng.randint(3, 7)):
            items.append((day(), "card", -amt(3, 160)))
        for _ in range(rng.randint(2, 3)):
            items.append((day(), "bill", -amt(15, 220)))
        if rng.random() < 0.6:
            items.append((day(1, min(inner, 6)), "rent", -amt(700, 2400)))
        for _ in range(rng.choice([0, 1, 1, 2])):
            items.append((day(), "cash", -rng.choice(_CASH[c.currency]) * 100))
        for _ in range(rng.choice([0, 0, 1, 2])):
            items.append((day(), "transfer_out", -amt(10, 450)))
        if tx["cheque"] and rng.random() < 0.25:
            items.append((day(), "cheque", -amt(25, 900)))
        if rng.random() < 0.4:
            items.append((start + dt.timedelta(days=inner), "fee", -round(rng.choice(_FEES[c.currency]) * 100)))
        opening = amt(200, 6000)
    else:
        for _ in range(rng.randint(2, 4)):
            items.append((day(), "sav_in", amt(50, 1500)))
        if rng.random() < 0.4:
            for _ in range(rng.randint(2, 3)):
                items.append((day(), "sav_out", -amt(50, 800)))
        opening = amt(1000, 25000)
    items.sort(key=lambda t: t[0])

    floor = -round(od * 0.9) if od else round(5 * scale * 100)
    bal, rows, low = opening, [], opening
    for d, cat, cents in items:
        if cents < 0 and bal + cents < floor:
            room = bal - floor
            if room < 500 or cat in ("fee", "rent"):
                continue
            cents = -round(room * rng.uniform(0.3, 0.8))
        bal += cents
        low = min(low, bal)
        rows.append({"date": d, "cat": cat, "cents": cents})
    last = start + dt.timedelta(days=inner)
    if od and low < 0:
        charge = max(50, round(-low * rng.uniform(0.01, 0.02)))
        bal -= charge
        rows.append({"date": last, "cat": "od_interest", "cents": -charge})
    if rate is not None:
        interest = max(1, round(max(bal, 0) * rate / 1200))
        bal += interest
        rows.append({"date": last, "cat": "interest", "cents": interest})
    credits = [t for t in rows if t["cents"] > 0]
    debits = [t for t in rows if t["cents"] < 0]
    if len(credits) < 2 or len(debits) == 1 or bal < round(10 * scale * 100):
        return None
    run = opening
    for t in rows:
        run += t["cents"]
        t["bal"] = run
        t["desc"] = text(t["cat"])
    return opening, rows


def sample(rng: random.Random) -> Record:
    c = V.pick_country(rng)
    cc = c.code
    p = _P[cc]
    date_style = rng.choice(c.date_styles)
    kind = "savings" if rng.random() < (0.75 if cc == "IN" else 0.28) else "checking"
    profile = "saver" if kind == "savings" and cc != "IN" else "everyday"
    v: dict[str, Value] = {}

    def date(d: dt.date) -> Value:
        return Value(d.isoformat(), V.fmt_date(d, date_style))

    def money(cents: int) -> Value:
        return Value(round(cents / 100, 2), _plain(c, cents))

    bank, code, stem, website = _bank(rng, c)
    v["bank_name"] = Value(bank, bank)
    holder = V.person_name(rng)
    first, last = holder.split(" ", 1)
    form = rng.random()
    if cc in ("UK", "IN", "SG", "AU") and form < 0.2:
        surface = f"{first[0]} {last}".upper()
        v["account_holder"] = Value(surface, surface)
    else:
        surface = holder.upper() if form < 0.55 else holder
        v["account_holder"] = Value(surface, surface)  # string gold is the text as printed
    holder_addr = V.address(rng, c)
    holder_block = rng.random() < 0.6
    if rng.random() < 0.8:
        v["account_holder_address"] = Value(", ".join(holder_addr), ("\n" if holder_block else ", ").join(holder_addr))
    if rng.random() < p["cust"]:
        cust = V.ident(rng, _CUSTOMER_PATTERN[cc])
        v["customer_number"] = Value(cust, cust)

    # account identifiers, consistent with each other (the IBAN embeds the domestic numbers)
    acct = {
        "UK": "99999999",
        "US": rng.choice(["999999999", "9999999999", "999999999999"]),
        "DE": "9999999999",
        "FR": "99999999999",
        "NL": "9999999999",
        "CA": "9999999",
        "IN": rng.choice(["99999999999", "999999999999", "99999999999999"]),
        "AU": rng.choice(["9999 9999", "999999999", "99-999-9999"]),
        "SG": rng.choice(["999-999999-9", "999-99999-9", "999-9-999999"]),
    }[cc]
    number = V.ident(rng, acct)
    shown = number
    if rng.random() < p["mask"]:
        shown = rng.choice(["XXXXXX", "******", "XXXX-XXXX-"]) + number[-4:]
    v["account_number"] = Value(shown, shown)
    routing = None
    if cc == "UK":
        sort = V.ident(rng, "999999")
        routing = f"{sort[:2]}-{sort[2:4]}-{sort[4:]}"
        bban = code + sort + number
    elif cc == "DE":
        blz = str(rng.randint(10000000, 89999999))
        routing = rng.choice([blz, f"{blz[:3]} {blz[3:6]} {blz[6:]}"])
        bban = blz + number
    elif cc == "FR":
        bank5, branch5 = V.ident(rng, "99999"), V.ident(rng, "99999")
        key = 97 - (89 * int(bank5) + 15 * int(branch5) + 3 * int(number)) % 97
        bban = f"{bank5}{branch5}{number}{key:02d}"
    elif cc == "NL":
        bban = code + number
    elif cc == "US":
        routing = _aba(rng)
    elif cc == "CA":
        routing = V.ident(rng, "99999")
    elif cc == "AU":
        routing = f"{rng.choice(['06', '03', '08', '01', '73'])}{V.ident(rng, '9')}-{V.ident(rng, '999')}"
    elif cc == "IN":
        routing = f"{code}0{V.ident(rng, '999999')}"
    if routing and rng.random() < p["routing"]:
        v["sort_code_or_routing"] = Value(routing, routing)
    has_iban = rng.random() < p["iban"]
    if has_iban:
        iban = _iban(cc, bban)
        v["iban"] = Value(iban, iban)
    if (has_iban or cc not in ("UK", "DE", "FR", "NL")) and rng.random() < p["bic"]:
        bic = code + ("GB" if cc == "UK" else cc) + rng.choice(["2L", "22", "FF", "PP", "MM", "XX", "BB", "3X"])
        bic += rng.choice(["", "", "XXX", V.ident(rng, "999")])
        v["bic"] = Value(bic, bic)
    acct_type = rng.choice(_ACCOUNT_TYPES[kind][cc])
    v["account_type"] = Value(kind, acct_type)

    # period: a month starting on the cycle day; the statement is produced on or shortly after its last day
    while True:
        y = rng.randint(2023, 2026)
        start = dt.date(y, rng.randint(1, 12 if y < 2026 else 9), 1 if rng.random() < 0.6 else rng.randint(2, 28))
        end = _add_month(start) - dt.timedelta(days=1)
        if end <= dt.date(2026, 11, 20):
            break
    if date_style in ("slash_us", "slash_eu") and min(start.day, end.day) <= 12:
        date_style = "long_us" if date_style == "slash_us" else "long_eu"  # one format across the period range
    v["statement_period_start"] = date(start)
    v["statement_period_end"] = date(end)
    if rng.random() < 0.75:
        v["statement_date"] = date(end + dt.timedelta(days=rng.choice([0, 0, 1, 2, 3, 5])))
    if rng.random() < p["stno"]:
        n = start.month if cc in ("DE", "FR") and rng.random() < 0.6 else rng.randint(2, 320)
        v["statement_number"] = Value(n, str(n))

    od = 0
    if kind == "checking" and rng.random() < p["od"]:
        od = rng.choice(_OD[c.currency]) * 100
    if kind == "savings" and profile == "saver":
        rate = rng.uniform(1.5, 4.6) if rng.random() < 0.85 else None
    else:
        chance = (0.4 if kind == "savings" else 0.0) if cc == "IN" else {"UK": 0.12, "US": 0.25}.get(cc, 0.08)
        rate = rng.uniform(0.05, 3.5 if cc == "IN" else 1.0) if rng.random() < chance else None
    people = []
    while len(people) < 4:
        person = V.person_name(rng)
        if person != holder and person.split(" ", 1)[1] != last:
            people.append(person.upper())
    employer = V.company_name(rng, c)
    while employer.split(" ")[0] == stem:
        employer = V.company_name(rng, c)
    other = V.ident(rng, acct.replace("A", "9"))
    names = {
        "employer": employer.upper(),
        "people": people,
        "other_account": f"{rng.choice(['A/C', 'ACCOUNT', 'ACCT'])} {other if other != number else other[::-1]}",
    }
    for _ in range(200):
        drawn = _draw(rng, c, profile, start, end, od, rate, names)
        if drawn is None:
            continue
        opening, txs = drawn
        credits = sum(t["cents"] for t in txs if t["cents"] > 0)
        debits = -sum(t["cents"] for t in txs if t["cents"] < 0)
        closing = txs[-1]["bal"]
        interest = next((t["cents"] for t in txs if t["cat"] == "interest"), None)
        field_vals = [opening, closing, credits, debits] + ([od] if od else []) + ([interest] if interest else [])
        # no other printed amount may equal a field's amount, so the only matching line is the one that states it
        decoys = [abs(t["cents"]) for t in txs if t["cat"] != "interest"] + [t["bal"] for t in txs[:-1]]
        groups = _groups(txs)
        if len(groups) > 1:
            decoys += [-sum(t["cents"] for t in rows) for _, rows in groups]
        if od and cc != "FR":
            decoys.append(closing + od)
        if len(set(field_vals)) == len(field_vals) and not any(_clash(d, f, cc) for d in decoys for f in field_vals):
            break
    else:  # pragma: no cover - the draw above practically always succeeds
        raise RuntimeError("bank_statement: no consistent transaction draw")
    v["opening_balance"] = money(opening)
    v["closing_balance"] = money(closing)
    v["total_credits"] = money(credits)
    v["total_debits"] = money(debits)
    if od:
        v["overdraft_limit"] = money(od)
    if interest:
        v["interest_paid"] = money(interest)
    for t in txs:
        t["interest"] = t["cat"] == "interest"

    branch_block = rng.random() < 0.5
    if rng.random() < p["branch"]:
        b_addr = V.address(rng, c)
        for _ in range(60):
            if (
                "{a}" in bank
                or stem not in ("Sparkasse", "Volksbank", "Caisse")
                or bank.split()[-1] in b_addr[-1]
                or bank.split()[-2] in b_addr[-1]
            ):
                break
            b_addr = V.address(rng, c)
        v["branch_address"] = Value(", ".join(b_addr), ("\n" if branch_block else ", ").join(b_addr))
    service = _hotline(rng, c)
    if rng.random() < 0.8:
        v["customer_service_phone"] = Value(service, service)
    lost = _hotline(rng, c)
    while lost == service:
        lost = _hotline(rng, c)
    if profile == "saver" and rng.random() < 0.7:
        lost = None

    reg = None
    if cc in ("UK", "IN", "FR") and rng.random() < 0.7:
        reg = ", ".join(V.address(rng, c))
    ytd_interest = round(interest * rng.uniform(2.3, 11.5)) if interest else None
    while ytd_interest is not None and any(_clash(ytd_interest, f, cc) for f in field_vals):
        ytd_interest += 1
    ctx = {
        "country": c,
        "wrap": _wrap_for(c, rng.choice(c.money_styles)),
        "date_style": date_style,
        "short_style": rng.choice(_SHORT_STYLES.get(cc, ("eu_mon", "eu_slash"))),
        "full_style": _FULL_STYLE.get(cc, rng.choice(["eu", "iso"])),
        "txs": txs,
        "holder_block": holder_block,
        "branch_block": branch_block,
        "lost_phone": lost,
        "prev_end": V.fmt_date(start - dt.timedelta(days=1), date_style),
        "reg_office": reg,
        "reg_no": (
            f"L{V.ident(rng, '99999')}{rng.choice(['MH', 'KA', 'TN', 'DL', 'WB', 'GJ'])}"
            f"{rng.randint(1935, 2005)}PLC{V.ident(rng, '999999')}"
        )
        if cc == "IN"
        else V.ident(rng, {"UK": "99999999", "FR": "999 999 999"}.get(cc, "9999999")),
        "website": website,
        "rate": f"{rate:.2f}%" if rate is not None else None,
        "ytd_interest": ytd_interest,
        "available": closing + od if od and cc != "FR" else None,
        "year": end.year,
        "mail_box": (f"P.O. Box {V.ident(rng, '99999')}, " + V.address(rng, c)[-1]) if cc == "US" else None,
    }
    return Record(v, ctx)


# ---------- pieces shared by the layouts ----------


def _routing_label(r: Record, rng: random.Random) -> str:
    return pick(rng, *_ROUTING_LABEL[r.context["country"].code])


def _account_label(r: Record, rng: random.Random) -> str:
    return pick(rng, *_ACCOUNT_LABEL.get(r.context["country"].code, ("Account number", "Account No.")))


def _customer_label(r: Record, rng: random.Random) -> str:
    return pick(rng, *_CUSTOMER_LABEL.get(r.context["country"].code, ("Customer number", "Customer ID")))


def _identifier_pairs(r: Record, rng: random.Random) -> list[tuple[str, str]]:
    pairs = [(_account_label(r, rng), r.m("account_number"))]
    if r.has("sort_code_or_routing"):
        pairs.append((_routing_label(r, rng), r.m("sort_code_or_routing")))
    if r.has("iban"):
        pairs.append(("IBAN", r.m("iban")))
    if r.has("bic"):
        pairs.append((pick(rng, "BIC", "SWIFT/BIC", "BIC/SWIFT"), r.m("bic")))
    if r.has("customer_number"):
        pairs.append((_customer_label(r, rng), r.m("customer_number")))
    return pairs


def _tx_amount(r: Record, t: dict) -> str:
    return r.m("interest_paid") if t["interest"] else _plain(r.context["country"], abs(t["cents"]))


def _overdraft_label(r: Record, rng: random.Random) -> str:
    cc = r.context["country"].code
    if cc == "US":
        return pick(rng, "Overdraft line of credit", "Overdraft protection limit")
    if cc == "DE":
        return pick(rng, "Dispositionskredit (overdraft limit)", "Arranged overdraft limit")
    if cc == "FR":
        return pick(rng, "Autorisation de découvert", "Agreed overdraft")
    return pick(rng, "Arranged overdraft limit", "Overdraft limit", "Agreed overdraft")


# ---------- train layouts ----------


def branch_paper(r: Record, rng: random.Random) -> str:
    """A posted paper statement: address window, summary box, running-balance table, regulatory footer."""
    x, c = r.context, r.context["country"]
    out = [r.m("bank_name")]
    if r.has("branch_address"):
        out += _labeled(pick(rng, "Your branch", "Branch", "Home branch"), r.m("branch_address"), x["branch_block"])
    out += ["", r.m("account_holder")]
    if r.has("account_holder_address"):
        out.append(r.m("account_holder_address"))
    out += ["", f"{r.m('account_type')} - {pick(rng, 'Statement', 'Statement of account', 'Your statement')}"]
    meta = []
    if r.has("statement_date"):
        meta.append((pick(rng, "Statement date", "Date of statement", "Issued"), r.m("statement_date")))
    if r.has("statement_number"):
        meta.append((pick(rng, "Statement number", "Sheet number", "Statement no."), r.m("statement_number")))
    meta.append(
        (
            pick(rng, "Statement period", "Period", "For the period"),
            f"{r.m('statement_period_start')} {pick(rng, 'to', '-', 'until')} {r.m('statement_period_end')}",
        )
    )
    out += kv_lines(rng, meta + _identifier_pairs(r, rng)) + ["", pick(rng, "Account summary", "Your account summary")]
    summary = [
        (pick(rng, "Opening balance", "Balance brought forward", "Start balance"), _cash(r, r.m("opening_balance"))),
        (pick(rng, "Money in", "Total paid in", "Payments in"), _cash(r, r.m("total_credits"))),
        (pick(rng, "Money out", "Total paid out", "Payments out"), _cash(r, r.m("total_debits"))),
        (pick(rng, "Closing balance", "Balance carried forward", "End balance"), _cash(r, r.m("closing_balance"))),
    ]
    if r.has("overdraft_limit"):
        summary.append((_overdraft_label(r, rng), _cash(r, r.m("overdraft_limit"))))
    if r.has("interest_paid") and rng.random() < 0.5:
        summary.append(
            (pick(rng, "Interest paid this period", "Credit interest paid"), _cash(r, r.m("interest_paid")))
        )
        summary.append(
            (
                pick(rng, "Interest paid this tax year", "Interest paid year to date"),
                _cash(r, _plain(c, x["ytd_interest"])),
            )
        )
    # no wide gap between a label and its amount, so the stating line keeps its label
    out += kv_lines(rng, summary, style=rng.choice(["dots", "colon"]))
    if x["rate"]:
        out.append(f"{pick(rng, 'Interest rate', 'Your interest rate')}: {x['rate']} {pick(rng, 'AER', 'gross p.a.')}")
    out.append("")
    rows = [["", pick(rng, "BALANCE BROUGHT FORWARD", "Balance brought forward"), "", "", r.m("opening_balance")]]
    for i, t in enumerate(x["txs"]):
        balance = r.m("closing_balance") if i == len(x["txs"]) - 1 else _bal(r, t["bal"])
        amount = _tx_amount(r, t)
        rows.append(
            [
                _short(r, t["date"]),
                t["desc"],
                amount if t["cents"] < 0 else "",
                amount if t["cents"] > 0 else "",
                balance,
            ]
        )
    rows.append(["", pick(rng, "BALANCE CARRIED FORWARD", "Balance carried forward"), "", "", r.m("closing_balance")])
    headers = [
        "Date",
        pick(rng, "Description", "Details", "Payment type and details"),
        pick(rng, "Paid out", "Money out", "Withdrawals"),
        pick(rng, "Paid in", "Money in", "Deposits"),
        pick(rng, "Balance", f"Balance ({c.currency})"),
    ]
    if rng.random() < 0.7:
        out += _grid(headers, rows, right=(2, 3, 4)) + [""]
    else:
        out += table(rng, headers, rows, style="pipe") + [""]
    if r.has("customer_service_phone"):
        out.append(
            f"{pick(rng, 'Call us on', 'Telephone banking', 'Customer services')}: {r.m('customer_service_phone')}"
        )
    if x["lost_phone"]:
        out.append(f"{pick(rng, 'Lost or stolen cards', 'To report a lost or stolen card')}: {x['lost_phone']}")
    out += [
        "",
        pick(
            rng,
            "Please check this statement carefully and tell us about any entries you do not recognise.",
            "Keep this statement safe; you may need it for tax purposes.",
        ),
    ]
    out.append(_PROTECTION_PAPER[c.code])
    if x["reg_office"]:
        out.append(f"Registered office: {x['reg_office']}. Registered number {x['reg_no']}.")
    return "\n".join(out)


def sectioned_summary(r: Record, rng: random.Random) -> str:
    """A US-style checking statement: a summary, one section per kind of transaction, a daily balance table."""
    x, c = r.context, r.context["country"]
    cheque = "Checks" if c.code == "US" else "Cheques"
    out = [r.m("bank_name")]
    if x["mail_box"]:
        out.append(x["mail_box"])
    period = f"{r.m('statement_period_start')} through {r.m('statement_period_end')}"
    out += [
        "",
        period if rng.random() < 0.5 else f"Statement Period: {period.replace(' through ', ' to ')}",
        f"{pick(rng, 'Account Number', 'Primary Account')}: {r.m('account_number')}",
    ]
    if r.has("statement_date"):
        out.append(f"Statement Date: {r.m('statement_date')}")
    if r.has("statement_number"):
        out.append(f"Statement No. {r.m('statement_number')}")
    out += ["", r.m("account_holder")]
    if r.has("account_holder_address"):
        out.append(r.m("account_holder_address"))
    out += ["", "CUSTOMER SERVICE INFORMATION", f"Web site: {x['website']}"]
    if r.has("customer_service_phone"):
        out.append(
            f"{pick(rng, 'Service Center', 'Customer Service', 'Questions? Call')}: {r.m('customer_service_phone')}"
        )
    if x["lost_phone"]:
        out.append(f"{pick(rng, 'Lost or stolen card', 'Report a lost card')}: {x['lost_phone']}")
    if r.has("branch_address"):
        out += _labeled(pick(rng, "Your branch", "Branch office"), r.m("branch_address"), x["branch_block"])
    details = [(label, val) for label, val in _identifier_pairs(r, rng)[1:]]
    if details:
        out += [""] + [f"{label}: {val}" for label, val in details]
    groups = _groups(x["txs"])
    titles = {
        "cheques": f"{cheque} Paid",
        "card": "ATM & Debit Card Withdrawals",
        "electronic": "Electronic Withdrawals",
        "fees": "Fees and Charges",
    }
    credits = [t for t in x["txs"] if t["cents"] > 0]
    out += ["", f"{r.m('account_type')} {pick(rng, 'SUMMARY', 'Summary')}"]
    summary = [
        ("Beginning Balance", r.m("opening_balance"), ""),
        ("Deposits and Additions", r.m("total_credits"), str(len(credits))),
    ]
    if len(groups) > 1:
        summary += [(titles[g], "-" + _plain(c, -sum(t["cents"] for t in rows)), str(len(rows))) for g, rows in groups]
    summary.append(("Total Withdrawals and Debits", r.m("total_debits"), str(sum(len(rw) for _, rw in groups))))
    summary.append(("Ending Balance", r.m("closing_balance"), ""))
    width = max(len(s[0]) for s in summary) + 2
    out.append(f"{'':<{width}}{'INSTANCES':>10}{'AMOUNT (' + c.currency + ')':>16}")
    out += [f"{label:<{width}}{count:>10}" + pad(val, 16, right=True) for label, val, count in summary]
    if r.has("interest_paid"):
        out += [
            "",
            f"Interest Paid This Period: {_cash(r, r.m('interest_paid'))}",
            f"Interest Paid Year-to-Date: {_cash(r, _plain(c, x['ytd_interest']))}",
            f"Annual Percentage Yield Earned: {x['rate']}",
        ]
    if r.has("overdraft_limit"):
        out += ["", f"{_overdraft_label(r, rng)}: {_cash(r, r.m('overdraft_limit'))}"]
        if x["available"]:
            out.append(f"Available balance including overdraft: {_cash(r, _plain(c, x['available']))}")
    out += ["", "DEPOSITS AND ADDITIONS"]
    out += _grid(
        ["DATE", "DESCRIPTION", "AMOUNT"],
        [[_short(r, t["date"]), t["desc"], _tx_amount(r, t)] for t in credits],
        right=(2,),
    )
    out.append(f"Total Deposits and Additions {_cash(r, r.m('total_credits'))}")
    for g, rows in groups:
        out += ["", titles[g].upper()]
        if g == "cheques":
            out += _grid(
                [f"{cheque[:-1].upper()} NO.", "DATE PAID", "AMOUNT"],
                [[t["desc"].split()[-1], _short(r, t["date"]), _plain(c, -t["cents"])] for t in rows],
                right=(2,),
            )
        else:
            out += _grid(
                ["DATE", "DESCRIPTION", "AMOUNT"],
                [[_short(r, t["date"]), t["desc"], _plain(c, -t["cents"])] for t in rows],
                right=(2,),
            )
        if len(groups) > 1:
            out.append(f"Total {titles[g]} {_cash(r, _plain(c, -sum(t['cents'] for t in rows)))}")
    daily: dict[dt.date, int] = {}
    for t in x["txs"]:
        daily[t["date"]] = t["bal"]
    cells = [f"{_short(r, d)} {_bal(r, b)}" for d, b in list(daily.items())[:-1]]
    cells.append(f"{_short(r, list(daily)[-1])} {r.m('closing_balance')}")
    out += ["", "DAILY ENDING BALANCE"]
    out += ["    ".join(cells[i : i + 3]) for i in range(0, len(cells), 3)]
    out += [
        "",
        pick(
            rng,
            "IN CASE OF ERRORS OR QUESTIONS ABOUT YOUR ELECTRONIC TRANSFERS: contact us as soon as "
            "you can if you think your statement is wrong.",
            "Please examine this statement promptly and report any discrepancy within 60 days.",
        ),
        _PROTECTION_SHEET[c.code].replace("applies", "is provided")
        if c.code == "US"
        else "Deposit insurance details are available in the account terms and conditions.",
    ]
    return "\n".join(out)


def estatement_email(r: Record, rng: random.Random) -> str:
    """An e-statement email: the summary in sentences, then the transaction list as plain lines."""
    x = r.context
    domain = x["website"].removeprefix("www.")
    out = [
        f"From: {pick(rng, 'eStatements', 'Online Banking', 'Statements Team')} "
        f"<{pick(rng, 'estatements', 'noreply', 'alerts')}@{domain}>",
        f"Subject: Your {r.m('account_type')} statement is ready",
        "",
    ]
    # mail merge greets by name only when the bank holds the name in normal case
    named = r.values["account_holder"].surface.istitle()
    out += [f"Dear {r.m('account_holder')}," if named else "Dear Customer,", ""]
    body = [
        f"Your statement for account {r.m('account_number')} covering {r.m('statement_period_start')} to "
        f"{r.m('statement_period_end')} is now available in online banking."
    ]
    if r.has("statement_date"):
        body.append(f"It was produced on {r.m('statement_date')}.")
    if r.has("statement_number"):
        body.append(f"This is statement number {r.m('statement_number')}.")
    body.append(
        f"You started the period with {_cash(r, r.m('opening_balance'))} and ended it with "
        f"{_cash(r, r.m('closing_balance'))}."
    )
    body.append(
        f"In total {_cash(r, r.m('total_credits'))} came into the account and "
        f"{_cash(r, r.m('total_debits'))} went out."
    )
    if r.has("interest_paid"):
        body.append(f"We paid you {_cash(r, r.m('interest_paid'))} in interest this period.")
    if r.has("overdraft_limit"):
        body.append(f"Your arranged overdraft limit is {_cash(r, r.m('overdraft_limit'))}.")
    out += [" ".join(body), "", pick(rng, "Transactions this period:", "What happened this period:")]
    for t in x["txs"]:
        amount = ("+" + r.m("interest_paid")) if t["interest"] else _amt(r, t["cents"], signed=True)
        out.append(f"{_short(r, t['date'])}  {t['desc']}  {amount}")
    pairs = _identifier_pairs(r, rng)[1:]
    if not named:
        pairs.insert(0, ("Account holder", r.m("account_holder")))
    if pairs:
        out += ["", "Your account details:"] + [f"- {label}: {val}" for label, val in pairs]
    if r.has("account_holder_address"):
        out += [""] + _labeled("We will post any letters to", r.m("account_holder_address"), x["holder_block"])
    if r.has("branch_address"):
        out += [""] + _labeled("Your branch", r.m("branch_address"), x["branch_block"])
    out.append("")
    if r.has("customer_service_phone"):
        out.append(f"Questions? Call us on {r.m('customer_service_phone')}.")
    if x["lost_phone"]:
        out.append(f"Lost or stolen card? Call {x['lost_phone']} straight away.")
    out += [
        "",
        pick(rng, "Kind regards,", "Best wishes,"),
        r.m("bank_name"),
        "",
        pick(
            rng,
            "This email was sent because you chose paperless statements.",
            "We will never ask for your PIN or full password by email.",
        ),
        "To download the full statement as a PDF, log in and open Documents > Statements. Statements stay "
        "available online for seven years.",
    ]
    return "\n".join(out)


# ---------- eval layouts (never trained on) ----------


def booking_sheet(r: Record, rng: random.Random) -> str:
    """A continental account sheet: two-line bookings with value dates and signed amounts, totals at the foot."""
    x, c = r.context, r.context["country"]
    head = "ACCOUNT STATEMENT"
    if r.has("statement_number"):
        head += f" NO. {r.m('statement_number')}" + (f"/{x['year']}" if c.code in ("DE", "FR") else "")
    out = [r.m("bank_name")]
    if r.has("branch_address"):
        out += _labeled("Branch", r.m("branch_address"), x["branch_block"])
    out += ["", head]
    if r.has("statement_date"):
        out.append(f"Created on {r.m('statement_date')}")
    out += ["", r.m("account_holder")]
    if r.has("account_holder_address"):
        out.append(r.m("account_holder_address"))
    out += ["", f"Account: {r.m('account_type')}"]
    out += [f"{label} {val}" for label, val in _identifier_pairs(r, rng)]
    out += [f"Statement period {r.m('statement_period_start')} - {r.m('statement_period_end')}", ""]
    width = 64
    out += [f"{'Date':<8}{'Value':<8}{'Transaction details':<34}{'Amount':>14}", "-" * width]
    out.append(f"{'':<16}{'Old balance as at ' + x['prev_end']:<34}" + pad(r.m("opening_balance") + " CR", 14, True))
    kinds = {
        "salary": "Credit transfer",
        "transfer_in": "Credit transfer",
        "refund": "Refund",
        "card": "Card payment",
        "bill": "Direct debit",
        "rent": "Standing order",
        "cash": "Cash withdrawal",
        "transfer_out": "Transfer",
        "cheque": "Cheque",
        "fee": "Account charges",
        "od_interest": "Debit interest",
        "interest": "Credit interest",
        "sav_in": "Credit transfer",
        "sav_out": "Transfer",
    }
    for t in x["txs"]:
        value = t["date"] + dt.timedelta(days=1) if rng.random() < 0.25 else t["date"]
        amount = (r.m("interest_paid") if t["interest"] else _plain(c, abs(t["cents"]))) + (
            "+" if t["cents"] > 0 else "-"
        )
        out.append(f"{_short(r, t['date']):<8}{_short(r, value):<8}{kinds[t['cat']]:<34}" + pad(amount, 14, True))
        out.append(f"{'':<16}{t['desc']}")
    out.append(f"{'':<16}{'New balance':<34}" + pad(r.m("closing_balance") + " CR", 14, True))
    out += [
        "-" * width,
        f"Total debits {_cash(r, r.m('total_debits'))}    Total credits {_cash(r, r.m('total_credits'))}",
    ]
    if r.has("overdraft_limit"):
        out.append(f"{_overdraft_label(r, rng)}: {_cash(r, r.m('overdraft_limit'))}")
    if x["rate"]:
        out.append(f"Credit interest rate {x['rate']} p.a.")
    lines = [f"Service line {r.m('customer_service_phone')}"] if r.has("customer_service_phone") else []
    lines += [f"Card blocking {x['lost_phone']}"] if x["lost_phone"] else []
    if lines:
        out.append("    ".join(lines))
    out += [
        "",
        "Please check the entries on this sheet. Objections must be raised within six weeks of receipt; "
        "silence counts as approval.",
        "Bookings after the creation date are not included. Value dates determine the interest calculation.",
        _PROTECTION_SHEET[c.code],
    ]
    return "\n".join(out)


def csv_export(r: Record, rng: random.Random) -> str:
    """An online-banking export: key/value header rows, then one delimited row per transaction."""
    x, c = r.context, r.context["country"]
    sep = ";" if c.currency == "EUR" else rng.choice([",", ";"])

    def cell(s: str) -> str:
        clean = strip_marks(s)[0]
        return f'"{s}"' if sep in clean or "\n" in clean else s

    meta = [("Bank", r.m("bank_name")), ("Account holder", r.m("account_holder"))]
    if r.has("account_holder_address"):
        meta.append(("Holder address", r.m("account_holder_address")))
    meta.append(("Account type", r.m("account_type")))
    meta += [(label, val) for label, val in _identifier_pairs(r, rng)]
    if r.has("statement_number"):
        meta.append(("Statement number", r.m("statement_number")))
    meta += [("Period from", r.m("statement_period_start")), ("Period to", r.m("statement_period_end"))]
    if r.has("statement_date"):
        meta.append(("Created", r.m("statement_date")))
    meta += [
        ("Opening balance", r.m("opening_balance")),
        ("Closing balance", r.m("closing_balance")),
        ("Sum of credits", r.m("total_credits")),
        ("Sum of debits", r.m("total_debits")),
    ]
    if r.has("overdraft_limit"):
        meta.append(("Overdraft limit", r.m("overdraft_limit")))
    if r.has("interest_paid"):
        meta.append(("Credit interest", r.m("interest_paid")))
    if r.has("branch_address"):
        meta.append(("Branch", r.m("branch_address")))
    if r.has("customer_service_phone"):
        meta.append(("Helpline", r.m("customer_service_phone")))
    meta.append(("Currency", c.currency))
    out = [f"# {pick(rng, 'Transaction export', 'Account activity download', 'Statement data export')}"]
    out += [f"{label}{sep}{cell(val)}" for label, val in meta]
    out += ["", sep.join(["Booking date", "Description", "Amount", "Balance"])]
    for i, t in enumerate(x["txs"]):
        amount = r.m("interest_paid") if t["interest"] else _amt(r, t["cents"])
        balance = r.m("closing_balance") if i == len(x["txs"]) - 1 else _amt(r, t["bal"])
        out.append(sep.join([_full(r, t["date"]), cell(t["desc"]), cell(amount), cell(balance)]))
    out += [
        "",
        "# This file is provided for information and is not an official statement.",
        f"# Amounts are in {c.currency}; money paid out is shown with a minus sign.",
        "# Booking date is the day the transaction was posted to the account; pending card payments are not included.",
    ]
    return "\n".join(out)


FAMILY = Family(
    "bank_statement",
    FIELDS,
    sample,
    train_skins=(branch_paper, sectioned_summary, estatement_email),
    eval_skins=(booking_sheet, csv_export),
)
