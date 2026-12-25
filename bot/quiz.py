"""Quiz videos of our own, for the Snapchat accounts: another game every time, and never the same question twice.

    python -m bot.quiz foot 3 work/quiz       writes the recipes of the next 3 football videos
    python -m bot.quiz count                  how many questions are left in each game

quiz/bank/*.txt is what we know: players, clubs, matches, heroes, series... Each function below makes
questions out of it, every one with a key. data/quiz.json remembers the keys already used, so a question does
not come back, and which games were played, so they take turns. Four games are drawn at random: they never run
out. The drawing is done by quiz/make.mjs.
"""
import json
import random
import re
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from .state import ROOT

BANK = ROOT / "quiz" / "bank"
MEMORY = ROOT / "data" / "quiz.json"
REST = 14                               # a name does not come back before this many videos
BACK = 600                              # nor a question, and only when its kind has nothing new left


# ---------- what we know ----------
@lru_cache(None)
def rows(name: str) -> list[list[str]]:
    lines = (BANK / f"{name}.txt").read_text(encoding="utf-8").splitlines()
    return [[c.strip() for c in line.split("|")] for line in lines if line.strip() and not line.startswith("#")]


def shirt(text: str) -> dict:
    """"#e30613 #fff stripes #fff ink=#111" -> what foot.js draws."""
    parts, more = [p for p in text.split() if "=" not in p], dict(p.split("=") for p in text.split() if "=" in p)
    return {**dict(zip(("base", "trim", "mark", "with"), parts)), **more}


@lru_cache(None)
def nations() -> dict:
    return {r[0]: {"name": r[1], "shirt": shirt(r[2])} for r in rows("nations")}


@lru_cache(None)
def clubs() -> dict:
    keys = ("name", "flag", "shirt", "city", "founded", "stadium", "nick")
    out = {r[0]: dict(zip(keys, r[1:] + [""] * 7)) for r in rows("clubs")}
    for c in out.values():
        c["shirt"] = shirt(c["shirt"])
    return out


@lru_cache(None)
def players() -> dict:
    out = {}
    for r in rows("players"):
        flag, _, club = r[3].partition(":")
        every = [c.lstrip("-") for c in r[6].split()]
        out[r[0]] = {"name": r[0], "shirt": r[1], "number": r[2], "flag": flag, "kit": club or f"n-{flag}", "place": r[4], "born": int(r[5]),
                     "clubs": [c for c in r[6].split() if c[0] != "-"], "every": set(every), "fact": r[7], "hint": r[8],
                     "level": int(r[9][0]), "active": "*" in r[9], "partial": "~" in r[9]}
    for name, caps, goals in rows("stats"):
        out[name].update(caps=int(caps or 0), goals=int(goals or 0))
    return out


@lru_cache(None)
def fame() -> Counter:
    """How often a club is in the careers we know: the famous ones make easy questions."""
    return Counter(c for p in players().values() for c in p["every"])


@lru_cache(None)
def titles() -> dict:
    keys = ("name", "year", "episodes", "pic", "color", "creator", "studio", "level", "film")
    return {r[0]: {**dict(zip(keys, r[1:] + [""])), "level": int(r[8]), "film": len(r) > 9} for r in rows("titles")}


@lru_cache(None)
def heroes() -> dict:
    out = {}
    for name, code, color, clues, fact, level in rows("heroes"):
        out[name] = {"name": name, "code": code, "from": titles()[code]["name"], "color": color, "deep": darker(color), "fact": fact, "level": int(level),
                     "clues": [dict(zip(("pic", "text"), c.strip().split(": ", 1))) for c in clues.split(" ; ")]}
    return out


def darker(color: str) -> str:
    return "#" + "".join(f"{int(int(color[i:i + 2], 16) * .3):02x}" for i in (1, 3, 5))


def face(name: str) -> dict:
    """A name and its picture: a nation, a club, a player (with "xx" in front when we only know the country)."""
    flags, shirts = {n["name"]: f for f, n in nations().items()}, {c["name"]: k for k, c in clubs().items()}
    if name in flags:
        return {"text": name, "pic": f"flag:{flags[name]}"}
    if name in shirts:
        return {"text": name, "pic": f"kit:{shirts[name]}"}
    if name in players():
        return {"text": name, "flag": players()[name]["flag"]}
    code, _, rest = name.partition(" ")
    return {"text": rest, "flag": code} if code in nations() and rest else {"text": name}


side = lambda code: {"text": clubs()[code]["name"], "pic": f"kit:{code}"} if code in clubs() else {"text": nations()[code]["name"], "pic": f"flag:{code}"}


class Q:
    """A question that could be asked: its key, how hard it is (1 to 3), who it is about, and how to write it."""
    def __init__(self, key, level, who, write, **more):
        self.key, self.level, self.who, self.write, self.more = key, max(1, min(3, level)), who, write, more


def four(rnd, right: dict, wrong: list[dict], **q) -> dict:
    """The answers in any order, and which one is right."""
    options = [right, *wrong]
    rnd.shuffle(options)
    if not all(o.get("pic") for o in options):              # a picture for each of them, or for nobody
        options = [{k: v for k, v in o.items() if k != "pic"} for o in options]
    if not all(o.get("flag") for o in options):
        options = [{k: v for k, v in o.items() if k != "flag"} for o in options]
    return {**q, "options": options, "right": next(i for i, o in enumerate(options) if o["text"] == right["text"])}


def pick(rnd, pool, n: int, near=None) -> list:
    """n different ones; with near, among the closest."""
    pool = list(dict.fromkeys(pool))
    if near:
        pool = sorted(pool, key=near)[:max(n * 3, 8)]
    return rnd.sample(pool, n)


# ---------- football ----------
PLACE = {"GK": "GOALKEEPER", "DF": "DEFENDER", "MF": "MIDFIELDER", "FW": "FORWARD"}


def seen(p: dict) -> dict:
    """What appears with the answer: the shirt, the number, the country."""
    club = clubs().get(p["kit"])
    s = club["shirt"] if club else nations()[p["flag"]]["shirt"]
    return {"name": p["name"], "shirt": p["shirt"], "number": p["number"], "kit": p["kit"], "flag": p["flag"], "fact": p["fact"], "colors": ["#ffffff", s["base"], s.get("with") or s["trim"]]}


def path(rnd):
    """The clubs of a player, one after the other."""
    for p in players().values():
        alone = sum(set(p["clubs"]) <= x["every"] for x in players().values()) == 1    # nobody else wore all these shirts
        if 3 <= len(p["clubs"]) <= 8 and alone:
            show = [{"text": clubs()[c]["name"], "kit": c, "flag": clubs()[c]["flag"]} for c in p["clubs"]]
            yield Q(f"path:{p['name']}", p["level"], p["name"], lambda p=p, show=show: {"clubs": show, **seen(p)})


def opened(rnd, name: str, level: int) -> dict | None:
    """The letters shown from the start, then one by one: enough of them stay hidden until the answer."""
    spots = [i for i, x in enumerate(name) if x.isalnum()]
    if len(spots) < 7:
        return None
    rnd.shuffle(spots)
    start = round(len(spots) * {1: .3, 2: .2, 3: .1}[level])
    return {"open": spots[:max(start, len(spots) - 3)], "start": start}


def letters_foot(rnd):
    for p in players().values():
        if (o := opened(rnd, p["name"], p["level"])) and max(map(len, p["name"].split())) <= 12:
            yield Q(f"letters:{p['name']}", p["level"], p["name"], lambda p=p, o=o: {
                "ask": "WHO IS THIS PLAYER?", "hints": [{"text": f"{PLACE[p['place']]}, BORN IN {p['born']}", "pic": f"flag:{p['flag']}"}], **o, **seen(p)})


def clues_foot(rnd):
    for p in players().values():
        known = sorted((c for c in p["clubs"] if c != p["kit"]), key=lambda c: fame()[c])
        if known:                                           # the least famous club first: it does not give the name away
            c = known[0]
            yield Q(f"clues:{p['name']}", p["level"], p["name"], lambda p=p, c=c: {
                "ask": "WHO IS IT?", "clues": [{"text": f"{PLACE[p['place']]}, BORN IN {p['born']}", "pic": f"flag:{p['flag']}"},
                                                 {"text": f"PLAYED FOR {clubs()[c]['name']}", "pic": f"kit:{c}"}, {"text": p["hint"], "pic": "light-bulb"}], **seen(p)})


def both(rnd):
    """Two shirts, one player who wore them. The others wore neither, or one of them if their career is over."""
    for p in players().values():
        for a in p["clubs"]:
            for b in p["clubs"]:
                if a >= b or min(fame()[a], fame()[b]) < 6:
                    continue
                def write(p=p, a=a, b=b):
                    ok = [x for x in players().values() if x["name"] != p["name"] and not x["partial"] and x["flag"] != p["flag"]
                          and len({a, b} & x["every"]) <= (0 if x["active"] else 1)]
                    one = [x for x in ok if {a, b} & x["every"]]
                    few = pick(rnd, [x["name"] for x in one], min(2, len(one)))
                    rest = pick(rnd, [x["name"] for x in ok if x["name"] not in few and x["level"] <= p["level"]], 3 - len(few), near=lambda n: abs(players()[n]["born"] - p["born"]))
                    return four(rnd, face(p["name"]), [face(n) for n in few + rest], ask="WHO PLAYED FOR BOTH?", pics=[f"kit:{a}", f"kit:{b}"], fact=p["fact"])
                hard = p["level"] + (min(fame()[a], fame()[b]) < 14)
                yield Q(f"both:{p['name']}:{a}:{b}", hard, p["name"], write)


def never(rnd):
    """Three clubs are right, the fourth one never was. Only careers that are over, and that we know in full."""
    big = [c for c in clubs() if fame()[c] >= 10]
    for p in players().values():
        real = [c for c in p["clubs"] if fame()[c] >= 3]
        if p["active"] or p["partial"] or len(set(real)) < 3:
            continue
        def write(p=p, real=real):
            three = pick(rnd, real, 3)
            lands = {clubs()[c]["flag"] for c in three}
            odd = pick(rnd, [c for c in big if c not in p["every"] and clubs()[c]["flag"] in lands] or [c for c in big if c not in p["every"]], 1)[0]
            return four(rnd, side(odd), [side(c) for c in three], ask=f"{p['name']}: WHICH CLUB IS WRONG?", fact=p["fact"], odd=True)
        yield Q(f"never:{p['name']}", p["level"], p["name"], write)


CUPS = {"wc": "THE WORLD CUP", "euro": "THE EURO", "copa": "THE COPA AMERICA", "cl": "THE CHAMPIONS LEAGUE", "el": "THE EUROPA LEAGUE"}


def cup(kind):
    def make(rnd):
        list_ = [r for r in rows("finals") if r[0] == kind]
        often = Counter(r[3] for r in list_) + Counter(r[4] for r in list_)
        for _, year, _, win, lost, say, level in list_:
            def write(year=year, win=win, lost=lost, say=say):
                other = [c for c in often if c not in (win, lost)]
                near = lambda c: min(abs(int(r[1]) - int(year)) for r in list_ if c in (r[3], r[4]))
                name = "THE EUROPEAN CUP" if kind == "cl" and int(year) < 1993 else CUPS[kind]
                return four(rnd, side(win), [side(lost), *map(side, pick(rnd, other, 2, near=near))], ask=f"WHO WON {name} IN {year}?", fact=say)
            yield Q(f"{kind}:{year}", int(level), win, write)
    return make


def host(rnd):
    names = [r[2].partition(" ")[2] for r in rows("finals") if r[0] == "wc"]
    for kind, year, where, win, _, say, level in rows("finals"):
        flag, _, name = where.partition(" ")
        if kind == "wc" and name and "," not in name and year not in ("2002", "2026"):
            write = lambda year=year, name=name, win=win: four(rnd, face(name), [face(x) for x in pick(rnd, [x for x in names if x != name and "," not in x and face(x).get("pic")], 3)],
                                                               ask=f"WHERE WAS THE WORLD CUP OF {year}?", fact=f"{nations()[win]['name']} WON IT")
            if face(name).get("pic"):
                yield Q(f"host:{year}", int(level) + (int(year) < 1974), name, write)


def champion(rnd):
    by = defaultdict(Counter)
    for league, _, code, _ in rows("champions"):
        by[league][code] += 1
    adj = {"ENGLAND": "ENGLISH", "SPAIN": "SPANISH", "ITALY": "ITALIAN", "GERMANY": "GERMAN", "FRANCE": "FRENCH"}
    for league, year, code, level in rows("champions"):
        yield Q(f"champ:{league}:{year}", int(level), code, lambda league=league, year=year, code=code: four(
            rnd, side(code), [side(c) for c in pick(rnd, [c for c in by[league] if c != code], 3)], ask=f"WHO WON THE {adj.get(league, league)} LEAGUE IN {year}?", fact=clubs()[code]["nick"] or f"THE CLUB OF {clubs()[code]['city']}" if clubs()[code]["nick"] or clubs()[code]["city"] else ""))


def award(rnd):
    names = {"ballon": "THE BALLON D'OR", "boot": "THE GOLDEN BOOT OF THE WORLD CUP", "best": "BEST PLAYER OF THE WORLD CUP"}
    for kind, year, who, say, level in rows("awards"):
        def write(kind=kind, year=year, who=who, say=say):
            near = {r[2]: abs(int(r[1]) - int(year)) for r in rows("awards") if r[0] == kind and r[2] != who}
            wrong = pick(rnd, [n for n in near if face(n)["text"] != face(who)["text"]], 3, near=near.get)
            verb = f"WHO WON {names[kind]} IN {year}?" if kind != "best" else f"{names[kind]} IN {year}?"
            return four(rnd, face(who), [face(n) for n in wrong], ask=verb, fact=say)
        yield Q(f"{kind}:{year}", int(level), face(who)["text"], write)


AREA = {f: i for i, flags in enumerate(("ar br uy cl co py pe ec bo ve mx us", "gb-eng gb-sct gb-wls ie", "rs hr ro bg ua cz sk hu pl ru gr tr si ba", "nl be dk se no fi ch at de", "sa ae qa jp cn kr au", "es pt it fr mc")) for f in flags.split()}


def neighbours(k: str, ok=lambda x: True) -> list:
    """Clubs one could take for this one: from the same country, or else from around there, the famous ones first."""
    c = clubs()[k]
    far = lambda x: 0 if clubs()[x]["flag"] == c["flag"] else 1 if AREA.get(clubs()[x]["flag"]) == AREA.get(c["flag"]) else 2
    every = sorted((x for x, o in clubs().items() if x != k and o["name"] != c["name"] and fame()[x] and ok(x)), key=lambda x: (far(x), -fame()[x]))
    home = [x for x in every if far(x) == 0]
    return (home if len(home) >= 3 else every)[:9]


SAME = {"chelsea": "birmingham everton mancity leicester portsmouth", "liverpool": "forest manutd", "inter": "atalanta", "barca": "levante", "villarreal": "cadiz", **dict.fromkeys("boca river sanlorenzo velez argentinos".split(), "racing independiente")}    # a nickname they share, or a city next door


def club_facts(rnd):
    """The stadium, the nickname, the city or the shirt of a club: find which one."""
    def write(kind, k):
        c = clubs()[k]
        wrong = [side(x) for x in pick(rnd, neighbours(k, lambda x: clubs()[x]["city"] != c["city"] and x not in SAME.get(k, "").split()), 3)]
        ask = {"ground": f"WHO PLAYS AT {c['stadium']}?", "nick": f"WHO ARE {c['nick']}?", "city": f"WHICH CLUB IS FROM {c['city']}?", "shirt": "WHOSE SHIRT IS THIS?"}[kind]
        if kind == "shirt":
            return four(rnd, {"text": c["name"]}, [{"text": x["text"]} for x in wrong], ask=ask, pics=[f"kit:{k}"], fact=f"{c['city']}, SINCE {c['founded']}" if c["founded"] and c["city"] else "")
        return four(rnd, side(k), wrong, ask=ask, fact=f"FOUNDED IN {c['founded']}" if c["founded"] else "")
    for k, c in clubs().items():
        easy = 1 if fame()[k] >= 14 else 2 if fame()[k] >= 6 else 3
        if c["stadium"]:
            yield Q(f"ground:{k}", easy, k, lambda k=k: write("ground", k))
        if c["nick"] and c["nick"].replace("THE ", "") not in c["name"] and c["name"] not in c["nick"]:
            yield Q(f"nick:{k}", easy + 1, k, lambda k=k: write("nick", k))
        if c["city"] and c["city"] not in c["name"] and c["name"] not in c["city"]:
            yield Q(f"city:{k}", easy + 1, k, lambda k=k: write("city", k))


def land(rnd):
    """Where is this club from? Its shirt, and four countries."""
    flags = Counter(c["flag"] for c in clubs().values())
    for k, c in clubs().items():
        if c["flag"] not in nations() or fame()[k] >= 16 or c["name"] in (nations()[c["flag"]]["name"], "MONACO"):
            continue
        yield Q(f"land:{k}", 1 if fame()[k] >= 6 else 2 if fame()[k] >= 3 else 3, k, lambda k=k, c=c: four(
            rnd, side(c["flag"]), [side(f) for f in pick(rnd, [f for f in flags if f != c["flag"] and f in nations()], 3)], ask=f"WHERE IS {c['name']} FROM?", fact=f"FOUNDED IN {c['founded']}" if c["founded"] else ""))


TWO = {"DIEGO COSTA": "br", "DECLAN RICE": "ie", "OLEG SALENKO": "ua su", "FERENC PUSKAS": "es", "JAMAL MUSIALA": "gb-eng", "DAVOR SUKER": "rs ba si yu", "ZVONIMIR BOBAN": "rs ba si yu"}    # also wore this shirt once


def country(rnd):
    """Which country did this player play for?"""
    near = {"at": "de ch hu", "ch": "at de fr", "se": "no dk fi", "no": "se dk is", "dk": "se no nl", "cz": "sk pl at", "hr": "rs si ba", "rs": "hr ba me", "ci": "cm sn gh", "cm": "ci ng sn", "sn": "ci ml cm", "gh": "ng ci cm", "ng": "gh cm ci",
            "cl": "ar uy pe", "uy": "ar cl py", "co": "ec ve pe", "ar": "uy cl it", "br": "pt ar co", "pt": "br es fr", "ma": "dz tn fr", "dz": "ma tn fr", "be": "nl fr de", "nl": "be de dk", "gb-wls": "gb-eng ie gb-sct", "gb-sct": "gb-eng ie gb-wls", "ie": "gb-eng gb-wls gb-sct", "ua": "ru pl ro", "ro": "bg hu rs", "bg": "ro rs gr", "kr": "jp cn au", "jp": "kr cn au", "us": "ca mx au", "au": "nz us gb-eng", "tr": "gr de az", "gr": "tr cy it", "pl": "cz ua de"}
    for p in players().values():
        if p["level"] < 2 and p["flag"] in ("fr", "br", "ar", "es", "gb-eng", "de", "it", "pt"):
            continue
        def write(p=p):
            no = TWO.get(p["name"], "").split()
            close = [f for f in near.get(p["flag"], "").split() if f in nations() and f not in no][:2]
            rest = pick(rnd, sorted({x["flag"] for x in players().values()} - {p["flag"], *close, *no}), 3 - len(close))
            return four(rnd, side(p["flag"]), [side(f) for f in close + rest], ask=f"WHICH COUNTRY DID {p['name']} PLAY FOR?" if not p["active"] else f"WHICH COUNTRY FOR {p['name']}?", fact=p["fact"])
        yield Q(f"nation:{p['name']}", p["level"], p["name"], write)


def nickname(rnd):
    won = Counter(r[3] for r in rows("finals") if r[0] == "wc")
    for flag, nick, avoid in rows("teams"):
        others = [f for f, *_ in rows("teams") if f != flag and f not in avoid.split()]
        yield Q(f"team:{flag}", 1 if flag in "fr nl ma es br it uy gb-eng sn mx cm".split() else 2 if flag in "ar ng ci eg be de dz jp gh dk".split() else 3, flag,
                lambda flag=flag, nick=nick, others=others: four(rnd, side(flag), [side(f) for f in pick(rnd, others, 3)], ask=f"WHO ARE {nick}?", fact=f"{won[flag]} WORLD CUP{'S' * (won[flag] > 1)}" if won[flag] else ""))


def coach(rnd):
    every = rows("coaches")
    for who, team, what, year, level in every:
        def write(who=who, team=team, what=what, year=year):
            other = {r[0]: abs(int(r[3]) - int(year)) for r in every if r[0] != who and r[1] != team}
            s = side(team)
            also = next((side(r[1])["text"] for r in every if r[0] == who and r[1] != team), "")
            return four(rnd, {"text": who}, [{"text": x} for x in pick(rnd, other, 3, near=other.get)], ask=f"WHO COACHED {s['text']}? {what} {year}", pics=[s["pic"], "trophy"], sign=" ", fact=f"ALSO WON WITH {also}" if also else "")
        yield Q(f"coach:{team}:{what}:{year}", int(level), who, write)


def derby(rnd):
    for name, a, b, say, level in rows("derbies"):
        def write(name=name, a=a, b=b, say=say):
            if rnd.random() < .5:
                a, b = b, a
            others = pick(rnd, neighbours(b, lambda k: k != a), 3)
            return four(rnd, side(b), [side(k) for k in others], ask=f"{name}: {clubs()[a]['name']} AGAINST...", fact=say)
        yield Q(f"derby:{name}", int(level), name, write)


def record(rnd):
    for team, who, say, others, level in rows("records"):
        s = side(team)
        yield Q(f"record:{team}", int(level), face(who)["text"], lambda team=team, who=who, say=say, others=others, s=s: four(
            rnd, face(who), [face(x.strip()) for x in others.split(",")], ask=f"MOST GOALS EVER FOR {s['text']}?", pics=[s["pic"], "soccer-ball"], sign=" ", fact=say))


def asked(file, prefix):
    def make(rnd):
        for key, ask, right, wrong, say, level in rows(file):
            yield Q(f"{prefix}:{key}", int(level), right, lambda ask=ask, right=right, wrong=wrong, say=say: four(
                rnd, face(right) if prefix == "ask" else {"text": right}, [face(x.strip()) if prefix == "ask" else {"text": x.strip()} for x in wrong.split(",")], ask=ask, fact=say))
    return make


def against(rnd, items: list, key: str, ask: str, gap, write_value, more: dict | None = None, high=True, levels=None):
    """Duels between two of `items` ((name, value, picture)), far enough apart; the closer, the harder."""
    for _ in range(600):
        a, b = rnd.sample(items, 2)
        d = abs(a[1] - b[1])
        if d < gap[0]:
            continue
        x, y = sorted((a, b), key=lambda i: i[0])
        level = 1 if d >= gap[2] else 2 if d >= gap[1] else 3
        def write(a=a, b=b):
            right = 0 if (a[1] > b[1]) == high else 1
            return {"ask": ask, "sides": [{"text": i[0], "pic": i[2], "value": write_value(i[1])} for i in (a, b)], "right": right, "fact": "", **(more or {})}
        yield Q(f"{key}:{x[0]}:{y[0]}", level, x[0], write, also=y[0])


def older(rnd):
    yield from against(rnd, [(p["name"], p["born"], f"flag:{p['flag']}") for p in players().values() if p["level"] < 3], "older", "WHO IS OLDER?", (2, 4, 7), lambda v: f"BORN IN {v}", {"plain": True}, high=False)


def founded(rnd):
    yield from against(rnd, [(c["name"], int(c["founded"]), f"kit:{k}") for k, c in clubs().items() if c["founded"] and fame()[k] >= 3], "founded", "WHICH CLUB IS OLDER?", (6, 15, 30), lambda v: f"SINCE {v}", {"plain": True}, high=False)


def cup_goals(rnd):
    yield from against(rnd, [(p["name"], p["goals"], f"flag:{p['flag']}") for p in players().values() if p.get("goals", 0) >= 3], "wcgoals", "WHO SCORED MORE AT THE WORLD CUP?", (1, 3, 6), lambda v: f"{v} GOALS")


def caps(rnd):
    yield from against(rnd, [(p["name"], p["caps"], f"flag:{p['flag']}") for p in players().values() if p.get("caps")], "caps", "WHO PLAYED MORE FOR THEIR COUNTRY?", (12, 25, 45), lambda v: f"{v} MATCHES")


def cups_won(rnd):
    yield from against(rnd, [(clubs()[k]["name"], int(n), f"kit:{k}") for k, n, _ in rows("honours") if n], "cups", "WHO HAS MORE CHAMPIONS LEAGUES?", (1, 2, 4), lambda v: f"{v} WON" if v else "NOT ONE")


def leagues_won(rnd):
    yield from against(rnd, [(clubs()[k]["name"], int(n), f"kit:{k}") for k, _, n in rows("honours") if n], "titles", "WHO WAS CHAMPION MORE OFTEN?", (2, 5, 12), lambda v: f"{v} TITLES" if v > 1 else "1 TITLE", {"fact": "NATIONAL TITLES, UNTIL 2025"})


def truth(file, prefix, extra=None):
    def make(rnd):
        for say, right, picture, fact, level in rows(file):
            yield Q(f"{prefix}:{say}", int(level), say, lambda say=say, right=right, picture=picture, fact=fact: {"say": say, "pic": picture, "right": right == "T", "fact": fact}, right=right == "T")
        if extra:
            yield from extra(rnd)
    return make


def wore(rnd):
    """"X played for Y": true, or not. Only careers that are over, and that we know in full."""
    for p in players().values():
        if p["active"] or p["partial"] or p["level"] > 2 or len(p["clubs"]) < 2:
            continue
        for right in (True, False):
            def write(p=p, right=right):
                c = min(p["clubs"], key=lambda c: (fame()[c], c)) if right else pick(rnd, [c for c in clubs() if fame()[c] >= 14 and c not in p["every"]], 1)[0]
                last = clubs()[p["clubs"][-1]]["name"]
                return {"say": f"{p['name']} PLAYED FOR {clubs()[c]['name']}", "pic": f"kit:{c}", "right": right, "fact": p["fact"] if right else f"BUT DID PLAY FOR {last}"}
            yield Q(f"says:{p['name']}", p["level"] + 1, p["name"], write, right=right)


def number(file, prefix, extra=None):
    def make(rnd):
        for ask, value, unit, pics, say, level in rows(file):
            yield Q(f"{prefix}:{ask}", int(level), ask, lambda ask=ask, value=value, unit=unit, pics=pics, say=say: {"ask": ask, "pics": pics.split(), "value": value, "unit": unit, "fact": say})
        if extra:
            yield from extra(rnd)
    return make


def numbers_foot(rnd):
    for p in players().values():
        if p.get("goals", 0) >= 4:
            yield Q(f"wcg:{p['name']}", p["level"] + 1, p["name"], lambda p=p: {"ask": f"HOW MANY WORLD CUP GOALS FOR {p['name']}?", "pics": [f"flag:{p['flag']}", "soccer-ball"], "value": str(p["goals"]), "unit": "GOALS", "fact": p["fact"]})
    for k, c in clubs().items():
        if c["founded"] and fame()[k] >= 14:
            yield Q(f"born:{k}", 3, k, lambda k=k, c=c: {"ask": f"WHEN WAS {c['name']} FOUNDED?", "pics": [f"kit:{k}"], "value": c["founded"], "unit": "THE YEAR", "fact": f"IN {c['city']}" if c["city"] else ""})


def score(rnd):
    for date, title, a, x, y, b, say, level in rows("matches"):
        yield Q(f"match:{date}:{a}:{b}", int(level), title, lambda title=title, a=a, x=x, y=y, b=b, say=say: {"ask": title, "teams": [side(a), side(b)], "score": [int(x), int(y)], "fact": say}, also=a)


def top(file, prefix):
    def make(rnd):
        for key, ask, five, say, level in rows(file):
            def write(ask=ask, five=five, say=say):
                out = []
                for item in five.split(" ; "):
                    name, _, value = item.partition(" = ")
                    f = face(name.strip()) if prefix == "top" else {"text": name.strip()}
                    out.append({"text": f["text"], "value": value.strip(), **({"pic": f.get("pic") or f"flag:{f['flag']}"} if f.get("pic") or f.get("flag") else {})})
                if not all(r.get("pic") for r in out):
                    out = [{k: v for k, v in r.items() if k != "pic"} for r in out]
                return {"ask": ask, "rows": out, "fact": say}
            yield Q(f"{prefix}:{key}", int(level), key, write)
    return make


def ordered(rnd, items: list, key: str, ask: str, gap: int, value=str, high=True, fact=""):
    """Five of `items` to put in order; two of them are never closer than gap."""
    for _ in range(80):
        five = rnd.sample(items, 5)
        five.sort(key=lambda i: i[1], reverse=high)
        if min(abs(a[1] - b[1]) for a, b in zip(five, five[1:])) < gap:
            continue
        def write(five=five):
            mix = list(range(5))
            while any(m == i for i, m in enumerate(mix)):   # nobody starts at the right place
                rnd.shuffle(mix)
            return {"ask": ask, "rows": [{"text": n, "value": value(v), **({"pic": p} if p else {})} for n, v, p in five], "mix": mix, "fact": fact}
        yield Q(f"{key}:" + "+".join(sorted(i[0] for i in five)), 2, five[0][0], write)


def orders_foot(rnd):
    ps, cs = players().values(), clubs().items()
    yield from ordered(rnd, [(p["name"], p["born"], f"flag:{p['flag']}") for p in ps if p["level"] == 1], "rank-born", "FROM THE OLDEST TO THE YOUNGEST", 3, high=False)
    yield from ordered(rnd, [(p["name"], p["goals"], f"flag:{p['flag']}") for p in ps if p.get("goals", 0) >= 2], "rank-goals", "WORLD CUP GOALS: WHO HAS THE MOST?", 2)
    yield from ordered(rnd, [(p["name"], p["caps"], f"flag:{p['flag']}") for p in ps if p.get("caps") and p["level"] < 3], "rank-caps", "MATCHES FOR THEIR COUNTRY: MOST FIRST", 9)
    yield from ordered(rnd, [(c["name"], int(c["founded"]), f"kit:{k}") for k, c in cs if c["founded"] and fame()[k] >= 8], "rank-club", "FROM THE OLDEST CLUB TO THE NEWEST", 5, high=False)
    yield from ordered(rnd, [(clubs()[k]["name"], int(n), f"kit:{k}") for k, _, n in rows("honours") if n], "rank-titles", "NATIONAL TITLES UNTIL 2025: MOST FIRST", 2)


# ---------- anime ----------
def met(h: dict, pics: bool = True) -> dict:
    return {"name": h["name"], "from": h["from"] if h["from"] != h["name"] else "", "color": h["color"], "deep": h["deep"], "fact": h["fact"], **({"pics": [c["pic"] for c in h["clues"]]} if pics else {})}


def emoji(rnd):
    for h in heroes().values():
        yield Q(f"emoji:{h['name']}", h["level"], h["name"], lambda h=h: {**met(h, False), "clues": [c["pic"] for c in h["clues"]], "hint": f"HINT: {h['from']}"[:34]})


def clues_anime(rnd):
    for h in heroes().values():
        yield Q(f"clues:{h['name']}", h["level"], h["name"], lambda h=h: {"ask": "WHO AM I?", **met(h), "clues": h["clues"]})


def letters_anime(rnd):
    for h in heroes().values():
        if o := opened(rnd, h["name"], h["level"]):
            t = titles()[h["code"]]
            yield Q(f"letters:{h['name']}", h["level"], h["name"], lambda h=h, o=o, t=t: {"ask": "GUESS THE HERO", "hints": [{"text": t["name"], "pic": t["pic"]}, h["clues"][1]], **o, **met(h)})


FAMILY = [{"naruto", "shippuden"}, {"db", "dbz", "dbs"}]


def world(code: str) -> set:
    """The series told in one go: Naruto and Naruto Shippuden share their heroes."""
    return next((f for f in FAMILY if code in f), {code})


def origin(rnd):
    """Which anime is this hero from?"""
    for h in heroes().values():
        if h["name"] in h["from"] or h["from"] in h["name"] or h["name"].split()[0] in h["from"]:
            continue
        def write(h=h):
            other = [c for c, t in titles().items() if c not in world(h["code"]) and t["film"] == titles()[h["code"]]["film"] and t["level"] <= max(1, h["level"])]
            return four(rnd, {"text": h["from"]}, [{"text": titles()[c]["name"]} for c in pick(rnd, other, 3)], ask=f"WHICH ANIME IS {h['name']} FROM?", fact=h["fact"], color=h["color"], deep=h["deep"])
        yield Q(f"from:{h['name']}", h["level"], h["name"], write)


def cast(rnd):
    """Three from the same anime and one stranger, or the other way round."""
    by = defaultdict(list)
    for h in heroes().values():
        by[min(world(h["code"]))].append(h["name"])
    for code, names in by.items():
        t = titles()[code]
        names = [n for n in names if not any(len(w) > 3 and w in t["name"] for w in n.split())]
        for n in names:
            yield Q(f"who:{n}", t["level"], n, lambda n=n, t=t, code=code: four(rnd, {"text": n}, [{"text": x} for x in pick(rnd, [x for x in heroes() if heroes()[x]["code"] not in world(code) and heroes()[x]["level"] == 1], 3)],
                                                                             ask=f"WHO IS IN {t['name']}?", fact=heroes()[n]["fact"]))
        for i in range(min(4, len(names) // 3)):
            def write(names=names, t=t, code=code):
                odd = pick(rnd, [x for x in heroes() if heroes()[x]["code"] not in world(code) and heroes()[x]["level"] == 1], 1)[0]
                return four(rnd, {"text": odd}, [{"text": x} for x in pick(rnd, names, 3)], ask=f"WHO IS NOT IN {t['name']}?", odd=True, fact=f"{heroes()[odd]['from']}!")
            yield Q(f"odd:{code}:{i}", t["level"] + 1, code, write)


def power(rnd):
    for what, who, others, level in rows("tech"):
        yield Q(f"tech:{what}", int(level), who, lambda what=what, who=who, others=others: four(
            rnd, {"text": who}, [{"text": x.strip()} for x in others.split(",")], ask=f"WHO USES {what}?", fact=heroes()[who]["from"], color=heroes()[who]["color"], deep=heroes()[who]["deep"]))


def makers(rnd):
    """Who created it, which studio drew it: for those who know everything."""
    for what, ask, hard in (("creator", "WHO CREATED {}?", 2), ("studio", "WHICH STUDIO MADE {}?", 3)):
        every = {t[what] for t in titles().values() if t[what]}
        for code, t in titles().items():
            if t[what] and not (what == "creator" and t["film"]):
                yield Q(f"{what}:{code}", hard + (t["level"] - 1), code, lambda what=what, ask=ask, t=t, every=every: four(
                    rnd, {"text": t[what]}, [{"text": x} for x in pick(rnd, [x for x in every if x != t[what] and not (t[what] == "KYOTO ANIMATION" and x == "KYOTO")], 3)], ask=ask.format(t["name"]), fact=f"SINCE {t['year']}"))


def first(rnd):
    yield from against(rnd, [(t["name"], int(t["year"]), t["pic"]) for t in titles().values() if not t["film"]], "first", "WHICH ANIME CAME FIRST ON TV?", (2, 5, 10), str, {"plain": True}, high=False)


def longer(rnd):
    yield from against(rnd, [(t["name"], int(t["episodes"]), t["pic"]) for t in titles().values() if t["episodes"]], "longer", "WHICH ONE HAS MORE EPISODES?", (10, 40, 110), lambda v: f"{v} EPISODES")


def older_films(rnd):
    yield from against(rnd, [(t["name"], int(t["year"]), t["pic"]) for t in titles().values() if t["film"]], "film", "WHICH FILM CAME FIRST?", (2, 4, 9), str, {"plain": True}, high=False)


def numbers_anime(rnd):
    for code, t in titles().items():
        yield Q(f"year:{code}", t["level"] + 1, code, lambda t=t: {"ask": f"WHEN DID {t['name']} " + ("COME OUT?" if t["film"] else "START ON TV?"), "pics": [t["pic"]], "value": t["year"], "unit": "THE YEAR", "fact": "IN JAPAN"})


def orders_anime(rnd):
    ts = titles().values()
    yield from ordered(rnd, [(t["name"], int(t["year"]), t["pic"]) for t in ts if not t["film"] and t["level"] == 1], "rank-year", "FROM THE OLDEST ANIME TO THE NEWEST", 2, high=False, fact="FIRST EPISODE IN JAPAN")
    yield from ordered(rnd, [(t["name"], int(t["episodes"]), t["pic"]) for t in ts if t["episodes"]], "rank-eps", "EPISODES: THE LONGEST FIRST", 9)
    yield from ordered(rnd, [(t["name"], int(t["year"]), t["pic"]) for t in ts if t["film"]], "rank-film", "FROM THE OLDEST FILM TO THE NEWEST", 2, high=False)


# ---------- games for the eyes: drawn at random, so there is always a new one ----------
SHOWN = {"1st-place-medal": "GOLD MEDAL", "2nd-place-medal": "SILVER MEDAL", "3rd-place-medal": "BRONZE MEDAL", "fish-cake-with-swirl": "FISH CAKE", "beaming-face-with-smiling-eyes": "HAPPY ONE",
         "grinning-face": "BIG SMILE", "sun-with-face": "SUN", "hourglass-done": "EMPTY HOURGLASS", "hourglass-not-done": "RUNNING HOURGLASS", "t-rex": "T-REX", "t-shirt": "T-SHIRT"}
COLOURS = [["#e5262b", "#ff7a6b", "#8e0d14"], ["#2268e8", "#7fb2ff", "#0d317c"], ["#8a3df0", "#c79bff", "#43158a"], ["#ff8a1e", "#ffc27a", "#a34a00"], ["#17a65a", "#74e0a5", "#075c34"], ["#f0408f", "#ff9dc8", "#8f1450"]]
COVER = {"stripes": .55, "thin": .27, "hoops": .5, "band": .4, "wide": .55, "chest": .3, "half": .5, "checks": .5, "sleeves": .3, "sash": .33, "vee": .13}      # how much of a shirt its second colour takes


def rgb(c: str) -> tuple:
    c = c[1:] if len(c) == 7 else "".join(x * 2 for x in c[1:])
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


@lru_cache(None)
def apart(a: str, b: str) -> float:
    """How different two shirts look: under 20 nobody sees it, over 130 everybody does."""
    x, y = clubs()[a]["shirt"], clubs()[b]["shirt"]
    far = lambda p, q: sum((i - j) ** 2 for i, j in zip(rgb(p), rgb(q))) ** .5
    (p, p2, k), (q, q2, m) = ((s["base"], s.get("with") or s["trim"], COVER.get(s.get("mark"), 0)) for s in (x, y))
    if x.get("mark") == y.get("mark"):
        return (1 - k) * far(p, q) + k * far(p2, q2)
    return (1 - k) * (1 - m) * far(p, q) + k * (1 - m) * far(p2, q) + (1 - k) * m * far(p, q2) + k * m * far(p2, q2)


def different(theme):
    """A crowd of the same picture, and one that is not like the others."""
    size = {1: (5, 5), 2: (6, 6), 3: (8, 8)}
    def make(rnd):
        for level, (cols, rows_) in size.items():
            pairs = [r[1:3] for r in rows("alike") if r[0] == theme and int(r[3]) == level]
            some = [rnd.choice(pairs) for _ in range(10)]
            if theme == "foot":                                    # one shirt among the shirts of a club
                low, high = {1: (130, 260), 2: (80, 130), 3: (45, 72)}[level]
                for a in rnd.sample(sorted(clubs()), 14):
                    if near := [b for b in clubs() if b != a and low <= apart(a, b) < high]:
                        some.append([f"kit:{a}", f"kit:{rnd.choice(near)}"])
            for same, other in some:
                if other != "<" and rnd.random() < .5:
                    same, other = other, same
                place, kind = rnd.randrange(cols * rows_), same.partition(":")[0]
                name = lambda x: clubs()[x[4:]]["name"] if x[:4] == "kit:" else nations()[x[5:]]["name"] if x[:5] == "flag:" else SHOWN.get(x, x.removesuffix("-face").replace("-", " ").upper())
                ask = "WHICH ONE LOOKS THE OTHER WAY?" if other == "<" else f"WHICH {dict(kit='SHIRT', flag='FLAG').get(kind, 'ONE')} IS DIFFERENT?"
                fact = "IT LOOKED THE OTHER WAY" if other == "<" else f"IT WAS {name(other)}, NOT {name(same)}" if kind in ("kit", "flag") else f"THE {name(other)} WAS HIDING"
                yield Q(f"odd:{same}:{other}:{place}", level, f"eyes {same}", lambda a=same, b=other, p=place, c=cols, r=rows_, ask=ask, fact=fact: {
                    "ask": ask, "same": a, **({} if b == "<" else {"other": b}), "pics": [a] if b == "<" else [a, b], "cols": c, "rows": r, "at": p, "fact": fact}, also=f"eyes {other}" if other != "<" else f"eyes {same}")
    return make


def under(theme):
    """Something under a cup, and the cups move: where is it now?"""
    def make(rnd):
        things = [r for r in rows("things") if r[0] == theme]
        for level, (cups, moves) in {1: (3, 5), 2: (3, 8), 3: (4, 11)}.items():
            for _ in range(8):
                _, pic, one, *_ = things[0] if theme == "foot" and rnd.random() < .6 else rnd.choice(things)
                start = place = rnd.randrange(cups)
                swaps, still = [], 0
                while len(swaps) < moves:
                    a, b = rnd.sample(range(cups), 2)
                    if swaps and {a, b} == set(swaps[-1]) or still and place not in (a, b):      # never twice the same move, never two moves without it
                        continue
                    still = 0 if place in (a, b) else 1
                    place = b if place == a else a if place == b else place
                    swaps.append([a, b])
                yield Q(f"under:{pic}:{start}:{''.join(f'{a}{b}' for a, b in swaps)}", level, f"under {level}", lambda pic=pic, one=one, cups=cups, start=start, swaps=swaps, place=place, paint=rnd.choice(COLOURS): {
                    "ask": f"WHERE IS THE {one}?", "watch": f"FOLLOW THE {one}", "pic": pic, "cups": cups, "start": start, "swaps": swaps, "right": place, "paint": paint, "fact": f"IT WAS UNDER {'ABCD'[place]}"})
    return make


def flying(theme):
    """Things fly past: how many of them? Only some of them count."""
    def make(rnd):
        things, famous = [r for r in rows("things") if r[0] == theme], [c for c, _ in fame().most_common(60)]
        for level, (low, high, traps, long, size) in {1: (5, 8, 0, 1.6, 200), 2: (8, 12, 5, 1.35, 176), 3: (13, 18, 9, 1.15, 156)}.items():
            for _ in range(6):
                _, pic, _, many, roll, others = rnd.choice(things)
                others = [x.strip() for x in others.split(",")]
                if theme == "foot" and rnd.random() < .5:          # the shirts of one club, among others
                    club = rnd.choice(famous)
                    pic, many, roll, others = f"kit:{club}", f"{clubs()[club]['name']} SHIRTS", "", [f"kit:{c}" for c in famous if 90 <= apart(club, c)]
                    others = rnd.sample(others, 3)
                n = rnd.randint(low, high)
                step = 1.3 * size / (1080 + 2 * size) * long         # two of them on the same lane do not touch
                spots = [(lane, 1.05 + i * step) for lane in range(4) for i in range(int((4.85 - long - 1.05) / step) + 1)]
                flock = [[pic if i < n else rnd.choice(others), round(at, 3), lane, long, rnd.choice((1, 1.5, 2)) if roll and i < n else 0] for i, (lane, at) in enumerate(rnd.sample(spots, n + traps))]
                rnd.shuffle(flock)
                key = f"count:{pic}:{n}:{rnd.randrange(10 ** 6)}"
                yield Q(key, level, f"count {pic}", lambda pic=pic, many=many, others=others, n=n, traps=traps, size=size, flock=flock: {
                    "ask": "HOW MANY?", "watch": f"COUNT THE {many}", "pics": [pic, *sorted({f[0] for f in flock} - {pic})], "size": size, "flock": flock, "value": str(n), "fact": f"AND {traps} TRAPS" if traps else f"{n} {many}"})
    return make


def vanished(theme):
    """Look well: then one of them is not there any more."""
    def make(rnd):
        every = {"clubs": [{"text": clubs()[c]["name"], "pic": f"kit:{c}"} for c, _ in fame().most_common(110)], "countries": [{"text": n["name"], "pic": f"flag:{f}"} for f, n in nations().items() if f not in ("su", "kp", "ru")]} if theme == "foot" else {
            "anime": list({t["pic"]: {"text": t["name"], "pic": t["pic"]} for t in titles().values() if t["level"] < 3}.values())}
        every = {k: [x for x in v if len(x["text"]) < 16] for k, v in every.items()}      # what can be read on a small card
        for level, n in {1: 6, 2: 9, 3: 12}.items():
            for _ in range(5):
                what = rnd.choice(sorted(every))
                things, gone, after = rnd.sample(every[what], n), rnd.randrange(n), list(range(n))
                if level == 3:                                     # and all of them change places
                    rnd.shuffle(after)
                yield Q(f"gone:{things[gone]['text']}:{rnd.randrange(10 ** 6)}", level, f"gone {things[gone]['text']}", lambda what=what, things=things, gone=gone, after=after: {
                    "ask": f"WHICH {dict(clubs='CLUB', countries='COUNTRY', anime='ANIME')[what]} IS GONE?", "watch": "REMEMBER THEM ALL", "things": things, "gone": gone, "after": after, "fact": f"IT WAS {things[gone]['text']}"})
    return make


EYES = {"odd", "under", "count", "gone"}


def for_eyes(theme):
    ball = "BALL" if theme == "foot" else "DRAGON"
    return {
        "odd": ("odd", 3, different(theme), "Trouve l'intrus", [["FIND THE", "DIFFERENT ONE", "3 LEVELS"], ["HOW GOOD ARE", "YOUR EYES?", "5 SECONDS EACH"], ["ONE OF THEM", "IS A FAKE", "CAN YOU SEE IT?"]], "Find the different one in 5 seconds", ["eyes"]),
        "under": ("under", 3, under(theme), "Suis-le des yeux : où est-il ?", [["DO NOT", "BLINK", "WHERE IS IT NOW?"], ["FOLLOW", f"THE {ball}", "3 LEVELS"], ["NOBODY GETS", "LEVEL 3", "WHERE IS IT?"]], "Follow it with your eyes. Where is it now?", ["face-with-monocle"]),
        "count": ("count", 3, flying(theme), "Combien en as-tu vu ?", [["HOW MANY", "DO YOU SEE?", "3 LEVELS"], ["COUNT", "THEM ALL", "WATCH OUT FOR THE TRAPS"], ["FAST EYES", "ONLY", "HOW MANY ARE THERE?"]], "How many did you count?", ["eyes"]),
        "gone": ("gone", 3, vanished(theme), "Qui a disparu ?", [["MEMORY", "TEST", "3 SECONDS TO LOOK"], ["ONE OF THEM", "IS GONE", "WHICH ONE?"], ["HOW GOOD IS", "YOUR MEMORY?", "3 LEVELS"]], "Look for 3 seconds: which one is gone?", ["brain"]),
    }


# ---------- the videos ----------
FAN = {"foot": "FAN", "anime": "OTAKU"}
# kind: (game, rounds, where the questions come from, name in the app, hooks [line, BIG, line], description, pictures of the hook)
KINDS = {
    "foot": {
        "path": ("clubs", 3, path, "Devine le joueur avec ses clubs", [["GUESS THE PLAYER", "BY THE CLUBS", "3 LEVELS"], ["WHO PLAYED", "THERE?", "ONLY SHIRTS, NO NAME"], ["ONE CAREER", "ONE NAME", "CAN YOU FIND IT?"]], "Guess the player only by the clubs", []),
        "letters": ("letters", 3, letters_foot, "Complète le nom du joueur", [["COMPLETE", "THE NAME", "OF THE PLAYER"], ["CAN YOU READ", "THIS NAME?", "SOME LETTERS ARE GONE"], ["WHO IS", "THIS PLAYER?", "8 SECONDS EACH"]], "Can you complete the name of the player?", ["input-latin-uppercase"]),
        "clues": ("clues", 3, clues_foot, "3 indices, un joueur", [["GUESS WHO", "3 CLUES", "THE SOONER, THE MORE POINTS"], ["WHO", "AM I?", "FOOTBALL EDITION"], ["ONE CLUE IS", "ENOUGH?", "3 PLAYERS TO FIND"]], "3 clues, 1 player. How many points do you get?", ["magnifying-glass-tilted-left"]),
        "both": ("choice", 4, both, "Qui a joué pour les deux clubs ?", [["WHO PLAYED FOR", "BOTH CLUBS?", "4 QUESTIONS"], ["2 SHIRTS", "1 PLAYER", "WHO IS IT?"], ["ONLY ONE WORE", "THE 2 SHIRTS", "4 LEVELS"]], "Who played for both clubs?", ["two"]),
        "never": ("choice", 4, never, "Quel club est faux ?", [["ONE CLUB", "IS WRONG", "FIND IT"], ["WHERE DID THEY", "NEVER PLAY?", "4 PLAYERS"], ["3 TRUE", "1 LIE", "WHICH CLUB?"]], "One of these clubs is wrong. Can you find it?", ["thinking-face"]),
        "wc": ("choice", 4, cup("wc"), "Qui a gagné la Coupe du monde ?", [["WHO WON", "THE WORLD CUP?", "4 QUESTIONS"], ["WORLD CUP", "WINNERS", "DO YOU KNOW THEM?"]], "Who won the World Cup that year?", ["trophy"]),
        "cl": ("choice", 4, cup("cl"), "Qui a gagné la Ligue des champions ?", [["WHO WON THE", "CHAMPIONS LEAGUE?", "4 QUESTIONS"], ["CHAMPIONS LEAGUE", "WINNERS", "DO YOU REMEMBER?"]], "Who won the Champions League that year?", ["trophy", "stadium"]),
        "cups": ("choice", 4, lambda rnd: [q for k in ("euro", "copa", "el") for q in cup(k)(rnd)], "Qui a gagné la coupe ?", [["WHO WON", "THIS CUP?", "4 QUESTIONS"], ["EURO, COPA", "WHO WON?", "4 LEVELS"]], "Euro, Copa America, Europa League: who won?", ["trophy"]),
        "champion": ("choice", 4, champion, "Quel club a été champion ?", [["WHO WERE", "CHAMPIONS?", "4 LEAGUES, 4 YEARS"], ["WHO WON", "THE LEAGUE?", "4 QUESTIONS"]], "Who won the league that year?", ["trophy", "confetti-ball"]),
        "award": ("choice", 4, award, "Ballon d'Or et meilleurs joueurs", [["WHO WON THE", "BALLON D'OR?", "4 QUESTIONS"], ["THE BEST", "IN THE WORLD", "WHICH YEAR WAS WHOSE?"]], "Who won the golden trophy that year?", ["glowing-star", "trophy"]),
        "club": ("choice", 4, club_facts, "Stade, ville, surnom : quel club ?", [["WHICH", "CLUB IS IT?", "STADIUM, CITY, NICKNAME"], ["DO YOU KNOW", "THE CLUBS?", "4 QUESTIONS"], ["ONE STADIUM", "ONE CLUB", "4 LEVELS"]], "Stadium, city or nickname: which club is it?", ["stadium"]),
        "land": ("choice", 4, land, "De quel pays vient ce club ?", [["WHERE IS", "THIS CLUB FROM?", "4 QUESTIONS"], ["1 CLUB", "4 COUNTRIES", "PICK THE RIGHT ONE"]], "Which country is this club from?", ["world-map"]),
        "country": ("choice", 4, country, "Pour quel pays joue ce joueur ?", [["WHICH", "COUNTRY?", "4 PLAYERS"], ["1 PLAYER", "4 FLAGS", "WHICH ONE IS IT?"]], "Which country did they play for?", ["globe-showing-europe-africa"]),
        "nickname": ("choice", 4, nickname, "Le surnom des équipes nationales", [["WHO ARE", "THE LIONS?", "NICKNAMES OF TEAMS"], ["1 NICKNAME", "1 COUNTRY", "4 LEVELS"]], "Do you know the nicknames of the national teams?", ["lion"]),
        "coach": ("choice", 4, coach, "Quel entraîneur a gagné ?", [["WHO WAS", "THE COACH?", "4 BIG TITLES"], ["THE BOSS", "ON THE BENCH", "WHO WAS IT?"]], "Who was the coach of these champions?", ["clipboard", "trophy"]),
        "derby": ("choice", 4, derby, "Les derbys", [["DO YOU KNOW", "THE DERBIES?", "4 QUESTIONS"], ["THE BIGGEST", "RIVALS", "WHO PLAYS WHO?"]], "Do you know the biggest derbies?", ["fire", "crossed-swords"]),
        "record": ("choice", 4, record, "Le meilleur buteur de l'histoire", [["THE BEST", "SCORER EVER", "NATIONS AND CLUBS"], ["WHO SCORED", "THE MOST?", "4 QUESTIONS"]], "Who is the best scorer ever?", ["soccer-ball", "crown"]),
        "ask": ("choice", 4, asked("ask-foot", "ask"), "Culture foot", [["ONLY FOR", "REAL FANS", "4 QUESTIONS"], ["FOOTBALL", "QUIZ", "4 LEVELS"], ["HOW MUCH DO YOU", "KNOW?", "FOOTBALL QUIZ"]], "4 football questions, 4 levels", ["brain", "soccer-ball"]),
        "older": ("duel", 5, older, "Qui est le plus âgé ?", [["WHO IS", "OLDER?", "5 DUELS"], ["GUESS", "THE AGE", "WHO WAS BORN FIRST?"]], "Who is older? 5 duels", ["birthday-cake"]),
        "founded": ("duel", 5, founded, "Quel club est le plus ancien ?", [["WHICH CLUB", "IS OLDER?", "5 DUELS"], ["OLD CLUB", "OR NEW CLUB?", "5 DUELS"]], "Which club is older? 5 duels", ["hourglass-not-done"]),
        "goals": ("duel", 5, cup_goals, "Qui a marqué le plus en Coupe du monde ?", [["WHO SCORED", "MORE?", "WORLD CUP GOALS"], ["GOAL", "AGAINST GOAL", "5 WORLD CUP DUELS"]], "Who scored more at the World Cup?", ["soccer-ball", "trophy"]),
        "caps": ("duel", 5, caps, "Qui a joué le plus pour son pays ?", [["WHO PLAYED", "MORE?", "FOR THEIR COUNTRY"], ["LEGEND", "AGAINST LEGEND", "5 DUELS"]], "Who played more for their country?", ["running-shoe"]),
        "trophies": ("duel", 5, cups_won, "Quel club a le plus de Ligues des champions ?", [["WHO HAS", "MORE CUPS?", "CHAMPIONS LEAGUES"], ["CLUB", "AGAINST CLUB", "WHO WON MORE?"]], "Which club has more Champions Leagues?", ["trophy"]),
        "titles": ("duel", 5, leagues_won, "Quel club a le plus de titres ?", [["WHO HAS", "MORE TITLES?", "5 DUELS"], ["CHAMPIONS", "AT HOME", "WHO WON MORE?"]], "Which club was champion more often?", ["crown"]),
        "truth": ("truth", 5, truth("truth-foot", "truth", wore), "Vrai ou faux", [["TRUE", "OR FALSE?", "FOOTBALL FACTS"], ["REAL FACT", "OR LIE?", "5 QUESTIONS"], ["YOU WILL NOT", "BELIEVE IT", "TRUE OR FALSE?"]], "True or false? 5 football facts", ["thinking-face"]),
        "number": ("number", 4, number("number-foot", "num", numbers_foot), "Trouve le nombre", [["HOW", "MANY?", "THE CLOSEST WINS"], ["GUESS", "THE NUMBER", "4 QUESTIONS"]], "How many? The closest one wins", ["input-numbers"]),
        "score": ("score", 4, score, "Trouve le score", [["GUESS", "THE SCORE", "4 LEGENDARY MATCHES"], ["DO YOU", "REMEMBER?", "4 SCORES TO FIND"], ["WHAT WAS", "THE SCORE?", "4 LEVELS"]], "Do you remember the score?", ["stadium"]),
        "top": ("top", 1, top("top-foot", "top"), "Trouve les 5 premiers", [["CAN YOU NAME", "THE TOP 5?", "SAY THEM BEFORE THEY APPEAR"], ["5 NAMES", "20 SECONDS", "HOW MANY DO YOU GET?"]], "Can you name all 5 before they appear?", ["trophy"]),
        "rank": ("rank", 1, orders_foot, "Remets-les dans l'ordre", [["PUT THEM", "IN ORDER", "20 SECONDS"], ["WHO IS", "NUMBER 1?", "PUT THEM IN ORDER"]], "Can you put these 5 in the right order?", ["bar-chart"]),
        **for_eyes("foot"),
    },
    "anime": {
        "emoji": ("emoji", 3, emoji, "Devine le héros avec 3 emojis", [["GUESS THE", "HERO", "WITH 3 EMOJIS"], ["3 EMOJIS", "1 HERO", "3 LEVELS"], ["WHICH HERO", "IS IT?", "ONLY EMOJIS"]], "Guess the anime hero with 3 emojis", ["own"]),
        "clues": ("clues", 3, clues_anime, "3 indices, un héros", [["GUESS THE HERO", "3 CLUES", "3 LEVELS"], ["WHO", "AM I?", "ANIME EDITION"], ["ONE CLUE IS", "ENOUGH?", "3 HEROES TO FIND"]], "3 clues, 1 hero. How many points do you get?", ["magnifying-glass-tilted-left"]),
        "letters": ("letters", 3, letters_anime, "Complète le nom du héros", [["COMPLETE", "THE NAME", "OF THE HERO"], ["SOME LETTERS", "ARE GONE", "WHO IS IT?"]], "Can you complete the name of the hero?", ["input-latin-uppercase"]),
        "origin": ("choice", 4, origin, "De quel anime vient ce héros ?", [["WHICH ANIME", "IS IT?", "4 HEROES"], ["1 HERO", "4 ANIME", "WHERE FROM?"]], "Which anime is this hero from?", ["eyes", "television"]),
        "cast": ("choice", 4, cast, "L'intrus", [["FIND THE", "RIGHT HERO", "4 QUESTIONS"], ["WHO DOES NOT", "BELONG?", "4 LEVELS"]], "Who is in this anime, and who is not?", ["eyes"]),
        "power": ("choice", 4, power, "À qui est cette technique ?", [["WHOSE", "POWER IS IT?", "4 TECHNIQUES"], ["1 TECHNIQUE", "1 HERO", "4 LEVELS"]], "Whose technique is it?", ["collision", "high-voltage"]),
        "ask": ("choice", 4, asked("ask-anime", "quiz"), "Culture animé", [["ONLY FOR", "TRUE FANS", "4 QUESTIONS"], ["ANIME", "QUIZ", "4 LEVELS"], ["HOW MUCH", "OF AN OTAKU?", "4 QUESTIONS"]], "4 anime questions, 4 levels", ["brain", "television"]),
        "makers": ("choice", 4, makers, "Qui l'a créé ?", [["WHO", "MADE IT?", "4 QUESTIONS"], ["ONLY EXPERTS", "KNOW THIS", "WHO CREATED IT?"]], "Who created these anime? Only for experts", ["artist-palette"]),
        "first": ("duel", 5, first, "Quel anime est sorti en premier ?", [["WHICH ANIME", "CAME FIRST?", "5 DUELS"], ["OLD", "OR NEW?", "5 ANIME DUELS"]], "Which anime came first?", ["hourglass-done"]),
        "longer": ("duel", 5, longer, "Quel anime a le plus d'épisodes ?", [["MORE EPISODES", "WHICH ONE?", "5 DUELS"], ["THE LONGEST", "ANIME", "5 DUELS"]], "Which anime has more episodes?", ["television"]),
        "films": ("duel", 5, older_films, "Quel film est sorti en premier ?", [["WHICH FILM", "CAME FIRST?", "5 DUELS"], ["ANIME", "FILMS", "OLD OR NEW?"]], "Which anime film came first?", ["clapper-board"]),
        "truth": ("truth", 5, truth("truth-anime", "truth"), "Vrai ou faux", [["TRUE", "OR FALSE?", "ANIME FACTS"], ["REAL FACT", "OR LIE?", "5 QUESTIONS"], ["ONLY FANS", "KNOW THIS", "TRUE OR FALSE?"]], "True or false? 5 anime facts", ["thinking-face"]),
        "number": ("number", 4, number("number-anime", "num", numbers_anime), "Trouve le nombre", [["GUESS", "THE NUMBER", "THE CLOSEST WINS"], ["HOW", "MANY?", "4 QUESTIONS"]], "Guess the number: the closest one wins", ["input-numbers"]),
        "top": ("top", 1, top("top-anime", "tops"), "Trouve les 5", [["CAN YOU NAME", "ALL 5?", "BEFORE THEY APPEAR"], ["5 NAMES", "20 SECONDS", "HOW MANY DO YOU GET?"]], "Can you name all 5 before they appear?", ["trophy"]),
        "rank": ("rank", 1, orders_anime, "Remets-les dans l'ordre", [["PUT THEM", "IN ORDER", "20 SECONDS"], ["OLD TO NEW", "OR NOT?", "PUT THEM IN ORDER"]], "Can you put these 5 in the right order?", ["bar-chart"]),
        **for_eyes("anime"),
    },
}
LIKED = {"clubs": 2.2, "emoji": 2.2, "under": 2.2, "clues": 2, "letters": 1.8, "odd": 1.8, "truth": 1.6, "count": 1.6, "gone": 1.6, "score": 1.5, "rank": 1.5, "top": 1.2}      # the games you play from the first second come back sooner
LOOKS = {"foot": ["night", "gold", "ice", "flare", "street", "board", "beach", "arcade"], "anime": ["manga", "sakura", "neon", "paper", "ocean", "torii"]}
STEPS = {1: [2], 3: [1, 2, 3], 4: [1, 1, 2, 3], 5: [1, 1, 2, 2, 3]}
RANKS = {"foot": [["ON THE BENCH", "SUBSTITUTE", "STARTER", "CAPTAIN"], ["SUNDAY LEAGUE", "SECOND DIVISION", "FIRST DIVISION", "CHAMPIONS LEAGUE"], ["TOURIST", "SUPPORTER", "SCOUT", "COACH"], ["ROOKIE", "PRO", "STAR", "LEGEND"]],
         "anime": [["NPC", "SIDE CHARACTER", "RIVAL", "MAIN CHARACTER"], ["RANK E", "RANK C", "RANK A", "RANK S"], ["TOURIST", "FAN", "OTAKU", "SENSEI"], ["VILLAGER", "STUDENT", "MASTER", "FINAL BOSS"]]}
POINTS = {"clues": ["0-2 PTS", "3-5 PTS", "6-8 PTS", "9 PTS"], 1: ["0-1/5", "2-3/5", "4/5", "5/5"], 3: ["0/3", "1/3", "2/3", "3/3"], 4: ["0-1/4", "2/4", "3/4", "4/4"], 5: ["0-2/5", "3/5", "4/5", "5/5"]}
DARES = {3: ["LEVEL 3 IS EVIL", "BET YOU MISS LEVEL 3", "NO GOOGLE!", "ONLY FANS OF THE FANS GET 3/3"], 4: ["LEVEL 4 IS EVIL", "BET YOU MISS THE LAST ONE", "NO GOOGLE!", "CAN YOU GET 4/4?"], 5: ["THE LAST ONE IS EVIL", "5/5 OR NOTHING", "NO GOOGLE!", "ANSWER BEFORE THE CLOCK"], 1: ["SAY THEM OUT LOUD", "NO GOOGLE!", "NOBODY GETS ALL 5", "PLAY WITH A FRIEND"], "eyes": ["LEVEL 3 IS EVIL", "BET YOU MISS LEVEL 3", "NO PAUSE ALLOWED", "PLAY WITH A FRIEND"]}
CALLS = ["COMMENT IT", "TELL ME BELOW", "SEND IT TO A FRIEND", "BE HONEST"]
ENDS = [["WHAT'S", "YOUR SCORE?"], ["HOW MANY", "DID YOU GET?"], ["SO...", "WHO ARE YOU?"]]
TAGS = {"foot": ["#football", "#soccer", "#footballquiz", "#quiz", "#ballknowledge", "#footballfans", "#footballtrivia", "#trivia"],
        "anime": ["#anime", "#manga", "#animequiz", "#quiz", "#otaku", "#animefan", "#animetrivia", "#trivia"]}
MORE = {"foot": {"path": "#guesstheplayer", "clues": "#guesstheplayer", "letters": "#guesstheplayer", "wc": "#worldcup", "cl": "#championsleague"},
        "anime": {"emoji": "#guesstheanime", "clues": "#guesstheanime", "letters": "#guesstheanime"}}
for more in MORE.values():
    more.update(odd="#spotthedifference", under="#braintest", count="#braintest", gone="#memorytest")
SAYS = ["The last one is evil 😈", "Comment your score!", "How many did you get?", "Send it to a friend who thinks they know everything", "No Google 👀"]
SEES = ["The last one is evil 😈", "Comment your score!", "No pausing 👀", "Send it to a friend with good eyes"]


def load() -> dict:
    d = json.loads(MEMORY.read_text(encoding="utf-8")) if MEMORY.exists() else {}
    for theme in KINDS:
        d[theme] = {"used": {}, "videos": [], **d.get(theme, {})}
    return d


def save(d: dict) -> None:
    MEMORY.write_text(json.dumps(d, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")


def choose(rnd, among: list[Q], steps: list[int], used, resting: set) -> list[Q] | None:
    """One question for each step, from the easiest to the hardest: none already asked, no name seen lately."""
    free = defaultdict(list)
    for q in among:
        if q.key not in used and not {q.who, q.more.get("also")} & resting:
            free[q.level].append(q)
    out, names = [], set()
    for want in steps:
        for level in sorted(free, key=lambda x: (abs(x - want), x)):
            fresh = [q for q in free[level] if q not in out and not {q.who, q.more.get("also", q.who)} & names and q.key not in {o.key for o in out}]
            sure = [o.more["right"] for o in out if "right" in o.more]
            if len(sure) >= 2 and len(set(sure)) == 1 and "right" in out[0].more:   # not three times "true" from the start
                fresh = [q for q in fresh if q.more["right"] != sure[0]] or fresh
            if fresh:
                q = rnd.choice(fresh)
                out.append(q)
                names |= {q.who, q.more.get("also", q.who)}
                break
        else:
            return None
    return sorted(out, key=lambda q: q.level)


def turn(mem: dict, theme: str, rnd, views: dict | None = None) -> list[str]:
    """The kinds of video, the next one first: each waits its turn, those that are watched more come back sooner."""
    videos = mem[theme]["videos"]
    last = {v["kind"]: i for i, v in enumerate(videos)}
    game = KINDS[theme][videos[-1]["kind"]][0] if videos else None
    wait = lambda k: (len(videos) - last[k] if k in last else 2 * len(KINDS[theme])) * LIKED.get(KINDS[theme][k][0], 1) * (views or {}).get(k, 1) * rnd.uniform(.75, 1.25)
    return sorted(KINDS[theme], key=lambda k: (KINDS[theme][k][0] == game, -wait(k)))


def oldest(rnd, among: list, played: list, keep: int = 3):
    """One of those not seen for the longest time."""
    return rnd.choice(sorted(among, key=lambda x: max((i for i, y in enumerate(played) if y == x), default=-1))[:keep])


def kits(show: dict) -> dict:
    """The shirts this video draws."""
    text = json.dumps(show)
    ids = set(re.findall(r'"kit:([\w-]+)"', text)) | set(re.findall(r'"kit": "([\w-]+)"', text))
    return {i: nations()[i[2:]]["shirt"] if i.startswith("n-") else clubs()[i]["shirt"] for i in sorted(ids)}


def questions(rnd, done: dict, n: int, kinds: list[str], known: dict) -> tuple[str, list[Q]]:
    """The first kind that has something to ask, and what: always new questions, as long as there are some."""
    for rest, back in ((REST, BACK), (REST // 3, BACK), (REST // 3, BACK // 3), (1, 20)):
        recent = {k for k, when in done["used"].items() if when > n - back}
        resting = {w for v in done["videos"][-rest:] for w in v.get("who", [])}
        for kind in kinds:
            steps, every = STEPS[known[kind][1]], list(known[kind][2](rnd))
            if chosen := choose(rnd, every, steps, done["used"], resting) or choose(rnd, every, steps, recent, resting):
                return kind, chosen
    raise RuntimeError("no question left")


def video(mem: dict, theme: str, views: dict | None = None) -> dict:
    """The next video of an account: its recipe for quiz/make.mjs, and what goes with it."""
    done = mem[theme]
    n = len(done["videos"]) + 1
    rnd = random.Random(f"{theme} {n}")
    kind, chosen = questions(rnd, done, n, turn(mem, theme, rnd, views), KINDS[theme])
    game, rounds, make, label, hooks, line, pics = KINDS[theme][kind]
    shows = [q.write() for q in chosen]
    before = [v for v in done["videos"] if v["kind"] == kind]
    if pics == ["two"]:
        pics = shows[0]["pics"]
    elif pics == ["own"]:
        pics = [c["pic"] for c in rnd.choice([h for h in heroes().values() if h["name"] not in {q.who for q in chosen}])["clues"]]
    look = oldest(rnd, LOOKS[theme], [v["look"] for v in done["videos"]])
    show = {"theme": theme, "game": game, "look": look, "seed": rnd.randrange(1, 10 ** 6), "hook": hooks[len(before) % len(hooks)], "dare": rnd.choice(DARES["eyes" if game in EYES else rounds]), "rounds": shows,
            "ranks": [list(r) for r in zip(POINTS["clues" if game == "clues" else rounds], rnd.choice(RANKS[theme]))], "end": rnd.choice(ENDS), "call": rnd.choice(CALLS)}
    if pics:
        show["pics"] = pics
    if game == "rank":
        show["badge"] = "IN ORDER"
    if game in EYES:
        show["levels"] = ["EASY", "MEDIUM", "EVIL"]
    if theme == "foot":
        show["kits"] = kits(show)
    if theme == "anime":
        h = heroes().get(chosen[0].who) or rnd.choice(list(heroes().values()))
        show.update(color=h["color"], deep=h["deep"])
    ident = f"{theme}-quiz-{n:04d}"
    done["used"].update({q.key: n for q in chosen})
    done["videos"].append({"id": ident, "kind": kind, "look": look, "who": sorted({w for q in chosen for w in (q.who, q.more.get("also")) if w})})
    return {"id": ident, "kind": kind, "label": label, "caption": caption(rnd, theme, kind, line, rounds), "show": show}


def caption(rnd, theme: str, kind: str, line: str, rounds: int) -> str:
    """At most 160 characters, hashtags included: what Snapchat accepts."""
    text = f"{line} {'⚽' if theme == 'foot' else '🔥'} {rnd.choice(SEES if kind in EYES else SAYS if rounds > 1 else SAYS[1:])}"
    for t in TAGS[theme][:4] + [MORE[theme].get(kind, "#challenge")] + rnd.sample(TAGS[theme][4:], 2):
        if len(text) + len(t) < 158:
            text += " " + t
    return text


def left(theme: str, used: set) -> dict:
    """How many questions are still unasked, for each kind (those made of two or five names: far more than counted)."""
    return {k: sum(q.key not in used for q in {q.key: q for q in v[2](random.Random(1))}.values()) for k, v in KINDS[theme].items()}


if __name__ == "__main__":
    memory = load()
    if sys.argv[1:] == ["count"]:
        for t in KINDS:
            c = left(t, set(memory[t]["used"]))
            print(t, sum(c.values()), c)
    else:
        theme, many, folder = sys.argv[1], int(sys.argv[2]), Path(sys.argv[3])
        folder.mkdir(parents=True, exist_ok=True)
        for _ in range(many):
            v = video(memory, theme)
            (folder / f"{v['id']}.json").write_text(json.dumps(v["show"], ensure_ascii=False), encoding="utf-8")
            print(v["id"], v["kind"], v["show"]["look"], "|", v["caption"])
        save(memory)
