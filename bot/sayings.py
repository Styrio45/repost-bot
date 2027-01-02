"""What a comment under one of your videos says, by rules, in several languages.

    kind("Please remove my edit") == "ask"

ask       a request to take the video down: from the creator of the video, from somebody who says it is theirs,
          or a clear demand
maybe     could be one: "Heresy! Delete this!" is a joke here, and "that's my edit" is no request; also what
          the creator of the video writes when it is neither thanks nor a request
wish      "more Necrons please"
question, bad, nice, other, sticker (no words)

Every pattern below is compared with plain(comment): small letters, no accents (Cyrillic too: й is и, ё is е).
"""
import re
import unicodedata

KINDS = ("ask", "maybe", "wish", "question", "bad", "nice", "other", "sticker")


def plain(text) -> str:
    """Small letters without accents, fancy fonts or loooong letters."""
    t = re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFKD", str(text or "").lower()))
    return re.sub(r"([^\W\d_])\1{2,}", r"\1", unicodedata.normalize("NFC", t).replace("’", "'"))


def _any(*patterns) -> re.Pattern:
    return re.compile("|".join(patterns))


THING = r"(?:videos?(?! ?games?)|vids?|edits?|clips?|posts?|animations?|contents?|contenu|contenido|conteudo|tik ?toks?|montages?|uploads?|reels?)"
MINE = rf"(?:{THING}|works?|art ?works?|art|stuff|voice(?: ?over)?|audio|footage|film|render|model|script|creations?|drawing)"
VIDEO = _any(rf"\b{THING}\b", r"видео|ролик|動画|영상|视频|視頻")

# ---------- "take it down" ----------
_IT = rf"(?:this|it|that|these|them|ts|mine|(?:this|that|the|my|your|our|these|all)(?: \w+)? {THING})"
_GONE = r"(?:deleted|removed|taken down)\b(?! (?:scenes?|chapters?|content))"
REMOVE = _any(
    # "delete this" and what can follow; "delete this faction" is not about the video
    rf"(?<!\bi )(?<!\bwe )(?<!\bhe )(?<!\bshe )\b(?:delete|deleting|remove|removing|unpost)\b(?=\W*$|\W*[.!?,;:]|\W* (?:{_IT}(?=\W*$|\W*[.!?,;:]|\W+(?:before|bro|right|now|or|from|off|because|cuz|cause|and|asap|"
    r"immediately|man|dude|you|u|i|i'm|it|it's|its|is|at|if|as|so|on|for|fr|lol|pl\w+|kindly|thanks?|thank|without|that|this|crap|shit|garbage|trash|nonsense|thing)\b|\W+[^\w\s])"
    r"|pl\w+|now|asap|immediately|or|right)\b)",
    rf"\btak(?:e|ing) {_IT} (?:all )?(?:down|off (?:your|the|this|ur) \w+)\b", rf"\btak(?:e|ing) down (?:{_IT}|please|pls)\b|\btake ?down (?:request|notice)\b", rf"\bpull {_IT} down\b",
    r"\bremovals?\b", rf"\bget {_IT} off (?:your|this|ur) \w+", rf"\b(?:want|need|like|get|have) {_IT} (?:to be |to get )?{_GONE}",
    rf"\b(?:this|it|that|{THING}) (?:must|should|needs? to|has to|have to|ought to|better) (?:be|get) {_GONE}",
    r"\b(?:supprim|enlev|effac)(?:e|es|er|ez)\b|\bretir(?:er|ez)\b|\b(?:retire|vire[rz]?) (?:ca|cette|la|ma|mon|le|ce|moi)\b",
    r"\b(?:elimin|borr)(?:a|ar|en|e|es|alo|ala|enlo)\b|\bquit(?:a|en|alo|ala|ar|e) (?:est[ea]|el|mi|la|ese|eso|esto)\b|\bbaja(?:lo|la|r)\b",
    r"\bapag(?:a|ar|ue|uem)\b|\b(?:remova|removam|exclu[ai]|excluir|deleta|deletar)\b|\btir[ae] (?:isso|esse|meu|do ar)\b",
    r"\blosch(?:e|en|t)?\b|\bloesch(?:e|en|t)?\b|\bentfern(?:e|en|t)?\b|\bnimm .{0,20}(?:runter|raus)\b|\brunternehmen\b",
    r"\brimuov(?:i|ere|ete)\b|\bcancell(?:a|are|ate|alo|ala)\b|\b(?:eliminare|togli|togliere|togliete|toglilo)\b", r"\bverwijder(?:en)?\b|\busun(?:ac)?\b|\bskasuj\b|\bhapus\b|\bkaldir\b|\bsilin\b|\bsiler\b",
    r"удали|убери|убрать|снеси|削除|消して|삭제|지워|내려|删除|刪除|删掉|下架|احذف|حذف|امسح")
# not a request: "don't ever delete this", "why did they delete it", "before GW deletes this"
NOT = re.compile(r"\b(?:do ?n[o']?t|never|before|did|they(?:'ll| will)?|gw|games workshop|tik ?tok|gonna|wo ?n'?t|to never|ne|jamais|avant|no(?: l[oa])?|nunca|antes|nao|nicht|nie|non|не)\b"
                 r"[^.!?\n]{0,25}$|\b(?:will|might|may|could|would|about to|has|had|was|were|is|are|already)\s*$")
POLITE = _any(
    r"\bple?a?[sz]e*\b|\bpl[sz]+\b|\bplis\b|\bkindly\b|\b(?:can|could|would|will) (?:you|u|we|i|it)\b|\bi (?:want|need|ask|demand|request|would like|'d like)\b|\bi'd like\b|\basking (?:you|u)\b",
    r"\b(?:you|u) (?:must|should|need|have)\b|\bmust\b|\bimmediately\b|\basap\b|\bnow\b|\bor (?:i|else)\b|\brequest(?:ing)?\b", r"\bs'il (?:te|vous) plait\b|\bs[tv]p\b|\bmerci de\b|\b(?:peux|pouvez|pourrais|pourriez)\b|\bje (?:veux|voudrais|demande)\b",
    r"\bpor favor\b|\bporfa(?:vor)?\b|\b(?:puedes|podrias|podeis|pueden)\b|\b(?:pode|poderia)\b|\bpor gentileza\b|\bquiero\b", r"\bbitte\b|\b(?:kannst|konntest|konnen|konnten)\b|\bper (?:favore|piacere)\b|\b(?:puoi|potresti|potete)\b",
    r"пожалуиста|\bпж\b|прошу|\bprosze\b|\btolong\b|\blutfen\b|\balstublieft\b|お願い|ください|주세요|请|請|من فضلك|رجاء")

# ---------- "it is mine" ----------
CLAIM = _any(
    rf"\b(?:this|that|it)(?:'?s| is| was)? (?:literally |actually )?my (?:own |original )?{MINE}\b", r"\b(?:this|that|it|the \w+)(?:'?s| is| was) mine\b", r"\bi(?:'ve| have)? (?:made|created|edited|animated|drew|recorded|voiced|own|filmed|rendered) (?:this|that|it|the (?:video|edit|animation))\b",
    r"\bi(?:'?m| am) the (?:original |real |actual )?(?:creator|author|owner|editor|artist|animator)\b|\boriginal (?:creator|author|owner|editor) here\b|\bmy name is on (?:it|this)\b",
    r"\bc'est (?:ma video|ma creation|ma voix|mon (?:edit|travail|contenu|montage|clip|oeuvre|dessin)|a moi|moi qui)\b", r"\b(?:es|este es|esto es) (?:mi (?:video|edit|trabajo|animacion|clip)|mio)\b",
    r"\b(?:das|es) ist mein(?:e)? \w+|\be(?:sse)? (?:e )?(?:o )?meu (?:video|edit|trabalho)\b|\be (?:il )?mio (?:video|edit|lavoro)\b", r"это мо(?:е|и|я)\b")
OWN = _any(
    CLAIM.pattern, rf"\bmy (?:own |original |whole )?(?:{MINE}|channel|account|page)\b", r"\bnot yours\b",
    rf"\b(?:ma|mes) (?:{THING}|creations?|voix|chaine)\b|\bmon (?:edit|travail|contenu|montage|clip|oeuvre|compte|dessin)\b", r"\bmis? (?:videos?|edits?|contenido|trabajos?|animacion|clips?|voz)\b",
    r"\bmeus? (?:videos?|edits?|conteudo|trabalhos?|clipes?)\b|\bminhas? (?:animac\w+|edic\w+|voz)\b", r"\bmein(?:e|en|em)? (?:videos?|edits?|arbeit|inhalte?|animation|content|werk|clips?)\b",
    r"\bmi[oae]i? (?:video|edit|lavoro|contenut[oi]|animazion[ei]|voce)\b|\bmoj\w* (?:film\w*|wideo|edit\w*)\b", r"мо(?:е|и|я|ю|его|их) (?:видео|работ|эдит|контент|анимац|ролик)|私の(?:動画|作品)|내 (?:영상|작품)|我的(?:视频|視頻|作品)")
RIGHTS = _any(
    r"\b(?:without|no|with ?out|w/o) (?:my |any |the |even )?(?:permission|consent|authori[sz]ation|asking|approval)\b|\bunauthori[sz]ed\b", r"\bdid ?n[o']?t (?:even )?(?:ask|give).{0,25}(?:permission|consent|me)\b|\byou did ?n[o']?t ask\b",
    r"\b(?:never (?:asked|gave)|who gave|do ?n[o']?t have|not have).{0,20}(?:permission|consent|the rights?)\b", r"\bnot allowed to (?:post|use|repost|upload|share)\b", r"\bcopy ?right|\bdmca\b|\bintellectual property\b|\bstrike (?:you|your|this)\b",
    rf"\b(?:stole|stolen|steal|steals|stealing)\b (?:\w+ ){{0,3}}(?:{MINE}|this|it|from)\b|\bstolen\b(?! (?:by|from|his|her|the))|\bart theft\b|\bcontent thie(?:f|ves)\b|\bre-?upload(?:ed|ing|s)?\b",
    rf"\b(?:make|create|get|post|try making) (?:your|ur|you're) own (?:{MINE}|ones?|ideas?)\b|\bstop (?:stealing|reposting)\b|\b(?:fais|faites|cree|creez) (?:tes|vos|ton|votre) (?:propres? )?(?:videos?|contenus?|edits?|montages?)\b|\bhaz tus propi[oa]s\b",
    r"\b(?:stop|do ?n[o']?t|never|quit) (?:re)?-?(?:post|upload|us|steal|shar)\w* (?:my|our|other|others|people)\b", r"\bi(?:'ll| will|'m| am|'m gonna|'m going to| am going to|'ve| have)? report(?:ed|ing)?\b|\breported (?:you|this|for)\b|^\W*reported\b",
    r"\bsans (?:ma |mon |mes |aucune? |l'|mon l')?(?:autorisation|permission|accord|consentement|demander)\b|\bdroits? d'auteur\b|\b(?:tu as|t'as|vous avez) vole\b|\bvideo volee\b|\bje (?:vais )?(?:te |vous |la )?signale|\bpas demande\b|\barrete[rz]? de (?:re)?(?:post|vol|pub|pren)\w+",
    r"\bsin (?:mi |ningun )?(?:permiso|autorizacion|consentimiento)\b|\bderechos de autor\b|\brobaste\b|\brobado\b|\bdeja de (?:subir|robar|publicar)\b",
    r"\bsem (?:minha |a minha |nenhuma )?(?:permissao|autorizacao)\b|\bdireitos autorais\b|\broubou\b|\broubado\b", r"\bohne (?:meine )?(?:erlaubnis|genehmigung|zustimmung|einverstandnis)\b|\burheberrecht|\bgeklaut\b|\bgestohlen\b",
    r"\bsenza (?:il mio |la mia |alcun )?(?:permesso|autorizzazione|consenso)\b|\bdiritti? d'autore\b|\brubat[oa]\b", r"без (?:моего |моеи )?(?:разрешени|спроса|согласи)|авторск|украл|украден|своровал|無断|転載|저작권|무단|侵权|侵權|盗用")
CREDIT = _any(r"\bcredit(?:s|ed)?\b", r"\bcreditos?\b|\bcreditos\b|\btag me\b")

# ---------- a joke, the way people talk about Warhammer ----------
JOKE = _any(
    r"[😂🤣💀☠😆😹😭🗿🤡]", r"\bl+(?:o+l+)+\b|\blma+o+\b|\blmf?ao\b|\bro[tf]+l\b|\bjk\b|\bjoking\b|\bjust kidding\b|\b(?:a*ha+){2,}h?\b|\bhehe\b|\bptdr\b|\bmdr+\b|\b(?:ja|je){2,}\b|\bk{4,}\b|\brs{2,}\b",
    r"\bheres|\bheretic|\bheretek|\bxeno|\bemperor|\bemprah|\binquisit|\bexterminat|\bordo\b|\bcommissar|\bcustodes\b|\bimperi(?:um|al)\b|\bmechanicus\b|\bomnissiah\b|\bchaos\b|\bwarp\b|\bslaanesh|\bnurgle|\bkhorne|\btzeentch|\btraitor|"
    r"\bblasphem|\bpurge\b|\bburn\b|\bprimarch|\bhorus\b|\blorgar\b|\berebus\b|\bastartes\b|\bspace marine|\bservitor|\bheresie|\bempereur|\bherej|\bheresia|\bemperador|\bimperador|\bhaeresie|\bketzer|император|ерес[ьи]|\bcoward|\bskill issue|\bcope\b|"
    r"\btau\b|\bnecron|\btyranid|\beldar|\baeldari|\bork[sz]?\b|\bbig e\b|\bguilliman|\bsanguinius|\bfilth\b")

# ---------- the others ----------
WISH = _any(
    r"\b(?:need|want|give us|post|make|do|moar) (?:some |a lot |way |us )?more\b|\bmore (?:of (?:this|these|that|them)|please|pls|plz|content|videos?|edits?|like this)\b|^\W*(?:some )?more\b(?! than)|\bmoar\b", r"\bpart ?(?:2|two|ii|3|three)\b|\bnext (?:part|one|video|do|up)\b",
    r"\b(?:please|pls|plz|you should|can you|could you|now) (?:do|make|post|cover|try)\b|\bdo (?:a|an|one|the)\b.{1,40}\b(?:next|too|as well|edit|video|one)\b|^\W*(?:do|make|post|now) .{2,40}\b(?:next|too|now|pl[sz]|please)\b|\bwaiting for (?:the )?(?:next|part|more)\b",
    r"\bla suite\b|\bpartie 2\b|\bencore plus\b|\bplus de (?:videos?|contenu)\b|\bfais (?:en|une?|la)\b", r"\b(?:haz|sube|queremos|quiero) (?:mas|una?|la)\b|\bparte 2\b|\bfaz (?:mais|uma?|o)\b|\bquero mais\b|\bmehr davon\b|\bbitte mehr\b|\bteil 2\b|\bancora\b|\bеще\b|продолжени")
QUESTION = _any(
    r"\?|？|¿", r"^\W*(?:who|what|where|when|why|how|which|whose|is|are|does|did|do you|can someone|anyone know|song name|name of|source|sauce)\b|\b(?:what'?s|who'?s|where'?s|whats) (?:the|this|that)\b|\bsong(?: name)?\s*$",
    r"^\W*(?:qui|quoi|ou|quand|pourquoi|comment|combien|quel(?:le)?s?|c'est quoi|est[- ]ce)\b", r"^\W*(?:quien|que|donde|cuando|por ?que|como|cual|quem|onde|quando|qual|wer|was|wo|wann|warum|wie|chi|cosa|dove|perche|кто|что|где|когда|почему|как|откуда)\b")
BAD = _any(
    r"[👎🤮🤢💩🖕🥱]", r"(?<!not )(?<!so )\b(?:trash|garbage|cringe\w*|boring|awful|terrible|horrible|worst (?:edit|video|animation|voice|thing|channel)|ai slop|slop|lame|sucks?|suck|crap|shit(?:ty)? (?:edit|video|content|post|animation)|stupid (?:edit|video)|dumb (?:edit|video)|"
    r"clickbait|misinformation|(?:this|that|it)(?:'s| is) (?:bad|wrong|fake|ass|mid|shit)|so bad|really bad|wrong lore|not (?:even )?(?:canon|true|accurate|good|funny)|hate (?:this|these|your|ai)|unfollow\w*|stop (?:posting|making|using))\b",
    r"\b(?:nul|naze|pourri|c'est faux|de la merde|c'est moche|n'importe quoi|chiant)\b", r"\b(?:malisimo|basura|aburrido|que asco|lixo|horrivel|pessimo|schlecht|langweilig|schrott|mull|brutto|schifo|noioso)\b|говно|отстои|ужасн|скучн")
NICE = _any(
    r"[🎖🏅❤♥🔥😍🥰😘👏💯🙌🫡👑🤩😎💪⚔🗡👍🙏✨⭐🌟💖💗💙🖤💛🧡💚💜🤍🤎👌🤝😮😲🤯🥵🥶😱🎉🏆😊😁😄😃🙂☺]", r"\b(?:love\w*|awesome|ama[sz]ing|epic|great|good|best|better|cool\w*|fire|lit|goat\w*|peak\w*|banger|beaut\w+|nice|masterpiece|perfect\w*|badass|sick|insane|crazy|goosebumps|chills|"
    r"incredible|fantastic|well done|thanks?|based|glorious|legend\w*|underrated|favou?rite|brilliant|excellent|stunning|gorgeous|magnificent|wow|w|hard|tuff|tough|clean|smooth|dope|wonderful|impressive|respect|cinema|for the emperor|ave (?:imperator|dominus nox)|blood for the blood god|hell yeah|yes+|"
    r"let'?s go+|so real|facts|true|honou?red|flattered|enjoyed|can'?t wait|keep (?:it up|them coming|going|posting))\b",
    r"\b(?:super|genial\w*|magnifique|trop (?:bien|fort|beau)|excellent\w*|j'(?:adore|aime)|incroyable|parfait|bravo|merci|stylee?|lourd|masterclass)\b", r"\b(?:increible|buenisim\w+|buen[oa]?|hermos\w+|excelente|me (?:gusta|encanta)|gracias|incrivel|muito bom|otim\w+|bom|boa|lindo|obrigad\w+|perfeito|foda|top)\b",
    r"\b(?:geil|krass|klasse|toll|prima|gut|danke|stark|bellissim\w+|bell[oa]|grazie|stupendo|fantastic\w+|swietn\w+|dziekuj\w+|mooi|mantap|keren|harika|efsane)\b|класс|крут|топ|огонь|шикарн|красив|спасибо|супер|люблю|имба")


def kind(text, mine: bool = False, reply: bool = False) -> str:
    """One of KINDS. mine: written by the creator of the video. reply: an answer to another comment."""
    t = plain(text).strip()
    if not re.search(r"[^\s\u200b-\u200f\ufe0f.]", t):
        return "sticker"
    asked = any(not NOT.search(t[:m.start()]) for m in REMOVE.finditer(t))
    own, rights, joke = OWN.search(t), RIGHTS.search(t), JOKE.search(t)
    if (mine or own) and (asked or rights) or asked and rights and not joke:
        return "ask"
    if asked and not joke and not reply and (POLITE.search(t) or VIDEO.search(t)):
        return "ask"
    if asked or rights or CLAIM.search(t) or mine and (own or CREDIT.search(t)):
        return "maybe"
    found = next((name for name, words in (("wish", WISH), ("question", QUESTION), ("bad", BAD), ("nice", NICE)) if words.search(t)), "other")
    return "maybe" if mine and found in ("question", "bad", "other") else found
