"""Random but realistic values, each with the exact text a document uses to state it.

Every generator takes a `random.Random`, so a seed fixes the output on any machine and Python version.
"""

from __future__ import annotations

import datetime as dt
import random
from dataclasses import dataclass

FIRST_NAMES = [
    "Aarav",
    "Abigail",
    "Adebayo",
    "Aiko",
    "Alejandro",
    "Amara",
    "Ananya",
    "Anders",
    "Andrea",
    "Anika",
    "Arjun",
    "Astrid",
    "Beatriz",
    "Benjamin",
    "Bilal",
    "Bruno",
    "Camille",
    "Carlos",
    "Chen",
    "Chiara",
    "Chloe",
    "Daniel",
    "Dmitri",
    "Elena",
    "Elif",
    "Emeka",
    "Emily",
    "Emma",
    "Farah",
    "Felix",
    "Fatima",
    "Gabriel",
    "Grace",
    "Hana",
    "Hannah",
    "Hiroshi",
    "Ibrahim",
    "Ines",
    "Ingrid",
    "Isaac",
    "Isabel",
    "Jakob",
    "James",
    "Javier",
    "Jia",
    "Jonas",
    "Julia",
    "Kai",
    "Karan",
    "Kateryna",
    "Kenji",
    "Kofi",
    "Lars",
    "Laura",
    "Leila",
    "Liam",
    "Lucas",
    "Lucia",
    "Maya",
    "Marco",
    "Maria",
    "Mateo",
    "Mei",
    "Mohammed",
    "Nadia",
    "Naveen",
    "Nia",
    "Nikolai",
    "Noah",
    "Nora",
    "Olivia",
    "Omar",
    "Oskar",
    "Paolo",
    "Priya",
    "Rafael",
    "Rahul",
    "Rania",
    "Ravi",
    "Rosa",
    "Ruth",
    "Sakura",
    "Samuel",
    "Sanjay",
    "Sara",
    "Sebastian",
    "Sofia",
    "Soren",
    "Tariq",
    "Thomas",
    "Tomasz",
    "Valentina",
    "Victor",
    "Wei",
    "Yasmin",
    "Yusuf",
    "Zainab",
    "Zoe",
    "Hugo",
    "Ewa",
    "Mikael",
    "Aditi",
    "Diego",
    "Leon",
    "Ayesha",
    "Patrick",
]
LAST_NAMES = [
    "Abara",
    "Achterberg",
    "Adeyemi",
    "Alvarez",
    "Andersen",
    "Bauer",
    "Becker",
    "Bennett",
    "Bhatt",
    "Brennan",
    "Castillo",
    "Chakraborty",
    "Chen",
    "Costa",
    "Dubois",
    "Eriksson",
    "Fernandes",
    "Fischer",
    "Fontaine",
    "Gallagher",
    "Garcia",
    "Gupta",
    "Haddad",
    "Hansen",
    "Hartmann",
    "Hoffmann",
    "Ivanova",
    "Iyer",
    "Jansen",
    "Johansson",
    "Kapoor",
    "Kaur",
    "Keller",
    "Kim",
    "Kowalski",
    "Kruger",
    "Larsen",
    "Laurent",
    "Lindqvist",
    "Lopez",
    "Mahmoud",
    "Marino",
    "Martin",
    "Mehta",
    "Meyer",
    "Moreau",
    "Morris",
    "Mukherjee",
    "Muller",
    "Nakamura",
    "Nair",
    "Nguyen",
    "Novak",
    "Nowak",
    "O'Connor",
    "Okafor",
    "Olsen",
    "Ortega",
    "Osei",
    "Park",
    "Patel",
    "Pereira",
    "Petrov",
    "Popescu",
    "Quinn",
    "Rahman",
    "Ramos",
    "Rao",
    "Reddy",
    "Richter",
    "Rossi",
    "Russo",
    "Sato",
    "Schmidt",
    "Schneider",
    "Sharma",
    "Silva",
    "Singh",
    "Sorensen",
    "Suzuki",
    "Tanaka",
    "Thompson",
    "Torres",
    "Van Dijk",
    "Varga",
    "Vogel",
    "Wagner",
    "Walsh",
    "Weber",
    "Wilson",
    "Wong",
    "Yamamoto",
    "Yilmaz",
    "Zhang",
    "Zimmermann",
    "Banerjee",
    "Delgado",
]
COMPANY_A = [
    "Northwind",
    "Bluepeak",
    "Summit",
    "Harborline",
    "Cedarwood",
    "Atlas",
    "Pioneer",
    "Silverline",
    "Granite",
    "Brightwater",
    "Evergreen",
    "Lakeside",
    "Orion",
    "Vertex",
    "Copperleaf",
    "Maplestone",
    "Riverbend",
    "Sterling",
    "Keystone",
    "Meridian",
    "Ironbridge",
    "Clearview",
    "Redwood",
    "Starling",
    "Westgate",
    "Highfield",
    "Oakridge",
    "Sunline",
    "Tidewater",
    "Greenfield",
    "Kestrel",
    "Lumen",
    "Nimbus",
    "Quarry",
    "Halcyon",
    "Juniper",
    "Beacon",
]
COMPANY_B = [
    "Logistics",
    "Systems",
    "Supplies",
    "Analytics",
    "Foods",
    "Engineering",
    "Health",
    "Textiles",
    "Consulting",
    "Laboratories",
    "Media",
    "Energy",
    "Robotics",
    "Interiors",
    "Freight",
    "Pharma",
    "Software",
    "Builders",
    "Imports",
    "Dental",
    "Packaging",
    "Hospitality",
    "Solutions",
    "Electronics",
    "Properties",
    "Diagnostics",
    "Automotive",
    "Print",
    "Security",
    "Furniture",
    "Water",
    "Telecom",
    "Agritech",
    "Medical",
    "Design",
]


@dataclass(frozen=True)
class Country:
    code: str
    currency: str
    symbol: str
    company_suffixes: tuple[str, ...]
    date_styles: tuple[str, ...]
    money_styles: tuple[str, ...]


COUNTRIES = {
    "US": Country(
        "US",
        "USD",
        "$",
        ("Inc.", "LLC", "Corp.", "Co."),
        ("long_us", "short_us", "iso", "slash_us", "weekday_us", "dash_mon"),
        ("symbol", "code_prefix", "code_suffix"),
    ),
    "UK": Country(
        "UK",
        "GBP",
        "£",
        ("Ltd", "Ltd.", "PLC", "LLP"),
        ("long_eu", "ord_eu", "slash_eu", "iso", "weekday_eu", "dash_mon"),
        ("symbol", "code_prefix", "code_suffix"),
    ),
    "DE": Country(
        "DE",
        "EUR",
        "€",
        ("GmbH", "AG", "KG"),
        ("dotted", "long_eu", "iso"),
        ("eu_suffix", "code_prefix_eu", "eu_suffix_code"),
    ),
    "FR": Country(
        "FR",
        "EUR",
        "€",
        ("SARL", "SAS", "S.A."),
        ("slash_eu", "long_eu", "iso"),
        ("fr_suffix", "code_prefix_eu", "eu_suffix_code"),
    ),
    "NL": Country("NL", "EUR", "€", ("B.V.", "N.V."), ("long_eu", "iso", "dash_mon"), ("eu_prefix", "code_prefix_eu")),
    "IN": Country(
        "IN",
        "INR",
        "₹",
        ("Pvt. Ltd.", "Private Limited", "LLP"),
        ("long_eu", "ord_eu", "slash_eu", "dash_mon", "iso"),
        ("inr_symbol", "inr_rs", "inr_code"),
    ),
    "CA": Country(
        "CA",
        "CAD",
        "$",
        ("Inc.", "Ltd.", "Corp."),
        ("long_us", "iso", "short_us"),
        ("ca_symbol", "code_prefix", "code_suffix"),
    ),
    "AU": Country(
        "AU",
        "AUD",
        "$",
        ("Pty Ltd", "Pty. Ltd."),
        ("long_eu", "slash_eu", "iso", "ord_eu"),
        ("au_symbol", "code_prefix", "code_suffix"),
    ),
    "SG": Country(
        "SG",
        "SGD",
        "$",
        ("Pte. Ltd.", "Pte Ltd"),
        ("long_eu", "iso", "dash_mon", "slash_eu"),
        ("sg_symbol", "code_prefix"),
    ),
}
CURRENCIES = ("USD", "EUR", "GBP", "INR", "CAD", "AUD", "SGD")

_US_CITIES = [
    ("Springfield", "IL"),
    ("Austin", "TX"),
    ("Denver", "CO"),
    ("Portland", "OR"),
    ("Columbus", "OH"),
    ("Raleigh", "NC"),
    ("Madison", "WI"),
    ("Tucson", "AZ"),
    ("Boise", "ID"),
    ("Albany", "NY"),
    ("Tampa", "FL"),
    ("Fresno", "CA"),
    ("Omaha", "NE"),
    ("Richmond", "VA"),
    ("Spokane", "WA"),
]
_US_STREETS = [
    "Maple",
    "Oak",
    "Pine",
    "Cedar",
    "Elm",
    "Washington",
    "Lake",
    "Hill",
    "Park",
    "Lincoln",
    "Sunset",
    "Ridge",
    "Mill",
    "Church",
    "Highland",
    "Franklin",
    "Jefferson",
    "River",
    "Walnut",
    "Spring",
]
_US_TYPES = ["Street", "St", "Avenue", "Ave", "Road", "Rd", "Boulevard", "Blvd", "Drive", "Dr", "Lane", "Way"]
_UK_CITIES = [
    ("Leeds", "LS"),
    ("Bristol", "BS"),
    ("Manchester", "M"),
    ("Glasgow", "G"),
    ("Cardiff", "CF"),
    ("Nottingham", "NG"),
    ("Brighton", "BN"),
    ("York", "YO"),
    ("Leicester", "LE"),
    ("Oxford", "OX"),
]
_UK_STREETS = [
    "High Street",
    "Station Road",
    "Church Lane",
    "Victoria Road",
    "Kingsway",
    "Mill Lane",
    "Queen Street",
    "Park Road",
    "London Road",
    "Albert Street",
    "Market Place",
    "The Crescent",
]
_DE_CITIES = [
    "Berlin",
    "Hamburg",
    "München",
    "Köln",
    "Frankfurt am Main",
    "Stuttgart",
    "Düsseldorf",
    "Leipzig",
    "Dresden",
    "Bremen",
    "Hannover",
    "Nürnberg",
]
_DE_STREETS = [
    "Hauptstraße",
    "Bahnhofstraße",
    "Gartenstraße",
    "Schillerstraße",
    "Goethestraße",
    "Lindenallee",
    "Bergweg",
    "Kirchplatz",
    "Waldstraße",
    "Ringstraße",
    "Marktplatz",
    "Am Hafen",
]
_FR_CITIES = ["Lyon", "Nantes", "Lille", "Toulouse", "Bordeaux", "Rennes", "Grenoble", "Dijon", "Montpellier"]
_FR_STREETS = [
    "rue de la République",
    "avenue Victor Hugo",
    "rue des Lilas",
    "boulevard Pasteur",
    "rue du Moulin",
    "avenue Jean Jaurès",
    "rue de la Gare",
    "place du Marché",
]
_NL_CITIES = ["Amsterdam", "Utrecht", "Rotterdam", "Eindhoven", "Groningen", "Leiden"]
_NL_STREETS = ["Keizersgracht", "Stationsplein", "Kerkstraat", "Dorpsstraat", "Molenweg", "Havenkade"]
_IN_CITIES = [
    ("Bengaluru", "Karnataka", "560"),
    ("Mumbai", "Maharashtra", "400"),
    ("Gurugram", "Haryana", "122"),
    ("Kolkata", "West Bengal", "700"),
    ("Hyderabad", "Telangana", "500"),
    ("Chennai", "Tamil Nadu", "600"),
    ("Pune", "Maharashtra", "411"),
    ("Jaipur", "Rajasthan", "302"),
]
_IN_AREAS = [
    "MG Road",
    "Sector 18",
    "Koramangala 5th Block",
    "Andheri East",
    "Salt Lake Sector V",
    "Banjara Hills",
    "Anna Nagar",
    "Viman Nagar",
    "Indiranagar",
    "Powai",
]
_CA_CITIES = [
    ("Toronto", "ON", "M5V"),
    ("Ottawa", "ON", "K1P"),
    ("Calgary", "AB", "T2P"),
    ("Halifax", "NS", "B3H"),
    ("Winnipeg", "MB", "R3C"),
    ("Vancouver", "BC", "V6B"),
]
_AU_CITIES = [
    ("Sydney", "NSW", "2000"),
    ("Melbourne", "VIC", "3000"),
    ("Brisbane", "QLD", "4000"),
    ("Perth", "WA", "6000"),
    ("Adelaide", "SA", "5000"),
    ("Hobart", "TAS", "7000"),
]
_SG_AREAS = [
    "Raffles Place",
    "Tanjong Pagar Road",
    "Jurong East Street 21",
    "Ang Mo Kio Avenue 3",
    "Serangoon Road",
    "Changi Business Park Crescent",
]
_LETTERS = "ABCDEFGHJKLMNPRSTUVWXYZ"
MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def pick_country(rng: random.Random) -> Country:
    weights = {"US": 5, "UK": 3, "DE": 2, "FR": 2, "NL": 1, "IN": 3, "CA": 1, "AU": 1, "SG": 1}
    codes = list(weights)
    return COUNTRIES[rng.choices(codes, weights=[weights[c] for c in codes])[0]]


def person_name(rng: random.Random) -> str:
    return f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"


def company_name(rng: random.Random, country: Country) -> str:
    return f"{rng.choice(COMPANY_A)} {rng.choice(COMPANY_B)} {rng.choice(country.company_suffixes)}"


def address(rng: random.Random, country: Country) -> list[str]:
    """An address as its lines; callers join them with ", " for one line or "\\n" for a block."""
    c = country.code
    if c == "US":
        city, state = rng.choice(_US_CITIES)
        line1 = f"{rng.randint(10, 9899)} {rng.choice(_US_STREETS)} {rng.choice(_US_TYPES)}"
        lines = [line1]
        if rng.random() < 0.3:
            lines.append(f"Suite {rng.randint(100, 950)}")
        lines.append(f"{city}, {state} {rng.randint(10000, 99950)}")
        return lines
    if c == "UK":
        city, area = rng.choice(_UK_CITIES)
        post = f"{area}{rng.randint(1, 19)} {rng.randint(1, 9)}{rng.choice(_LETTERS)}{rng.choice(_LETTERS)}"
        return [f"{rng.randint(1, 240)} {rng.choice(_UK_STREETS)}", f"{city} {post}"]
    if c == "DE":
        return [
            f"{rng.choice(_DE_STREETS)} {rng.randint(1, 180)}",
            f"{rng.randint(10115, 99998)} {rng.choice(_DE_CITIES)}",
        ]
    if c == "FR":
        return [
            f"{rng.randint(1, 160)} {rng.choice(_FR_STREETS)}",
            f"{rng.randint(10, 95)}{rng.randint(0, 999):03d} {rng.choice(_FR_CITIES)}",
        ]
    if c == "NL":
        return [
            f"{rng.choice(_NL_STREETS)} {rng.randint(1, 300)}",
            f"{rng.randint(1000, 9999)} {rng.choice(_LETTERS)}{rng.choice(_LETTERS)} {rng.choice(_NL_CITIES)}",
        ]
    if c == "IN":
        city, state, pin = rng.choice(_IN_CITIES)
        return [
            f"No. {rng.randint(1, 450)}, {rng.choice(_IN_AREAS)}",
            f"{city}, {state} {pin}{rng.randint(1, 99):03d}",
        ]
    if c == "CA":
        city, prov, fsa = rng.choice(_CA_CITIES)
        return [
            f"{rng.randint(10, 2999)} {rng.choice(_US_STREETS)} {rng.choice(['Street', 'Avenue', 'Road'])}",
            f"{city}, {prov} {fsa} {rng.randint(1, 9)}{rng.choice(_LETTERS)}{rng.randint(1, 9)}",
        ]
    if c == "AU":
        city, state, post = rng.choice(_AU_CITIES)
        return [
            f"{rng.randint(1, 400)} {rng.choice(_US_STREETS)} {rng.choice(['Street', 'Road', 'Parade'])}",
            f"{city} {state} {post}",
        ]
    return [
        f"{rng.randint(1, 120)} {rng.choice(_SG_AREAS)}",
        f"#{rng.randint(2, 30):02d}-{rng.randint(1, 20):02d}",
        f"Singapore {rng.randint(18000, 829999):06d}",
    ]


def phone(rng: random.Random, country: Country) -> str:
    d = lambda n: "".join(str(rng.randint(0, 9)) for _ in range(n))  # noqa: E731
    return {
        "US": f"({rng.randint(201, 989)}) {rng.randint(200, 989)}-{d(4)}",
        "CA": f"({rng.randint(204, 905)}) {rng.randint(200, 989)}-{d(4)}",
        "UK": f"+44 {rng.randint(113, 199)} {d(3)} {d(4)}",
        "DE": f"+49 {rng.randint(30, 89)} {d(7)}",
        "FR": f"+33 {rng.randint(1, 5)} {d(2)} {d(2)} {d(2)} {d(2)}",
        "NL": f"+31 {rng.randint(10, 79)} {d(3)} {d(4)}",
        "IN": f"+91 {rng.randint(70, 99)}{d(3)} {d(5)}",
        "AU": f"+61 {rng.randint(2, 8)} {d(4)} {d(4)}",
        "SG": f"+65 {rng.randint(6, 9)}{d(3)} {d(4)}",
    }[country.code]


def email_for(rng: random.Random, name: str, domain_from: str) -> str:
    first, last = name.split(" ", 1)
    domain = "".join(ch for ch in domain_from.split(" ")[0].lower() if ch.isalnum())
    local = rng.choice([f"{first}.{last}", f"{first[0]}{last}", f"{first}"]).lower().replace(" ", "").replace("'", "")
    return f"{local}@{domain}.{rng.choice(['com', 'co', 'io', 'net'])}"


def date_between(rng: random.Random, start: dt.date, end: dt.date) -> dt.date:
    return start + dt.timedelta(days=rng.randint(0, (end - start).days))


def fmt_date(d: dt.date, style: str) -> str:
    """The text for a date. Numeric slash styles are only used when the day makes them unambiguous (> 12)."""
    m, mon = MONTHS[d.month - 1], MONTHS[d.month - 1][:3]
    if style in ("slash_us", "slash_eu") and d.day <= 12:
        style = "long_us" if style == "slash_us" else "long_eu"
    if style == "iso":
        return d.isoformat()
    if style == "long_us":
        return f"{m} {d.day}, {d.year}"
    if style == "short_us":
        return f"{mon} {d.day}, {d.year}"
    if style == "long_eu":
        return f"{d.day} {m} {d.year}"
    if style == "ord_eu":
        suffix = "th" if 11 <= d.day <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(d.day % 10, "th")
        return f"{d.day}{suffix} {m} {d.year}"
    if style == "dotted":
        return f"{d.day:02d}.{d.month:02d}.{d.year}"
    if style == "dash_mon":
        return f"{d.day:02d}-{mon}-{d.year}"
    if style == "slash_us":
        return f"{d.month:02d}/{d.day:02d}/{d.year}"
    if style == "slash_eu":
        return f"{d.day:02d}/{d.month:02d}/{d.year}"
    if style == "weekday_us":
        return f"{WEEKDAYS[d.weekday()]}, {m} {d.day}, {d.year}"
    if style == "weekday_eu":
        return f"{WEEKDAYS[d.weekday()]}, {d.day} {m} {d.year}"
    raise ValueError(style)


def _group(n: int, sep: str, indian: bool = False) -> str:
    s = str(n)
    if indian and len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        return sep.join(parts + [tail])
    out = []
    while len(s) > 3:
        out.insert(0, s[-3:])
        s = s[:-3]
    out.insert(0, s)
    return sep.join(out)


def money_text(amount: float, country: Country, style: str | None = None, plain: bool = False) -> str:
    """The text for an amount: "$1,234.50", "1.234,50 €", "₹1,23,456.00" ... `plain` drops the currency."""
    cents = round(amount * 100)
    whole, frac = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    eu = country.currency == "EUR"
    indian = country.currency == "INR"
    if eu and country.code == "FR":
        num = f"{_group(whole, ' ')},{frac:02d}"
    elif eu:
        num = f"{_group(whole, '.')},{frac:02d}"
    else:
        num = f"{_group(whole, ',', indian)}.{frac:02d}"
    num = sign + num
    if plain:
        return num
    style = style or country.money_styles[0]
    cur, sym = country.currency, country.symbol
    return {
        "symbol": f"{sym}{num}",
        "code_prefix": f"{cur} {num}",
        "code_suffix": f"{num} {cur}",
        "eu_suffix": f"{num} €",
        "fr_suffix": f"{num} €",
        "eu_prefix": f"€ {num}",
        "code_prefix_eu": f"EUR {num}",
        "eu_suffix_code": f"{num} EUR",
        "inr_symbol": f"₹{num}",
        "inr_rs": f"Rs. {num}",
        "inr_code": f"INR {num}",
        "ca_symbol": f"C${num}",
        "au_symbol": f"A${num}",
        "sg_symbol": f"S${num}",
    }[style]


def amount(rng: random.Random, lo: float, hi: float, whole: bool = False) -> float:
    if whole:
        return float(rng.randint(int(lo), int(hi)))
    return round(rng.uniform(lo, hi), 2)


def ident(rng: random.Random, pattern: str) -> str:
    """Fill a pattern: 9 = digit, A = capital letter, everything else is kept."""
    return "".join(
        str(rng.randint(0, 9)) if ch == "9" else rng.choice(_LETTERS) if ch == "A" else ch for ch in pattern
    )


def percent_text(value: float, rng: random.Random) -> str:
    num = f"{value:g}"
    return rng.choice([f"{num}%", f"{num} %", f"{num}%"])
