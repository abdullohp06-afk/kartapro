"""Проверка карточки по правилам модерации Uzum Market (seller.uzum.uz/manual/5.product-creation, декабрь 2026).

check(card) -> список нарушений на русском; пустой список = карточка чистая.
"""
import re

# Стоп-слова из инструкции Uzum + их узбекские соответствия.
STOP_WORDS = [
    "акция", "бесплатно", "заказать", "закажите", "купить", "купите", "кэшбек", "кешбэк", "новинка", "new",
    "оригинал", "распродажа", "sale", "скидка", "скидки", "тренд", "хит",
    "aksiya", "bepul", "buyurtma bering", "sotib oling", "keshbek", "yangilik", "original", "chegirma", "xit", "trend",
]
STOP_PHRASES = [
    "дешево", "дёшево", "дешевле", "дороже", "самый дешевый", "самый дешёвый", "выгодная цена", "доступная цена",
    "низкая цена", "супер цена", "отличная цена", "идеальная цена", "лучший", "лучшее качество", "лучше чем",
    "самый лучший", "номер 1", "№1", "только у нас", "лидер продаж", "товар года", "нет аналогов", "топ продаж", "топ товар",
    "arzon", "eng yaxshi", "eng arzon", "faqat bizda", "sotuv yetakchisi", "raqobatchilardan yaxshi", "top sotuv", "top mahsulot",
]
# В названии разрешены буквы, цифры, пробел и , . : ; - – ( ) / “” % x * — плюс кавычки «» " и апострофы узбекской латиницы.
NAME_OK = re.compile(r"^[\w\s,.:;\-–()/“”%x×*«»\"'‘’ʻʼ+]+$")
CONTACTS = re.compile(r"https?://|www\.|@\w|t\.me/|\+\d[\d\s\-()]{8,}\d|(?<!\d)998[\d\s\-]{7,}\d")  # телефон: с + или 998, не штрихкод/артикул
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿️]")
REPEAT_PUNCT = re.compile(r"([!?.,])\1{2,}|[!?]{2,}")
CYR, LAT = re.compile(r"[А-Яа-яЁё]"), re.compile(r"[A-Za-z]")

def _stop(text):
    low = text.lower()
    found = [w for w in STOP_WORDS if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", low)]
    # слева граница слова («подороже» не ловим); справа — только после цифры («номер 12» ≠ «номер 1»), «arzonroq» ловим
    found += [p for p in STOP_PHRASES if re.search(rf"(?<!\w){re.escape(p)}" + (r"(?!\d)" if p[-1].isdigit() else ""), low)]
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
        first = re.search(r"[^\W\d_]+", name)  # первое слово из букв; бренды вроде iPhone не трогаем
        if first and not name[0].isdigit() and first.group() == first.group().lower():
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
    for ok in ("Топ женский спортивный, черный", "Кисть номер 12 для рисования", "Коврик 120×60 см, серый", "iPhone uchun g‘ilof, qora", "Штрихкод 4607001234567"):
        assert not [e for e in check(dict(good, name_ru=ok if CYR.search(ok) else good["name_ru"], name_uz=ok if not CYR.search(ok) else good["name_uz"], description_ru=ok if CYR.search(ok) else good["description_ru"])) if "контакт" in e or "стоп" in e or "символ" in e or "буквы" in e], ok
    assert "топ продаж" in _stop("Топ продаж сезона") and "номер 1" in _stop("Номер 1 в городе") and _stop("arzonroq narx")
    assert CONTACTS.search("+998 90 123 45 67") and CONTACTS.search("998901234567")
    print("rules ok")
