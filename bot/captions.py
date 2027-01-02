"""The title shown above the credit and the hashtags.

clean() keeps the creator's own title and drops what makes no sense on your account: lists of
tagged friends, "request @someone", "pls no flop", decorations, links, hashtags. When nothing
usable is left it returns "", and fallback() names the clip after its subject ("Fulgrim edit").
"""
import re
import unicodedata
from functools import lru_cache

from . import variety

# the creator talking to their own followers, or about the making of the video
CHATTER = re.compile(
    r"\b(repost\w*|flop\w*|follow\w*|subscrib\w*|like and|link in bio|in bio|full (vid|video|version)|part \d+|credits?|"
    r"sound|song|music|audio|edit by|my edit|low effort|tiktok|fyp|bullsh\w*|fuck\w*|shit\w*|bitch\w*|n[i1]gg\w*|"
    r"request\w*|moots?|mutuals?|collabs?|filler|re-?upload\w*|upload\w*|drafts?|bored|proud of|(quick|lazy|random|rushed) edit|"
    r"next (guys|time|video|vid|edit)|hop(ped)? on|views|shadow ?ban\w*|struck down|algorithm|(use|check) the comments|"
    r"commission\w*|asking for|asked (me|for)|so here you go|o algo|ran out of|my goats?|my (channel|page|account|friends?|first|last)|"
    r"(another|making|made|make|posting|posted) (this|another|an? edit)|banner update|not feeling|idk|ngl|lowkey tired|yaoi|"
    r"intro by|voiced? ?-?(by|over|act\w*)|thanks to|thank you|shout ?out|bit late|(didn'?t|haven'?t|not) post\w*|(got|was|been) removed|taken down|"
    r"(other|only|first|last|next|this|these|non-warhammer) edits?|this page|my youtube|thanksgiving|halloween|f+u+k+|"
    r"smash|sorry (for|about)|hope (you|y'?all)|found (this|a|an|some)|give(ing)? credit|art(ist)? ?by|artists?:|i'?m back+|merry christmas|happy new year|"
    r"suggestions?|i'?m (slowly|still|currently|continuing|working)|(i'?ve|i have) (been )?work(ed|ing)|"
    r"had to (give|try)|not great at|old (animati(on|c)s?|videos?|edits?)|(what|not sure) (to|what to|if i should) (do|make) next|took (me )?(so|too|way) long|fun to make)\b", re.I)
# where the credits of a voice-over begin, right after its title; a title between quotes, at the start
CREDITS = re.compile(r"\s*\b(voiced? ?(acted|acting)? ?(over)? ?by|comics? credits?|image origins?|would you want|art(work)? by|(original )?comic (strip )?by|written by)\b", re.I)
# where the credits of a song or an advert begin, after a title
ADVERT = re.compile(r"\s*\b(vocals (and|&) lyrics|lyrics by|check out my|(my )?affiliate link|use (my |promo )?code)\b.*", re.I | re.S)
QUOTED = re.compile(r"\s*([“\"][^“”\"]{3,60}[”\"])\s*(?=\w)")
SPLIT = re.compile(r"\n+|\s*\|+\s*|\s+//+\s*|\s+\.\s+|\s+-\s+|[✧✦★☆•◆◇▪]+|[—–_=~]{3,}")

PRIMARCHS = {
    "Sanguinius": "sanguinius", "Angron": "angron", "Konrad Curze": r"curze|konrad|night ?haunter", "Perturabo": "perturabo",
    "Fulgrim": "fulgrim", "Guilliman": "guill?iman|gulliman|roboute", "Horus": r"\bhorus\b|horus ?lupercal", "Lorgar": "lorgar",
    "Magnus the Red": r"magnus ?the ?red|\bmagnus\b", "Leman Russ": "leman ?russ", "Lion El'Jonson": r"lion ?el|eljonson|\bthe lion\b",
    "Rogal Dorn": "rogal|\\bdorn\\b", "Vulkan": r"\bvulkan", "Ferrus Manus": "ferrus", "Corvus Corax": r"\bcorax|corvus",
    "Alpharius": "alpharius|omegon", "Jaghatai Khan": "jaghatai", "Mortarion": "mortarion"}
CHARACTERS = {
    "Abaddon": "abaddon", "Erebus": "erebus", "Khârn": r"\bkh[aâ]rn\b", "Belisarius Cawl": r"\bcawl\b", "Ghazghkull": "ghazghkull",
    "Saint Celestine": "celestine", "Yvraine": "yvraine", "Lucius": r"\blucius\b", "Ahriman": "ahriman", "Typhus": r"\btyphus\b",
    "Marneus Calgar": "calgar", "Trazyn": "trazyn", "Eisenhorn": "eisenhorn", "Sigismund": "sigismund",
    "The Emperor": "emperor ?of ?mankind|god ?emperor|big ?e\\b", "Ciaphas Cain": "ciaphas", "Tyberos": "tyberos",
    "Dante": r"\bdante\b", "Mephiston": "mephiston", "Rylanor": "rylanor", "Eidolon": "eidolon", "Malcador": "malcador",
    "Loken": r"\bloken\b", "Ka'Bandha": "ka.?bandha"}
CHAPTERS = {
    "Black Templars": "black ?templar", "Blood Angels": "blood ?angel", "Dark Angels": "dark ?angel", "Ultramarines": "ultramarine",
    "World Eaters": "world ?eater", "Iron Warriors": "iron ?warrior", "Iron Hands": "iron ?hand", "Night Lords": "night ?lord",
    "Death Guard": "death ?guard", "Thousand Sons": "thousand ?son", "Emperor's Children": "emperor'?s ?child", "Word Bearers": "word ?bearer",
    "Alpha Legion": "alpha ?legion", "Salamanders": "salamander", "Raven Guard": "raven ?guard", "White Scars": "white ?scar",
    "Imperial Fists": "imperial ?fist", "Space Wolves": "space ?wol", "Black Legion": "black ?legion", "Sons of Horus": "sons ?of ?horus|luna ?wol",
    "Grey Knights": "gr[ea]y ?knight", "Deathwatch": "deathwatch", "Blood Ravens": "blood ?raven", "Red Corsairs": "red ?corsair",
    "Flesh Tearers": "flesh ?tearer", "Lamenters": "lamenter", "Carcharodons": "carcharodon|space ?shark"}
FACTIONS = {
    "Death Korps of Krieg": "krieg|dkok", "Cadians": r"cadia", "Catachan": "catachan",
    "Imperial Guard": "imperial ?guard|astra ?militarum|guardsm[ae]n", "Adeptus Mechanicus": "mechanicus|tech ?priest|admech|skitarii",
    "Adeptus Custodes": "custod", "Sisters of Battle": "sisters ?of ?battle|sororitas", "Necrons": "necron", "Tyranids": "tyranid",
    "Orks": r"(?<![a-z])ork[sz]?(?![a-z])|orks?(40k|warhammer)|waaagh", "Genestealer Cults": "genestealer", "T'au": r"(?<![a-z])t'?au(?![a-z])",
    "Drukhari": "drukhari|dark ?eldar", "Aeldari": r"\baeldari|\beldar", "Inquisition": "inquisit", "Adeptus Arbites": "arbites",
    "Imperial Knights": "imperial ?knight", "Titans": r"titanicus|\btitans?\b", "Dreadnoughts": "dreadnought", "Khorne": "khorne",
    "Nurgle": "nurgle", "Tzeentch": "tzeentch", "Slaanesh": "slaanesh", "Chaos": r"(?<![a-z])chaos"}


def _letters(text: str) -> int:
    return sum(ch.isalpha() for ch in text)


def _part(text: str) -> str:
    """One piece of the description as a title, or "" when it is not one."""
    text = re.split(r"(?<!\w)@", text)[0]                       # tagged friends, and all that follows
    text = ADVERT.sub("", text)
    text = re.sub(r"^\s*part \d+\s*(of|:|-|–)?\s+", "", text, flags=re.I)
    if CHATTER.search(text):                                    # keep the sentences before the chatter
        good = re.split(r"(?<=[.!?…)])\s+(?=[A-Z(])", text)
        while good and CHATTER.search(" ".join(good)):
            good.pop()
        text = " ".join(good) or text
    text = re.sub(r"\s*[(\[][^()\[\]]*[)\]]", lambda m: "" if CHATTER.search(m.group()) else m.group(), text)
    if text.count("(") > text.count(")"):
        text = text[:text.rfind("(")]
    if len(text) > 90:                                          # a long text: its first sentence
        first = re.split(r"(?<=[.!?…])\s+", text)[0]
        text = first if len(first.split()) >= 3 else text
    if len(text) > 120:
        text = text[:119].rsplit(" ", 1)[0].rstrip(" ,;:")
        pause = max(text.rfind(x) for x in (", ", "; ", " - ", " – ", " | "))
        text = text[:pause] if pause >= 60 else text + "…"      # ('..., from the book "Betrayer", all rights to Games…')
    text = re.sub(r"\s+", " ", text).strip(" -|·:,;/\\\"“”" if text.count('"') % 2 else " -|·:,;/\\")
    text = re.sub(r"(?<!\.)\.$|\s*(\.\.\.)$", "", text).strip()
    words = re.findall(r"[^\W\d_]+", text)
    if CHATTER.search(text) or _letters(text) < 5 or len(words) == 1 and len(words[0]) < 6:
        return ""
    if re.search(r"\b(by|with|from|to|into|and|the|of|for|ft|feat|via)$", text, re.I):
        return ""                                               # cut before a tagged friend: "Chibi by"
    if {w.lower() for w in words} <= {"warhammer", "wh", "k", "edit", "edits", "meme", "memes", "the", "a", "new", "an",
                                      "dramatic", "reading", "comic", "webcomic", "dub", "fan"}:
        return ""                                               # says nothing: named after its subject instead
    if sum(unicodedata.name(ch, "").startswith(("LATIN", "GREEK")) for ch in text if ch.isalpha()) < 0.7 * _letters(text):
        return ""                                               # 𝕗𝕒𝕟𝕔𝕪 letters
    return text


def clean(clip: dict) -> str:
    """The creator's title without the noise, or ""."""
    title, desc = clip.get("title") or "", clip.get("description") or ""
    cut = title.rstrip().endswith(("...", "…"))
    text = desc if desc and (clip.get("platform") == "tiktok" or cut) else title
    text = re.sub(r"\(?\s*\b(full (version|video|vid|animation)|watch (it )?(here|on \w+))\s*:?\s*(https?://|www\.)\S+", "", text, flags=re.I)
    text, voiced = re.sub(r"(https?://|www\.)\S+", "", text), variety.VOICE.search(text)
    text = re.sub(r"#\S*|[\u200b\u200c\u200e\u200f\u2060\ufeff【】]", "", text)     # hashtags, invisible characters, brackets
    if voiced:
        start = QUOTED.match(text)
        text = start.group(1) if start else CREDITS.split(text)[0]
        if any(re.fullmatch(rf"\W*({rx})s?\W*", text, re.I) for rx in CHAPTERS.values()):
            return ""                                           # "NightLords": "Night Lords voice over" is better
    for p in SPLIT.split(text):
        good = _part(p or "")
        if good:
            return good
    return ""


@lru_cache(maxsize=4096)
def people(text: str) -> frozenset:
    """The characters named in a title, not in its hashtags or its credits."""
    text = re.sub(r"[@#]\S+", " ", text)
    return frozenset(n for n, rx in (PRIMARCHS | CHARACTERS).items() if re.search(rx, text, re.I))


def fallback(clip: dict) -> str:
    """A title made from the subject of the clip."""
    text = " ".join(str(clip.get(k) or "") for k in ("title", "description")).lower()
    text = re.sub(r"@\S+", " ", text)                           # "@LorgarFan" is a friend, not the subject

    def found(names):
        return [n for n, rx in names.items() if re.search(rx, text, re.I)]
    primarchs, others, chapters, factions = (found(x) for x in (PRIMARCHS, CHARACTERS, CHAPTERS, FACTIONS))
    if len(primarchs) > 2:
        who = "Primarchs"
    elif primarchs or others:
        who = " & ".join((primarchs + others)[:2])
    elif len(chapters) > 2:
        who = "Space Marines"
    elif chapters:
        who = " & ".join(chapters)
    elif 1 <= len(factions) <= 2:
        who = " & ".join(factions)
    else:
        who = "Warhammer 40k"
    known = clip.get("kind") or variety.style(text)
    kind = {"meme": "meme", "edit": "edit", "lore": "lore", "animation": "animation", "voice-over": "voice over"}.get(known, "")
    if not clip.get("kind") and variety.VOICE.search(text) and not variety.JOKE.search(re.sub(r"#\S+", " ", text)):
        kind = "voice over"
    if who == "Warhammer 40k":
        return f"{who} {kind or 'edit'}"
    return f"{who} {kind}" if kind else f"{who} | Warhammer 40k"
