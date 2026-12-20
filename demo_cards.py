"""Примеры «было → стало» для продаж: 3 реальные слабые карточки с Uzum (20.12.2026) и их версия по правилам KartaPro.
Карточки «стало» написаны вручную (без API), прогоняются той же проверкой rules.check, что и в боте.
Запуск: python demo_cards.py  →  печатает отчёт и пишет ../outreach/demo-before-after.md"""
import os, sys
from rules import check
from app import render

HERE = os.path.dirname(os.path.abspath(__file__))

def before(name_ru, desc_ru):
    # у продавцов на Uzum есть только русский текст карточки, который мы видим; узбекские поля считаем пустыми
    return {"name_ru": name_ru, "name_uz": "", "short_ru": "", "short_uz": "", "description_ru": desc_ru,
            "description_uz": "", "characteristics": [], "questions": "", "category_hint": ""}

def ch(name_ru, value_ru, name_uz, value_uz):
    return {"name_ru": name_ru, "value_ru": value_ru, "name_uz": name_uz, "value_uz": value_uz}

DEMOS = [
    {
        "shop": "S_Family", "url": "https://uzum.uz/ru/product/plate-zhenskoe-2546827",
        "problem": "название из 2 слов, в описании эмодзи, нет состава, размеров и цветов",
        "before": before("Платье женское",
                         "🌸 Женское платье — стиль и комфорт каждый день! 🌸 💎 Мягкая ткань и идеальный крой создают "
                         "женственный силуэт. ✨ Преимущества: 🟢 Комфортный крой 🟢 Мягкий материал 🌿 Ткань: качественная "
                         "и приятная к телу 🎨 Цвета: универсальные и модные 📏 Размер: полный размерный ряд"),
        "after": {
            "category_hint": "Одежда → Женская одежда → Платья",
            "name_ru": "Платье женское трикотажное повседневное, 4 цвета",
            "name_uz": "Ayollar trikotaj kundalik ko‘ylagi, 4 rang",
            "short_ru": "Трикотажное платье на каждый день: мягкое, тянется и не сковывает движений.",
            "short_uz": "Har kuni kiyish uchun trikotaj ko‘ylak: yumshoq, cho‘ziluvchan va harakatni cheklamaydi.",
            "description_ru": (
                "Повседневное женское платье из мягкого трикотажа. Подходит для работы, прогулок и встреч.\n\n"
                "Ткань тянется и не сковывает движений, приятна к телу в течение всего дня. Крой подчёркивает силуэт "
                "и не стесняет при ходьбе.\n\n"
                "Платье легко сочетать с кроссовками, туфлями или ботинками, с жакетом или кардиганом.\n\n"
                "Доступно в четырёх цветах: синий меланж, серый меланж, ментоловый и жёлтый. Размеры от XXS до XXL. "
                "Перед заказом сверьтесь с размерной сеткой."),
            "description_uz": (
                "Yumshoq trikotajdan tikilgan ayollar kundalik ko‘ylagi. Ish, sayr va uchrashuvlar uchun mos.\n\n"
                "Mato cho‘ziluvchan, harakatni cheklamaydi va kun bo‘yi tanaga yoqimli. Bichimi qomatni ta’kidlaydi "
                "va yurishda noqulaylik tug‘dirmaydi.\n\n"
                "Ko‘ylakni krossovka, tufli yoki botinka bilan, jaket yoki kardigan bilan kiyish oson.\n\n"
                "To‘rt rangda mavjud: ko‘k melanj, kulrang melanj, yalpiz rang va sariq. O‘lchamlar XXS dan XXL gacha. "
                "Buyurtmadan oldin o‘lchamlar jadvalini tekshiring."),
            "characteristics": [
                ch("Материал", "трикотаж", "Material", "trikotaj"),
                ch("Цвет", "синий меланж, серый меланж, ментоловый, жёлтый", "Rang", "ko‘k melanj, kulrang melanj, yalpiz rang, sariq"),
                ch("Размеры", "XXS–XXL", "O‘lchamlar", "XXS–XXL"),
                ch("Назначение", "повседневное", "Vazifasi", "kundalik"),
            ],
            "questions": "Точный состав ткани (% хлопка и эластана); длина платья в см; длина рукава; страна производства",
        },
    },
    {
        "shop": "homebykhuja", "url": "https://uzum.uz/ru/product/stakan-kruzhka-stakan-3131598",
        "problem": "в названии перечислены однотипные слова («Стакан, кружка Стакан, кружка, бокал, фужер…»), а товар — бокал на ножке",
        "before": before("Стакан, кружка Стакан, кружка, бокал, фужер, набор стаканов, стеклянный стакан",
                         "• Дизайн: Классическая форма из прозрачного стекла премиум-качества. Тонкая, но прочная ножка "
                         "обеспечивает удобный хват. • Материал: Прозрачное стекло высокого качества. Стойкое к помутнению."),
        "after": {
            "category_hint": "Товары для дома → Посуда → Бокалы",
            "name_ru": "Бокал для вина стеклянный на тонкой ножке, прозрачный",
            "name_uz": "Vino uchun ingichka oyoqli shisha qadah, shaffof",
            "short_ru": "Прозрачный бокал на тонкой ножке для вина, шампанского, коктейлей и соков.",
            "short_uz": "Vino, shampan, kokteyl va sharbatlar uchun ingichka oyoqli shaffof qadah.",
            "description_ru": (
                "Бокал классической формы из прозрачного стекла на тонкой ножке. Стекло не мутнеет и показывает цвет напитка.\n\n"
                "Подходит для вина, шампанского, коктейлей, соков и других охлаждённых напитков. Ножка удобно лежит "
                "в руке и не даёт напитку нагреваться от ладони.\n\n"
                "Уход: мойте вручную или в посудомоечной машине на бережном режиме.\n\n"
                "Хороший вариант для сервировки праздничного стола и для подарка на свадьбу, день рождения или новоселье."),
            "description_uz": (
                "Ingichka oyoqli, shaffof shishadan klassik shakldagi qadah. Shisha xiralashmaydi va ichimlik rangini ko‘rsatadi.\n\n"
                "Vino, shampan, kokteyl, sharbat va boshqa sovuq ichimliklar uchun mos. Oyog‘i qo‘lda qulay turadi "
                "va ichimlik kaftdan isib ketmaydi.\n\n"
                "Parvarish: qo‘lda yoki idish yuvish mashinasida ehtiyotkor rejimda yuving.\n\n"
                "Bayram dasturxoni uchun hamda to‘y, tug‘ilgan kun yoki yangi uyga sovg‘a sifatida yaxshi tanlov."),
            "characteristics": [
                ch("Материал", "стекло", "Material", "shisha"),
                ch("Цвет", "прозрачный", "Rang", "shaffof"),
                ch("Форма", "бокал на ножке", "Shakli", "oyoqli qadah"),
                ch("Уход", "посудомоечная машина, бережный режим", "Parvarish", "idish yuvish mashinasi, ehtiyotkor rejim"),
            ],
            "questions": "Объём бокала в мл; продаётся поштучно или набором (сколько штук); высота в см",
        },
    },
    {
        "shop": "SARGUM", "url": "https://uzum.uz/ru/product/tapochka-zhenskie-domashnie-3323363",
        "problem": "ошибка в названии («Тапочка женские»), описание — сплошная стена текста без размеров",
        "before": before("Тапочка женские, Домашние тапочки для женщин, мягкие и тёплые",
                         "Домашние тапочки, представленные в данной модели, предлагают сочетание мягкости, тепла и "
                         "практичности, что делает их оптимальным выбором для повседневного отдыха."),
        "after": {
            "category_hint": "Обувь → Женская обувь → Домашняя обувь",
            "name_ru": "Тапочки женские домашние из искусственного меха с вышивкой",
            "name_uz": "Ayollar uy shippagi, sun’iy mo‘ynadan, kashtali",
            "short_ru": "Мягкие тёплые тапочки из пушистого искусственного меха с аккуратной вышивкой.",
            "short_uz": "Momiq sun’iy mo‘ynadan tikilgan, chiroyli kashtali yumshoq va issiq shippak.",
            "description_ru": (
                "Домашние тапочки из мягкого искусственного меха с объёмной пушистой фактурой. Согревают ноги "
                "в прохладное время года.\n\n"
                "Тапочки лёгкие и мягкие, в них удобно отдыхать после работы и ходить по дому весь день.\n\n"
                "Аккуратная вышивка делает пару приятным подарком близким.\n\n"
                "Перед заказом сверьтесь с размерной сеткой."),
            "description_uz": (
                "Hajmli, momiq tuzilishga ega yumshoq sun’iy mo‘ynadan tikilgan uy shippagi. Salqin mavsumda "
                "oyoqlarni isitadi.\n\n"
                "Shippak yengil va yumshoq, ishdan keyin dam olish va kun bo‘yi uyda yurish uchun qulay.\n\n"
                "Chiroyli kashta juftlikni yaqinlarga yoqimli sovg‘aga aylantiradi.\n\n"
                "Buyurtmadan oldin o‘lchamlar jadvalini tekshiring."),
            "characteristics": [
                ch("Материал верха", "искусственный мех", "Ustki material", "sun’iy mo‘yna"),
                ch("Декор", "вышивка", "Bezak", "kashta"),
                ch("Назначение", "для дома", "Vazifasi", "uy uchun"),
                ch("Сезон", "осень, зима", "Mavsum", "kuz, qish"),
            ],
            "questions": "Размеры в наличии; материал подошвы; цвета; закрытый или открытый носок",
        },
    },
]

def main():
    md = ["# Было → стало: 3 карточки с Uzum (20.12.2026)\n",
          "Реальные карточки продавцов и та же карточка, сделанная по правилам. Проверка — та же, что в боте KartaPro.\n"]
    ok = True
    for d in DEMOS:
        b = [e for e in check(d["before"]) if "(uz)" not in e and "пустое поле" not in e]  # видели только русский текст
        a = check(d["after"])
        ok &= not a
        md += [f"\n## {d['shop']}\n", f"Ссылка: {d['url']}\n", f"Проблема: {d['problem']}\n",
               f"\n**Было:** {d['before']['name_ru']}\n", "\nАвтопроверка правил Uzum (русский текст):\n"] + ([f"- {e}\n" for e in b] or ["- формальных нарушений нет, слабое место — см. «Проблема»\n"])
        md += ["\n**Стало** (как выдаёт KartaPro):\n\n```\n" + "\n\n".join(render(d["after"], a)) + "\n```\n"]
        print(f"{d['shop']}: было {len(b)} замечаний, стало {len(a)}")
    open(os.path.join(HERE, "..", "outreach", "demo-before-after.md"), "w", encoding="utf-8").write("".join(md))
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
