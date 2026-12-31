"""Personal details are hidden from the model provider (audit D1). Code, not AI, finds them.

Before a model call, llm.chat replaces names, phone numbers, email addresses, ID numbers (policy, claim,
hospital, Aadhaar, PAN), dates of birth and addresses with placeholders such as [PERSON_1], and after
the call puts the real values back in the reply. The agents and the citation checks only ever see real
text, so a quote the model copied with a placeholder in it still matches its source exactly.

    hidden, key = mask_messages(messages)    # send `hidden`
    text = key.show(reply_text)              # real values back

What it finds: values after a label ("Patient name", "Policy No.", "DOB", "Address:"), after a title
("Mr.", "Smt.", "Dr."), and things with a fixed shape (phone, email, Aadhaar, PAN). What it does not:
a name typed with no label or title ("my husband Ramesh"), unless it is the patient's name given on the case
(`with known_names(case_input.get("patient_name")):`) or the client's (`with hide_client(client):`): those names
and their parts, and the client's phone and email however they are written, are hidden wherever they appear. Values that also appear in the knowledge base
(insurer helplines, Ombudsman office addresses, IRDAI officers) are public and are left as they are. Medical details are not hidden: the agents need
them. So this lowers what the provider sees; it does not make it safe to send real papers to a provider that
may train on them (docs/DEPLOY.md, "Before real users").

MASK_PERSONAL_DETAILS=off turns it off for local runs (to measure its effect on evals); a deployed app
(Cloud Run sets K_SERVICE) always masks.
"""
import copy
import functools
import json
import os
import re
from contextlib import contextmanager
from contextvars import ContextVar

KINDS = ("PERSON", "DOCTOR", "PHONE", "EMAIL", "ID_NUMBER", "DATE_OF_BIRTH", "ADDRESS")
PLACEHOLDER = re.compile(r"\[(" + "|".join(KINDS) + r")_(\d+)\]")

# A name: 1-4 capitalised words or initials ("Asha Verma", "R. Kale", "SUNIL S SHETH").
_TOKEN = r"[A-Z](?:[A-Za-z'\-]+|\.)?"
_NAME = rf"{_TOKEN}(?:[ \t]+{_TOKEN}){{0,3}}"
# Words that end a name: the next label on the same line ("Patient name Asha Verma Age / Sex 42 / F").
STOP_WORDS = {"age", "sex", "gender", "date", "dob", "uhid", "ip", "ipd", "opd", "bill", "policy", "claim",
              "address", "ward", "bed", "room", "consultant", "mobile", "phone", "contact", "tel", "email",
              "hospital", "relation", "relationship", "id", "no", "md", "mbbs", "ms", "dnb", "frcs", "the",
              "rs", "inr", "rupees", "sum", "nil", "yes", "not", "na", "none", "unknown"}
_TITLES = r"(?:Mr|Mrs|Ms|Miss|Shri|Sri|Smt|Kum|Kumari)\.?"
_PERSON_LABELS = (r"(?i:patient(?:'s)?[ \t]+name|name[ \t]+of[ \t]+(?:the[ \t]+)?(?:patient|insured|proposer|claimant)"
                  r"|insured(?:[ \t]+person)?[ \t]+name|member[ \t]+name|policy[ \t]?holder(?:[ \t]+name)?"
                  r"|proposer(?:[ \t]+name)?)[ \t]*[:\-]?"
                  r"|(?i:patient|insured|complainant|claimant|beneficiary|attendant|[SDWC][/.][ \t]?o)[ \t]*[:\-]")
_ID_LABELS = (r"(?i:(?:policy|claim|bill|member|card|certificate|customer|employee|patient|account|a/c|reference|ref"
              r"|registration|reg|regn|receipt|invoice|ip|ipd|mr|mrd|tpa|admission)\.?[ \t]*"
              r"(?:no\.?|number|num|id|#|code)|uhid|mrn|abha(?:[ \t]+(?:no\.?|number|id))?|ccn"
              r"|aadhaa?r(?:[ \t]+(?:no\.?|number))?|pan(?:[ \t]+(?:no\.?|number))?)")
_PATTERNS = [
    ("EMAIL", re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")),
    ("PHONE", re.compile(r"(?<![\w/.\-])(?:\+91[ \-]?|0)?[6-9]\d{4}[ \-]?\d{5}(?![\w/\-])")),
    ("PHONE", re.compile(r"(?<![\w/.\-])0\d{2,4}[ \-]\d{6,8}(?![\w/\-])")),
    ("ID_NUMBER", re.compile(r"(?<![\w/.\-])[2-9]\d{3}([ \-]?)\d{4}\1\d{4}(?![\w/\-])")),          # Aadhaar
    ("ID_NUMBER", re.compile(r"(?<![A-Za-z0-9])[A-Z]{5}\d{4}[A-Z](?![A-Za-z0-9])")),                # PAN
    ("ID_NUMBER", re.compile(rf"(?<![A-Za-z]){_ID_LABELS}[ \t]*[:\-.]?[ \t]*"
                             r"(?P<v>[A-Za-z0-9][A-Za-z0-9/\-.]*\d[A-Za-z0-9/\-.]*)")),
    ("DATE_OF_BIRTH", re.compile(r"(?i:\b(?:dob|d\.o\.b\.?|date[ \t]+of[ \t]+birth))[ \t]*[:\-.]?[ \t]*"
                                 r"(?P<v>\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}|\d{1,2}[ \t]+[A-Za-z]{3,9},?[ \t]+\d{4})")),
    ("ADDRESS", re.compile(r"(?i:\b(?:address|residing[ \t]+at|resident[ \t]+of))[ \t]*[:\-][ \t]*(?P<v>[^\n\"\\]{5,100})")),
    ("DOCTOR", re.compile(rf"\bDr\.?[ \t]+(?P<v>{_NAME})")),
    ("PERSON", re.compile(rf"\b{_TITLES}[ \t]+(?P<v>{_NAME})")),
    ("PERSON", re.compile(rf"(?<![A-Za-z])(?:{_PERSON_LABELS})[ \t]*(?:{_TITLES}[ \t]+)?(?P<v>{_NAME})")),
]
MIN_NAME_PART = 4      # parts of a found name this long are hidden on their own too ("Dear Ms. Verma")
MIN_KNOWN_PART = 3     # the same for a name the user gave: "Ram" too (it is known to be a name)
TITLES = {"mr", "mrs", "ms", "miss", "shri", "sri", "smt", "kum", "kumari", "dr", "master", "baby", "late"}
_known: ContextVar[tuple[str, ...]] = ContextVar("known_names", default=())
_known_contacts: ContextVar[tuple[tuple[str, re.Pattern], ...]] = ContextVar("known_contacts", default=())


@contextmanager
def known_names(*names: str | None):
    """Names the user gave (the patient's, on the case): hidden in every model call made inside, wherever they
    appear, with or without a label. Nested: the outer names stay."""
    clean = tuple(" ".join(n.split()) for n in names if n and n.strip() and '"' not in n and "\\" not in n)
    token = _known.set(_known.get() + clean)
    try:
        yield
    finally:
        _known.reset(token)


def active_names() -> tuple[str, ...]:
    return _known.get()


def _phone_pattern(phone: str) -> re.Pattern:
    """This number however it is written: spaces, dashes, dots or brackets between any digits, with or without
    +91, 0091 or 0 in front."""
    digits = re.sub(r"\D", "", phone)
    if len(digits) > 10:
        digits = re.sub(r"^(?:0091|91|0)(?=\d{10}$)", "", digits)
    return re.compile(r"(?<!\d)(?:(?:\+|00)?91[ \t\-.()]*|0[ \t\-.()]*)?" + r"[ \t\-.()]*".join(digits) + r"(?!\d)")


@contextmanager
def hide_client(client: dict | None):
    """Hides the client's name, phone and email in every model call made inside. None: a case with no client."""
    contacts = []
    if client and client.get("phone"):
        contacts.append(("PHONE", _phone_pattern(client["phone"])))
    if client and client.get("email"):
        contacts.append(("EMAIL", re.compile(re.escape(client["email"]), re.IGNORECASE)))
    token = _known_contacts.set(_known_contacts.get() + tuple(contacts))
    try:
        with known_names(client["name"] if client else None):
            yield
    finally:
        _known_contacts.reset(token)


def _known_values(name: str) -> list[str]:
    """The name as typed, in Title Case and in CAPITALS (papers print it either way), then its parts."""
    forms = list(dict.fromkeys((name, name.title(), name.upper())))
    parts = [p.strip(".,") for form in forms for p in form.split()]
    return forms + [p for p in dict.fromkeys(parts)
                    if len(p) >= MIN_KNOWN_PART and p.lower() not in STOP_WORDS | TITLES]


def enabled() -> bool:
    """On unless MASK_PERSONAL_DETAILS=off on a local run. Read when asked, so tests can change it."""
    if os.getenv("K_SERVICE"):
        return True
    return os.getenv("MASK_PERSONAL_DETAILS", "on").strip().lower() not in ("off", "0", "false", "no")


def _trim_name(name: str) -> str:
    words = name.split()
    for i, w in enumerate(words):
        if w.lower().rstrip(".") in STOP_WORDS or w.lower() in STOP_WORDS:
            words = words[:i]
            break
    return " ".join(words).rstrip(" -'")


def find(text: str) -> list[tuple[str, str]]:
    """The personal details in one text, in order: (kind, value)."""
    found = []
    for kind, pattern in _PATTERNS:
        for m in pattern.finditer(text):
            value = m.group("v") if "v" in pattern.groupindex else m.group(0)
            if kind in ("PERSON", "DOCTOR"):
                if re.search(r"(?i)\bsum[ \t]*$", text[max(0, m.start() - 6):m.start()]):
                    continue                 # "Sum Insured: Reduction or ..." is not a person
                value = _trim_name(value)
            value = value.strip().rstrip(".,;:-/ ")
            if len(value) >= 3 and '"' not in value and "\\" not in value:
                found.append((m.start(), kind, value))
    found.sort()
    return [(k, v) for _, k, v in found]


@functools.cache
def public_values() -> frozenset[str]:
    """Values found in the knowledge base (data/processed): public, so not hidden. Empty before ingest."""
    from backend.ingest.pdf_reader import OUT_FILE
    if not OUT_FILE.exists():
        return frozenset()
    found = set()
    for line in OUT_FILE.read_text(encoding="utf-8").splitlines():
        if line.strip():
            found.update(value for _, value in find(json.loads(line).get("text") or ""))
    return frozenset(found)


class Key:
    """Placeholder <-> real value for one model call."""

    def __init__(self):
        self.values: dict[str, str] = {}      # real value -> placeholder
        self.real: dict[str, str] = {}        # placeholder -> real value
        self._next = dict.fromkeys(KINDS, 1)
        self._pattern = None

    def add(self, kind: str, value: str) -> None:
        if value in self.values:
            return
        placeholder = f"[{kind}_{self._next[kind]}]"
        self._next[kind] += 1
        self.values[value] = placeholder
        self.real[placeholder] = value
        self._pattern = None

    def skip_numbers_in(self, text: str) -> None:
        """Text that already contains "[PERSON_3]" keeps it: new placeholders are numbered after it."""
        for m in PLACEHOLDER.finditer(text):
            self._next[m.group(1)] = max(self._next[m.group(1)], int(m.group(2)) + 1)

    def hide(self, text: str) -> str:
        if not self.values or not text:
            return text
        if self._pattern is None:
            # Whole words only; a phone number also when letters touch it ("Mob9876543210").
            edges = {v: (r"(?<!\d)", r"(?!\d)") if p.startswith("[PHONE_") else
                     (r"(?<![A-Za-z0-9])", r"(?![A-Za-z0-9])") for v, p in self.values.items()}
            longest_first = sorted(self.values, key=len, reverse=True)
            self._pattern = re.compile("|".join(edges[v][0] + re.escape(v) + edges[v][1] for v in longest_first))
        return self._pattern.sub(lambda m: self.values[m.group(0)], text)

    def show(self, text: str | None, in_json: bool = False) -> str | None:
        """Real values back. in_json: the text is JSON (tool-call arguments), so values are escaped for it."""
        if not self.real or not text:
            return text

        def back(m):
            value = self.real.get(m.group(0))
            if value is None:
                return m.group(0)
            return json.dumps(value)[1:-1] if in_json else value
        return PLACEHOLDER.sub(back, text)


def _texts(message: dict):
    """Every text in a chat message, as (getter, setter) pairs over a copy."""
    content = message.get("content")
    if isinstance(content, str):
        yield content, lambda t, m=message: m.__setitem__("content", t)
    elif isinstance(content, list):
        for part in content:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                yield part["text"], lambda t, p=part: p.__setitem__("text", t)
    for call in message.get("tool_calls") or []:
        fn = call.get("function") if isinstance(call, dict) else None
        if isinstance(fn, dict) and isinstance(fn.get("arguments"), str):
            yield fn["arguments"], lambda t, f=fn: f.__setitem__("arguments", t)


def mask_messages(messages: list[dict]) -> tuple[list[dict], Key]:
    """A copy of the messages with personal details replaced, and the key to put them back."""
    out = [copy.deepcopy(m) if isinstance(m, dict) else m for m in messages]
    key = Key()
    if not enabled():
        return out, key
    texts = [(text, setter) for m in out if isinstance(m, dict) for text, setter in _texts(m)]
    for text, _ in texts:
        key.skip_numbers_in(text)
    for name in _known.get():            # first, so the patient is [PERSON_1]
        for value in _known_values(name):
            key.add("PERSON", value)
    for kind, pattern in _known_contacts.get():
        for text, _ in texts:
            for m in pattern.finditer(text):
                key.add(kind, m.group(0))
    names, public = [], public_values()
    for text, _ in texts:
        for kind, value in find(text):
            if value in public:
                continue
            key.add(kind, value)
            if kind in ("PERSON", "DOCTOR"):
                names.append((kind, value))
    for kind, value in names:          # "Dear Ms. Verma" after "Patient name Asha Verma"
        for part in value.split():
            if len(part) >= MIN_NAME_PART and part.lower() not in STOP_WORDS:
                key.add(kind, part)
    for text, setter in texts:
        setter(key.hide(text))
    return out, key
