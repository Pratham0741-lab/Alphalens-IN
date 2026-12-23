"""Text that was public before a trade, with names, places and dates hidden.

A filing counts only if the SEC accepted it between the start of the day before the results (New York
time) and the US open of the trade. The first 4000 words are used, in the order the filings came out.
"""
import re
from collections import defaultdict

import pandas as pd

OPEN = pd.Timedelta(hours=9, minutes=30)
JUNK = re.compile(      # cover sheets, signatures and file headers: the same in every filing, and not prose
    r"(?i)ACCESSION NUMBER:|indicate (by|below)|check mark|registrant|regulation s-t|rule 12g|securities (exchange )?act|"
    r"^\W*(pursuant to rule|note: regulation|cin\b|regd\.? office|registered office|corporate office|commission file)|"
    r"file number|contained in this form|form (20-f|40-f|6-k)|furnished herewith|address of principal")


def public_filings(index: pd.DataFrame, cik: int, announced_on, entry_date) -> list[str]:
    """`index` has cik, accessionNumber and `et`, the SEC's acceptance time in New York."""
    w = index[(index.cik == cik) & (index.et >= announced_on - pd.Timedelta(days=1)) & (index.et < entry_date + OPEN)]
    return w.sort_values("et").accessionNumber.tolist()


def prose(lines: list[str]) -> list[str]:
    """Whole sentences only: no table rows, headings, cover sheets or picture code."""
    out = []
    for x in lines:
        x = re.split(r"\s(?:GRAPHIC \d+|begin 644)\s", x)[0].strip()
        letters = sum(c.isalpha() or c == " " for c in x)
        if " | " not in x and len(x) > 60 and letters > 0.7 * len(x) and not JUNK.search(x):
            out.append(x)
    return out


def first_words(paragraphs: list[str], limit: int = 4000) -> list[str]:
    out, n = [], 0
    for p in paragraphs:
        w = p.split()
        if n + len(w) > limit:
            w = w[:limit - n]
        if w:
            out.append(" ".join(w))
        n += len(w)
        if n >= limit:
            break
    return out


_M = r"(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)"
_Y = r"(?:19|20)\d\d"
DATES = [re.compile(p) for p in (
    rf"(?i)\b(?:\d{{1,2}}(?:st|nd|rd|th)?\s*(?:of\s+)?)?{_M}\b\.?,?\s*(?:\d{{1,2}}(?:st|nd|rd|th)?\b)?,?\s*(?:{_Y}\b)?(?=\W|$)",
    r"\b\d{1,2}[./-]\d{1,2}[./-](?:\d{4}|\d{2})\b",
    rf"(?i)\b[QH][1-4]\s*[-']?\s*(?:FY|CY)?\s*[-']?\s*(?:{_Y}|\d\d)\b",
    rf"(?i)\b(?:FY|CY|fiscal|financial year)\s*[-']?\s*(?:{_Y}|\d\d)(?:\s*[-/\u2013]\s*\d{{2,4}})?\b",
    rf"\b{_Y}(?:\s*[-/\u2013]\s*(?:{_Y}|\d\d))?\b")]
MAY = re.compile(r"\bmay\b")                                     # the verb, not the month
WEB = re.compile(r"(?i)\b(?:https?://|www\.)\S+|\S+@\S+|\b\w+\.(?:com|in|org|net|htm|html|txt|pdf|jpg)\b")
KNOWN = re.compile(     # names made of ordinary words, or that would survive the general rule
    r"(?i)\bDr\.?\s*Reddy[’'`]?s?(?:\s+Lab(?:oratorie)?s)?\b|\b(?:HDFC|ICICI)(?:\s+(?:Bank|Prudential|Lombard|Securities|Life|Home)(?:\s+Finance)?)*|"
    r"\bTata(?:\s+(?:Motors|Sons|Steel|Consultancy|Technologies|Daewoo|Cummins|Motors Finance))*|\bJaguar(?:\s+Land\s+Rover)?|\bLand\s+Rover|\bJLR\b|"
    r"\bRange\s+Rover|\b[EFI]-PACE\b|\bDiscovery\s+Sport|\bSterlite(?:\s+(?:Industries|Energy|Copper|Technologies))?|\bSesa(?:\s+(?:Goa|Sterlite))?|\bHindustan\s+Zinc|\bZinc\s+(?:India|International)|"
    r"\bCopper\s+(?:India|Zambia)|\bBharat\s+Aluminium|\bVedanta(?:\s+(?:Resources|Aluminium|Limited))?|\bCairn(?:\s+India)?|\bInfosys(?:\s+(?:BPO|BPM|Public Services|Technologies))?|"
    r"\bWipro(?:\s+(?:Technologies|Digital))?|\bCenturion\s+Bank\s+of\s+Punjab|\bReserve\s+Bank\s+of\s+India|\bStock\s+Exchange\s+of\s+India|"
    r"\b(?:United\s+States(?:\s+of\s+America)?|United\s+Kingdom|New\s+York|North\s+America|South\s+Africa|Middle\s+East)\b")
PLACE = re.compile(r"\bU\.?S\.?A?\.?(?=[\s,;)(.$]|$)|\bU\.?K\.?(?=[\s,;)(.]|$)")
TITLED = re.compile(r"\b(?:Mr|Mrs|Ms|Dr|Shri|Smt|Prof)\.?\s+(?:[A-Z][\w.’'-]*\s*){1,4}")
INITIALS = re.compile(r"\b(?:[A-Z]\.\s?){1,3}(?=[A-Z][a-z])")
DRUG = re.compile(
    r"(?i)methasone|betapharm|bortezomib|coxib|clobetasol|enalaprilat|ephedrine|estradiol|etheno?gestr|ethinyl|gentamicin|"
    r"imiquimod|formin\b|olanzapine|termine\b|ramelteon|gliptin|bramycin|topiramate|tuzumab|vancomycin|dipropionate|"
    r"prazole\b|statin\b|triptan\b|setron\b|parin(ux)?\b|sartan\b|floxacin|cillin\b|tidine\b|nib\b|deoxy-d-glucose|favipiravir|remdesivir")
KEEP = set("""ebitda ebit pat pbt eps gaap ifrs npa npas casa nim nims roe roa roce capex opex yoy qoq usd inr gbp eur r&d m&a
    rs ex exhibit non-gaap cagr bps bn mn mt tpa boe kt lme usfda anda andas nda api apis tier basel ceo cfo coo md chairman ltd plc it i ai suv suvs cv cvs pv pvs
    esg gst vat mat tds icds iot atm atms sme smes nbfc re-measurement ind as ii iii iv vi ad ml mva""".split())
WORD = re.compile(r"[A-Za-z][A-Za-z’'&-]*")


def lower_use(texts: dict[str, list[str]]) -> dict[str, set]:
    """word -> companies whose filings write it in small letters. Real names are not written that way."""
    out = defaultdict(set)
    for company, paragraphs in texts.items():
        for p in paragraphs:
            for w in WORD.findall(WEB.sub(" ", p)):
                if w.islower():
                    out[w].add(company)
    return out


def hide(text: str, used: dict, english: set) -> str:
    """Replace names, places and dates. `used` comes from lower_use, `english` is a plain word list."""
    text = WEB.sub(" [WEB] ", text)
    text = KNOWN.sub(" [NAME] ", text)
    text = MAY.sub("\x01", text)
    for d in DATES:
        text = d.sub(" [DATE] ", text)
    text = PLACE.sub(" [NAME] ", text.replace("\x01", "may"))
    text = INITIALS.sub("", TITLED.sub(" [NAME] ", text))

    def one(m):
        w = m[0]
        low = w.lower().strip("’'-").removesuffix("’s").removesuffix("'s")
        if m.start() and text[m.start() - 1] == "[" or low in KEEP or len(low) < 2:
            return w
        parts = [x for x in re.split("-", low) if x]
        if w[0].isupper():
            known = all(len(used.get(x, ())) >= 2 or (used.get(x) and x in english) for x in parts)
        else:                                     # small letters: only drug names, and brands like iMobile
            known = not (DRUG.search(low) or re.match(r"[a-z]{1,2}[A-Z][A-Za-z]", w))
        return w if known else "[NAME]"
    text = WORD.sub(one, text)
    text = re.sub(r"\[(NAME|DATE|WEB)\](?:[\s,&.’'()-]*\[\1\])+", r"[\1]", text)
    return re.sub(r"\s+([,.;:)])", r"\1", re.sub(r"\s+", " ", text)).strip()


def sentences(paragraphs: list[str]) -> list[str]:
    out = []
    for p in paragraphs:
        for s in re.split(r"(?<=[.!?])[\"”’]?\s+(?=[\"“A-Z\[])", p):
            if len(WORD.findall(s)) >= 4:
                out.append(s)
    return out


_flat = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "\u2013": "-", "\u2014": "-", "\u00a0": " "})


def quoted(quote: str, text: str, least: int = 4) -> bool:
    """Is the quote in the text word for word? Only spacing and curly quote marks may differ."""
    flat = lambda s: re.sub(r"\s+", " ", s.translate(_flat)).strip()
    q = flat(quote).strip('"')
    return len(q.split()) >= least and q in flat(text)
