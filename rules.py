"""Проверка карточки по правилам модерации Uzum Market (seller.uzum.uz/manual/5.product-creation, декабрь 2026).

check(card) -> список нарушений на русском; пустой список = карточка чистая.
"""
import re

# Стоп-слова из инструкции Uzum + их узбекские соответствия.
STOP_WORDS = [
    "акция", "бесплатно", "заказать", "закажите", "купить", "купите", "кэшбек", "кешбэк", "новинка", "new",
    "оригинал", "распродажа", "sale", "скидка", "скидки", "тренд", "топ", "хит",
    "aksiya", "bepul", "buyurtma bering", "sotib oling", "keshbek", "yangilik", "original", "chegirma", "xit", "top", "trend",
]
STOP_PHRASES = [
    "дешево", "дёшево", "дешевле", "дороже", "самый дешевый", "самый дешёвый", "выгодная цена", "доступная цена",
    "низкая цена", "супер цена", "отличная цена", "идеальная цена", "лучший", "лучшее качество", "лучше чем",
    "самый лучший", "номер 1", "№1", "только у нас", "лидер продаж", "товар года", "нет аналогов",
    "arzon", "eng yaxshi", "eng arzon", "faqat bizda", "sotuv yetakchisi", "raqobatchilardan yaxshi",
]
# В названии разрешены буквы, цифры, пробел и , . : ; - – ( ) / “” % x * — плюс кавычки «» " и апострофы узбекской латиницы.
NAME_OK = re.compile(r"^[\w\s,.:;\-–()/“”%x*«»\"'‘’ʻʼ+]+$")
CONTACTS = re.compile(r"https?://|www\.|@\w|t\.me/|\+?\d[\d\s\-()]{8,}\d")
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿️]")
REPEAT_PUNCT = re.compile(r"([!?.,])\1{2,}|[!?]{2,}")
CYR, LAT = re.compile(r"[А-Яа-яЁё]"), re.compile(r"[A-Za-z]")

def _stop(text):
    low = text.lower()
    found = [w for w in STOP_WORDS if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", low)]
    found += [p for p in STOP_PHRASES if p in low]
    return found

def _texts(card):
    for lang in ("ru", "uz"):
        yield f"название ({lang})", card[f"name_{lang}"], lang
        yield f"краткое описание ({lang})", card[f"short_{lang}"], lang
        yield f"описание ({lang})", card[f"description_{lang}"], lang
    for c in card["characteristics"]:
        yield "характеристики (ru)", f"{c['name_ru']}: {c['value_ru']}", "ru"
        yield "характеристики (uz)", f"{c['name_uz']}: {c['value_uz']}", "uz"

def check(card):
    errs = []
    for lang in ("ru", "uz"):
        name = card[f"name_{lang}"].strip()
        if len(name.split()) < 3:
            errs.append(f"название ({lang}) короче трёх слов")
        if name and not name[0].isupper() and not name[0].isdigit():
            errs.append(f"название ({lang}) должно начинаться с большой буквы")
        if not NAME_OK.match(name or "-"):
            errs.append(f"в названии ({lang}) лишние символы: разрешены только , . : ; - – ( ) / “” % x *")
        if EMOJI.search(name):
            errs.append(f"эмодзи в названии ({lang})")
    for field, text, lang in _texts(card):
        if not text.strip():
            errs.append(f"пустое поле: {field}")
            continue
        if words := _stop(text):
            errs.append(f"стоп-слова в поле «{field}»: {', '.join(words)}")
        if CONTACTS.search(text):
            errs.append(f"контакты или ссылки в поле «{field}»")
        if REPEAT_PUNCT.search(text):
            errs.append(f"повторяющиеся знаки препинания в поле «{field}»")
        if lang == "uz" and len(CYR.findall(text)) > 2:
            errs.append(f"поле «{field}» должно быть латиницей")
        if lang == "ru" and not CYR.search(text):
            errs.append(f"поле «{field}» должно быть на русском (кириллицей)")
    return list(dict.fromkeys(errs))  # без повторов, порядок сохранён

if __name__ == "__main__":
    good = {"name_ru": "Футболка мужская хлопковая, белая, круглый ворот", "name_uz": "Erkaklar futbolkasi paxtali, oq, dumaloq yoqa",
            "short_ru": "Базовая футболка из хлопка на каждый день.", "short_uz": "Har kuni uchun paxtadan tikilgan oddiy futbolka.",
            "description_ru": "Мягкий хлопок 100%, не садится после стирки.", "description_uz": "100% yumshoq paxta, yuvilgandan keyin kichraymaydi.",
            "characteristics": [{"name_ru": "Состав", "value_ru": "хлопок 100%", "name_uz": "Tarkibi", "value_uz": "100% paxta"}]}
    assert check(good) == [], check(good)
    bad = dict(good, name_ru="футболка ХИТ!!!", name_uz="Futbolka 😀", description_uz="Eng arzon narx, chegirma! @shop",
               short_ru="Low price")
    e = check(bad)
    joined = " | ".join(e)
    for must in ("короче трёх слов", "большой буквы", "эмодзи", "стоп-слова в поле «название (ru)»: хит",
                 "chegirma", "eng arzon", "контакты", "повторяющиеся", "кириллицей"):
        assert must in joined, (must, e)
    assert "top" not in " ".join(_stop("Topish oson"))  # «top» не ловится внутри слова
    print("rules ok")
