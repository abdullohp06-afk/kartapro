"""KartaPro — карточка товара для Uzum Market на узбекском и русском за 30 секунд.

Продавец присылает фото товара (с подписью или без) или текст о товаре.
Бот возвращает название, краткое описание, описание и характеристики на двух языках
и проверяет их по правилам модерации Uzum (rules.py). Если есть нарушения — одна попытка исправить.

Запуск: python app.py      (TELEGRAM_TOKEN, ANTHROPIC_API_KEY, OWNER_CONTACT в .env)
Тест:   python app.py --selftest
"""
import base64, datetime, json, os, sys, time, urllib.request, urllib.error
import anthropic
import rules

HERE = os.path.dirname(os.path.abspath(__file__))
_env = os.path.join(HERE, ".env")
if os.path.exists(_env):
    for line in open(_env, encoding="utf-8-sig"):  # utf-8-sig: Блокнот сохраняет с BOM
        k, _, v = line.strip().partition("=")
        if k and v and not k.startswith("#"):
            os.environ.setdefault(k.strip(), v.strip().strip('"\''))

MODEL = os.environ.get("MODEL", "claude-opus-5-5")
DATA = os.environ.get("DATA_DIR", os.path.join(HERE, "data"))
FREE_CARDS = int(os.environ.get("FREE_CARDS", "5"))
PRICE = os.environ.get("PRICE", "149 000 сум в месяц")
PRICE_UZ = os.environ.get("PRICE_UZ", "oyiga 149 000 so‘m")
STARS = int(os.environ.get("STARS_MONTH", "500"))  # цена месяца в звёздах Telegram
# Ручной режим: карточки делает владелец (пока нет баланса на API). Заказы пересылаются ему, его ответ уходит клиенту.
MANUAL = os.environ.get("MANUAL") == "1"
OWNER = os.environ.get("OWNER_CONTACT", "@bussines_cl").lstrip("@").lower()

def pay_text():
    c = os.environ.get("OWNER_CONTACT", "@bussines_cl")
    return (f"Подписка: {PRICE}, карточек без лимита.\nОплата: Click или Payme. Напишите {c} — пришлю реквизиты и включу подписку.\n\n"
            f"Obuna: {PRICE_UZ}, kartochkalar cheksiz.\nTo‘lov: Click yoki Payme. {c} ga yozing — rekvizitlarni yuboraman va obunani yoqaman.\n\n"
            f"Или сразу здесь: {STARS} ⭐ за 30 дней, кнопка оплаты ниже. · Yoki shu yerda: 30 kunga {STARS} ⭐.")
MAX_PHOTO = 5 * 1024 * 1024  # Uzum принимает фото до 5 МБ; больше нам и не нужно

S = {"type": "string"}
CARD_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["name_ru", "name_uz", "short_ru", "short_uz", "description_ru", "description_uz", "characteristics", "category_hint", "questions"],
    "properties": {
        "name_ru": S, "name_uz": S, "short_ru": S, "short_uz": S, "description_ru": S, "description_uz": S,
        "characteristics": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["name_ru", "value_ru", "name_uz", "value_uz"],
            "properties": {"name_ru": S, "value_ru": S, "name_uz": S, "value_uz": S}}},
        "category_hint": S, "questions": S,
    },
}

SYSTEM = """Ты эксперт по карточкам товаров Uzum Market. По фото и/или словам продавца составь карточку.

Требования Uzum (обязательны):
- Каждое текстовое поле на двух языках: узбекский — латиницей (o‘, g‘, sh, ch), русский — кириллицей. Грамотно, без ошибок.
- Название: по схеме «Тип товара + бренд + модель + ключевая характеристика», минимум 3 слова, с большой буквы, без сокращений, без эмодзи, из символов только , . : ; - – ( ) / “” % x *. Не перечисляй однотипные ключевые слова. Если вариантов несколько (цвета, размеры) — укажи их количество, например «4 цвета».
- Запрещено во всех полях: акция, бесплатно, заказать, купить, кэшбек, новинка, new, оригинал, распродажа, sale, скидка, тренд, топ, хит; сравнения цены и товара (дешево, выгодная цена, лучший, номер 1, только у нас, лидер продаж); узбекские аналоги (chegirma, bepul, sotib oling, eng yaxshi, arzon, xit, top); отзывы, рейтинг, число заказов; контакты, ссылки, другие сервисы; медицинские обещания («лечит»); CapsLock кроме брендов; «!!!».
- short_*: 1–2 предложения.
- description_*: для чего товар и как пользоваться, преимущества, вся информация для решения о покупке. Структурируй короткими абзацами. 600–1200 знаков.
- characteristics: 4–10 пунктов (материал, размер, цвет, объём, комплектация, страна и т. п.).

Главное правило: пиши только то, что видно на фото или сказал продавец. Не выдумывай бренд, состав, размеры, страну, гарантию. Если важного факта нет — не пиши его, а добавь вопрос в questions (по-русски, коротко, через «; »). Если всё есть — questions пустая строка.
category_hint: самая узкая подходящая категория каталога Uzum по-русски, например «Электроника → Аксессуары → Чехлы»."""

# ---------- хранение ----------
def load(name, default):
    try:
        return json.load(open(os.path.join(DATA, name), encoding="utf-8"))
    except FileNotFoundError:
        return default
    except json.JSONDecodeError:  # битый файл (OneDrive, ручная правка): сохраняем копию, не молча
        bad = os.path.join(DATA, name)
        os.replace(bad, bad + f".bad-{int(time.time())}")
        print(f"{name} повреждён, копия сохранена как {name}.bad-*", file=sys.stderr)
        return default

def save(name, obj):
    os.makedirs(DATA, exist_ok=True)
    p = os.path.join(DATA, name)
    json.dump(obj, open(p + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)

# ---------- Telegram ----------
def tg(method, **params):
    req = urllib.request.Request(f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/{method}",
                                 data=json.dumps(params).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["result"]

def download_photo(file_id):
    f = tg("getFile", file_id=file_id)
    if f.get("file_size", 0) > MAX_PHOTO:
        return None
    url = f"https://api.telegram.org/file/bot{os.environ['TELEGRAM_TOKEN']}/{f['file_path']}"
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read(MAX_PHOTO + 1)

def invoice(chat):
    # Звёзды (XTR) не требуют платёжного провайдера: provider_token пустой
    try:
        tg("sendInvoice", chat_id=chat, title="KartaPro: 30 дней", description="Карточки Uzum на uz/ru без лимита, 30 дней.",
           payload="month", currency="XTR", prices=[{"label": "30 дней", "amount": STARS}], provider_token="")
    except OSError as e:
        print("invoice error:", e, file=sys.stderr)

def send(chat, text):
    for i in range(0, len(text), 4000):  # лимит Telegram 4096 символов
        try:
            tg("sendMessage", chat_id=chat, text=text[i:i + 4000], disable_web_page_preview=True)
        except OSError as e:  # URLError, таймауты и обрывы соединения
            print("send error:", e, file=sys.stderr)

# ---------- Claude ----------
def ask(client, messages):
    try:
        r = client.beta.messages.create(
            model=MODEL, max_tokens=8000, system=SYSTEM, messages=messages,
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            output_config={"format": {"type": "json_schema", "schema": CARD_SCHEMA}},
        )
    except (anthropic.APIStatusError, anthropic.APIConnectionError) as e:
        print("Claude error:", e, file=sys.stderr)
        return None
    if r.stop_reason in ("refusal", "max_tokens"):
        return None
    text = next((b.text for b in r.content if b.type == "text"), None)
    try:
        return json.loads(text) if text else None
    except json.JSONDecodeError:
        return None

def make_card(client, photo, caption):
    content = []
    if photo:
        mime = ("image/png" if photo[:4] == b"\x89PNG" else "image/webp" if photo[8:12] == b"WEBP"
                else "image/gif" if photo[:4] == b"GIF8" else "image/jpeg")
        content.append({"type": "image", "source": {"type": "base64", "media_type": mime,
                                                    "data": base64.b64encode(photo).decode()}})
    content.append({"type": "text", "text": caption or "Составь карточку по фото."})
    msgs = [{"role": "user", "content": content}]
    card = ask(client, msgs)
    if not card:
        return None, []
    errs = rules.check(card)
    if errs:  # одна попытка исправить по списку нарушений
        msgs += [{"role": "assistant", "content": json.dumps(card, ensure_ascii=False)},
                 {"role": "user", "content": "Модерация Uzum отклонит карточку: " + "; ".join(errs) + ". Исправь эти нарушения, остальное не меняй."}]
        fixed = ask(client, msgs)
        if fixed:
            card, errs = fixed, rules.check(fixed)
    return card, errs

def render(card, errs):
    chars = lambda lang: "\n".join(f"• {c['name_' + lang]}: {c['value_' + lang]}" for c in card["characteristics"])
    out = [
        f"Категория: {card['category_hint']}",
        f"НАЗВАНИЕ (ru)\n{card['name_ru']}\n\nNOMI (uz)\n{card['name_uz']}",
        f"КРАТКОЕ ОПИСАНИЕ (ru)\n{card['short_ru']}\n\nQISQA TAVSIF (uz)\n{card['short_uz']}",
        f"ОПИСАНИЕ (ru)\n{card['description_ru']}",
        f"TAVSIF (uz)\n{card['description_uz']}",
        f"ХАРАКТЕРИСТИКИ (ru)\n{chars('ru')}\n\nXUSUSIYATLAR (uz)\n{chars('uz')}",
    ]
    check = ("✅ Проверено по правилам модерации Uzum: нарушений нет." if not errs
             else "⚠️ Проверьте перед публикацией:\n" + "\n".join("• " + e for e in errs))
    if card["questions"].strip():
        check += "\n\nЧтобы карточка была полнее, уточните: " + card["questions"].strip() + "\nПришлите фото ещё раз с ответами в подписи."
    out.append(check)
    return out

# ---------- бот ----------
HELLO = ("Assalomu alaykum! Я делаю карточку товара для Uzum Market на узбекском и русском за 30 секунд "
         "и проверяю её по правилам модерации.\n\nПришлите фото товара. В подписи можно добавить бренд, размер, "
         "состав — так карточка будет точнее.\n\nБесплатно: {free} карточек. KartaPro не связан с Uzum Market.")

HELLO_MANUAL = ("Assalomu alaykum! Делаем карточку товара для Uzum Market на узбекском и русском, по правилам модерации. "
                "Готово в течение 24 часов, сюда же.\n\nПришлите фото товара и в подписи что знаете: бренд, размер, состав, цвета.\n\n"
                "Tovar rasmini yuboring — 24 soat ichida o‘zbek va rus tilidagi kartochkani shu yerga yuboramiz.\n\n"
                "Бесплатно: {free} карточки. KartaPro не связан с Uzum Market.")

class Bot:
    def __init__(self, client):
        self.client = client
        self.users = load("users.json", {})  # chat -> {"cards": n, "paid_until": "YYYY-MM-DD"}; "_owner" -> chat владельца
        self.leads = load("leads.json", {})  # id пересланного владельцу сообщения -> chat клиента

    def allowed(self, u):
        return u.get("paid_until", "") >= datetime.date.today().isoformat() or u.get("cards", 0) < FREE_CARDS

    def handle(self, chat, text, photo_id, msg_id=None):
        u = self.users.setdefault(str(chat), {"cards": 0})
        if text and text.startswith("/start"):
            src = text.split(maxsplit=1)[1:]  # t.me/kartapro_uz_bot?start=tiktok → откуда пришёл клиент
            if src and "src" not in u:
                u["src"] = src[0][:32]
                save("users.json", self.users)
            return [(HELLO_MANUAL if MANUAL else HELLO).format(free=FREE_CARDS)]
        if text and text.startswith(("/pay", "/tarif")):
            invoice(chat)
            return [pay_text()]
        if not photo_id and len((text or "").strip()) < 15:
            return ["Пришлите фото товара или опишите товар подробнее: что это, бренд, размер, материал."]
        if not self.allowed(u):
            invoice(chat)
            return [f"Бесплатные карточки закончились ({FREE_CARDS} из {FREE_CARDS}).\nBepul kartochkalar tugadi ({FREE_CARDS}/{FREE_CARDS}).\n\n" + pay_text()]
        if MANUAL:
            return self.order(chat, u, msg_id)
        photo = None
        if photo_id:
            try:
                photo = download_photo(photo_id)
            except OSError:
                photo = None
            if not photo or len(photo) > MAX_PHOTO:
                return ["Не получилось загрузить фото. Пришлите его ещё раз, до 5 МБ."]
        send(chat, "Составляю карточку, это займёт до минуты…")
        card, errs = make_card(self.client, photo, (text or "").strip()[:2000])
        if not card:
            return ["Не получилось составить карточку. Попробуйте ещё раз или пришлите другое фото."]
        u["cards"] = u.get("cards", 0) + 1
        save("users.json", self.users)
        msgs = render(card, errs)
        left = FREE_CARDS - u["cards"]
        if u.get("paid_until", "") < datetime.date.today().isoformat() and left >= 0:
            msgs.append(f"Осталось бесплатных карточек: {left}.")
        return msgs

    def order(self, chat, u, msg_id):
        owner = self.users.get("_owner")
        if owner and msg_id:
            fwd = tg("forwardMessage", chat_id=owner, from_chat_id=chat, message_id=msg_id)
            self.leads[str(fwd["message_id"])] = chat
            save("leads.json", self.leads)
        else:  # владелец ещё не нажал /start: заказ не теряем, он лежит в leads.json
            self.leads.setdefault("waiting", []).append([chat, msg_id])
            save("leads.json", self.leads)
        u["cards"] = u.get("cards", 0) + 1
        save("users.json", self.users)
        left = max(FREE_CARDS - u["cards"], 0)
        return ["Принято! Карточку на узбекском и русском пришлём сюда в течение 24 часов.\n"
                "Qabul qilindi! O‘zbek va rus tilidagi kartochkani 24 soat ichida shu yerga yuboramiz."
                + ("" if u.get("paid_until", "") >= datetime.date.today().isoformat() else f"\n\nОсталось бесплатных карточек: {left}.")]

    def from_owner(self, chat, m):
        """Владелец: запоминаем его чат; ответ на пересланный заказ отправляем клиенту. True — сообщение обработано."""
        if (m.get("from") or {}).get("username", "").lower() != OWNER:
            return False
        if self.users.get("_owner") != chat:
            self.users["_owner"] = chat
            save("users.json", self.users)
        if m.get("text") == "/stats":
            send(chat, self.stats())
            return True
        client = self.leads.get(str((m.get("reply_to_message") or {}).get("message_id")))
        if not client or not m.get("text"):
            return False
        send(client, m["text"])
        send(chat, "Отправлено клиенту.")
        return True

    def stats(self):
        """Отчёт владельцу: сколько людей, заказов, оплат и откуда пришли."""
        people = {k: v for k, v in self.users.items() if not k.startswith("_") and k != str(self.users.get("_owner"))}
        today = datetime.date.today().isoformat()
        src = {}
        for u in people.values():
            src[u.get("src", "—")] = src.get(u.get("src", "—"), 0) + 1
        return (f"KartaPro: клиентов {len(people)}, карточек заказано {sum(u.get('cards', 0) for u in people.values())}, "
                f"подписок активно {sum(1 for u in people.values() if u.get('paid_until', '') >= today)}, "
                f"ждут владельца {len(self.leads.get('waiting', []))}.\nОткуда: " + (", ".join(f"{k} {n}" for k, n in sorted(src.items())) or "—"))

    def paid(self, chat, charge_id):
        """Оплата звёздами: +30 дней от конца текущей подписки. Один платёж учитывается один раз."""
        u = self.users.setdefault(str(chat), {"cards": 0})
        if charge_id in u.setdefault("charges", []):
            return
        today = datetime.date.today()
        start = max(today, datetime.date.fromisoformat(u["paid_until"]) if u.get("paid_until") else today)
        u["paid_until"] = (start + datetime.timedelta(days=30)).isoformat()
        u["charges"].append(charge_id)
        save("users.json", self.users)
        send(chat, f"Оплата получена, спасибо! Подписка до {u['paid_until']}. Присылайте фото товаров.\nTo‘lov qabul qilindi. Obuna {u['paid_until']} gacha.")

    def run(self):
        offset, albums = 0, {}  # albums: chat -> последний media_group_id
        print(f"KartaPro запущен, модель {MODEL}")
        while True:
            try:
                updates = tg("getUpdates", offset=offset, timeout=50, allowed_updates=["message", "pre_checkout_query"])
            except OSError as e:  # URLError и TimeoutError — подклассы OSError
                print("Telegram error:", e, file=sys.stderr); time.sleep(5); continue
            for upd in updates:
                offset = upd["update_id"] + 1
                q = upd.get("pre_checkout_query")
                if q:  # Telegram ждёт ответ 10 секунд, иначе платёж отменится
                    ok = q.get("invoice_payload") == "month" and q.get("currency") == "XTR" and q.get("total_amount") == STARS
                    try:
                        tg("answerPreCheckoutQuery", pre_checkout_query_id=q["id"], ok=ok, **({} if ok else {"error_message": "Цена изменилась, нажмите /pay ещё раз."}))
                    except OSError as e:
                        print("precheckout error:", e, file=sys.stderr)
                    continue
                m = upd.get("message") or {}
                if m.get("successful_payment"):
                    self.paid(m["chat"]["id"], m["successful_payment"]["telegram_payment_charge_id"])
                    continue
                if m.get("chat", {}).get("type") != "private":
                    continue
                chat, album = m["chat"]["id"], m.get("media_group_id")
                if self.from_owner(chat, m):
                    continue
                if album and albums.get(chat) == album:
                    continue  # альбом = одна карточка по первому фото, а не N списанных бесплатных
                albums[chat] = album
                doc = m.get("document") or {}
                photo_id = (m["photo"][-1]["file_id"] if m.get("photo")  # последний — самый крупный
                            else doc["file_id"] if doc.get("mime_type", "").startswith("image/") else None)  # фото «файлом»
                try:
                    for msg in self.handle(chat, m.get("text") or m.get("caption"), photo_id, m.get("message_id")):
                        send(chat, msg)
                except Exception as e:  # одно плохое сообщение не должно ронять бота
                    print("handle error:", type(e).__name__, e, file=sys.stderr)
                    send(chat, "Что-то пошло не так. Попробуйте ещё раз.")

# ---------- самопроверка без сети ----------
def selftest():
    import tempfile
    global DATA, download_photo, send, invoice, MANUAL, FREE_CARDS
    DATA, MANUAL, FREE_CARDS = tempfile.mkdtemp(), False, 5  # самотест не зависит от .env
    sent, invoices = [], []
    invoice = lambda c: invoices.append(c)
    send = lambda c, t: sent.append(t)
    download_photo = lambda fid: b"\xff\xd8fakejpeg"
    good = {"name_ru": "Футболка мужская хлопковая, белая", "name_uz": "Erkaklar futbolkasi paxtali, oq",
            "short_ru": "Футболка из хлопка на каждый день.", "short_uz": "Har kuni uchun paxta futbolka.",
            "description_ru": "Мягкий хлопок.", "description_uz": "Yumshoq paxta.",
            "characteristics": [{"name_ru": "Цвет", "value_ru": "белый", "name_uz": "Rangi", "value_uz": "oq"}],
            "category_hint": "Одежда → Мужчинам → Футболки", "questions": "Какой состав ткани?"}
    bad = dict(good, name_ru="Футболка хит")
    replies = [bad, good]
    calls = []
    globals()["ask"] = lambda client, msgs: (calls.append(msgs), replies.pop(0))[1]
    b = Bot(None)
    assert "Uzum" in b.handle(1, "/start tiktok", None)[0] and b.users["1"]["src"] == "tiktok"
    b.handle(1, "/start other", None)
    assert b.users["1"]["src"] == "tiktok"  # первый источник не перезаписывается
    assert "фото" in b.handle(1, "привет", None)[0]
    out = b.handle(1, "белая, L", "file1")
    assert len(calls) == 2 and "стоп-слова" in calls[1][-1]["content"], calls  # вторая попытка получила нарушения
    assert any("нарушений нет" in o for o in out) and any("Футболка мужская" in o for o in out), out
    assert any("Какой состав" in o for o in out) and out[-1] == "Осталось бесплатных карточек: 4."
    assert calls[0][0]["content"][0]["type"] == "image"
    b.users["1"]["cards"] = FREE_CARDS
    wall = b.handle(1, "ещё одну", "file2")[0]
    assert "закончились" in wall and "tugadi" in wall and PRICE in wall and "Payme" in wall and "@" in wall, wall
    assert invoices == [1], invoices  # стена оплаты сразу шлёт счёт в звёздах
    assert "администратор" not in b.handle(1, "/pay", None)[0] and invoices == [1, 1]
    b.paid(1, "ch1"); b.paid(1, "ch1")
    d30 = (datetime.date.today() + datetime.timedelta(days=30)).isoformat()
    assert b.users["1"]["paid_until"] == d30 and b.allowed(b.users["1"]), b.users["1"]  # один платёж = 30 дней, не 60
    b.paid(1, "ch2")
    assert b.users["1"]["paid_until"] == (datetime.date.today() + datetime.timedelta(days=60)).isoformat()  # продление от конца
    b.users["1"]["paid_until"] = "2999-01-01"
    replies.append(good)
    assert any("Футболка" in o for o in b.handle(1, "", "file3"))
    assert Bot(None).users["1"]["cards"] == FREE_CARDS + 1  # счётчик пережил перезапуск
    # цикл: альбом -> одна карточка, фото файлом принимается, падение handle не роняет бота
    msg = lambda uid, **k: {"update_id": uid, "message": dict({"chat": {"id": 7, "type": "private"}}, **k)}
    batches = [[msg(1, photo=[{"file_id": "a"}], media_group_id="g", caption="x"), msg(2, photo=[{"file_id": "b"}], media_group_id="g"),
                msg(3, document={"file_id": "d", "mime_type": "image/png"}), msg(4, text="boom"),
                {"update_id": 5, "pre_checkout_query": {"id": "q1", "invoice_payload": "month", "currency": "XTR", "total_amount": STARS}},
                {"update_id": 6, "pre_checkout_query": {"id": "q2", "invoice_payload": "month", "currency": "XTR", "total_amount": 1}},
                msg(7, successful_payment={"telegram_payment_charge_id": "ch9"})]]
    answers = []
    def fake_tg(method, **p):
        if method == "answerPreCheckoutQuery":
            return answers.append((p["pre_checkout_query_id"], p["ok"]))
        if batches:
            return batches.pop(0)
        raise KeyboardInterrupt
    globals()["tg"] = fake_tg
    seen = []
    def fake_handle(chat, text, pid, mid=None):
        if text == "boom":
            raise ValueError("boom")
        seen.append(pid); return []
    r = Bot(None); r.handle = fake_handle
    try:
        r.run()
    except KeyboardInterrupt:
        pass
    assert seen == ["a", "d"], seen
    assert answers == [("q1", True), ("q2", False)], answers
    assert "ch9" in r.users["7"]["charges"] and r.users["7"]["paid_until"] == d30
    assert any(s.startswith("Что-то пошло не так") for s in sent), sent
    assert sent[-1].startswith("Оплата получена"), sent[-1]
    # ручной режим: заказ уходит владельцу, его ответ — клиенту
    MANUAL, calls_tg, out_msgs = True, [], []
    globals()["tg"] = lambda method, **p: (calls_tg.append((method, p)), {"message_id": 500})[1]
    send = lambda c, t: out_msgs.append((c, t))
    mb = Bot(None)
    assert mb.from_owner(42, {"from": {"username": OWNER.upper()}, "text": "/start"}) is False and mb.users["_owner"] == 42
    reply = mb.handle(9, "", "f9", 77)[0]
    assert "24 часов" in mb.handle(9, "/start", None)[0]
    assert "Принято" in reply and calls_tg[-1] == ("forwardMessage", {"chat_id": 42, "from_chat_id": 9, "message_id": 77}), calls_tg
    assert mb.users["9"]["cards"] == 1 and Bot(None).leads["500"] == 9
    assert mb.from_owner(42, {"from": {"username": OWNER}, "text": "КАРТОЧКА", "reply_to_message": {"message_id": 500}})
    assert (9, "КАРТОЧКА") in out_msgs and (42, "Отправлено клиенту.") in out_msgs
    assert mb.from_owner(5, {"from": {"username": "stranger"}, "text": "x", "reply_to_message": {"message_id": 500}}) is False  # чужой не может писать клиентам
    st = mb.stats()
    assert st.startswith("KartaPro: клиентов 3, карточек заказано 7, подписок активно 2") and "tiktok 1" in st, st  # владелец 42 не считается клиентом
    assert mb.from_owner(42, {"from": {"username": OWNER}, "text": "/stats"}) and out_msgs[-1] == (42, st)
    print("selftest ok")

if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    else:
        Bot(anthropic.Anthropic(timeout=90, max_retries=1)).run()  # зависший запрос не держит всех по 10 минут
