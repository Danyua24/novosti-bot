# -*- coding: utf-8 -*-
"""Новости и лимиты ChatGPT / Codex / Claude в Телеграм. Только stdlib, без ИИ и без платных API.

  python bot.py             проверить ленты, новое послать в Телеграм, запомнить в seen.json
  python bot.py --suho      то же, но печатать вместо отправки и ничего не запоминать
  python bot.py --primer    показать по одному свежему сообщению из каждой ленты (не слать)

Ключи — только из окружения: TG_TOKEN, TG_CHAT. Первый запуск шлёт только «бот включён» и запоминает то, что уже есть.
Лента упала — остальные работают; лежит сутки подряд — одно сообщение об этом.
"""
import html, json, os, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
SEEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "seen.json")
UA = {"User-Agent": "Mozilla/5.0 (news-to-telegram bot)"}
MAX_ZA_RAZ = 6          # больше шести новостей за проверку — остальное одной строкой

# имя, значок, адрес, вид, фильтр по рубрике (None — всё)
LENTY = [
    ("Лимиты Codex", "🔥", "https://gpt-resets.com/rss.xml", "rss", None),
    ("Лимиты Codex: обещан сброс", "⏳", "https://gpt-resets.com/api/v1/status", "status", None),
    ("Лимиты Claude", "🔥", "https://claude-reset.com/rss.xml", "rss", None),
    ("Лимиты Claude: обещан сброс", "⏳", "https://claude-reset.com/api/v1/status", "status", None),
    ("Новое в ChatGPT", "🟢", "https://help.openai.com/en/articles/6825453-chatgpt-release-notes", "h2", None),
    ("Новости OpenAI", "🟢", "https://openai.com/news/rss.xml", "rss", r"product|release"),
    ("Codex", "🟢", "https://developers.openai.com/codex/changelog/rss.xml", "rss", None),
    ("Новое в Claude", "🟠", "https://support.claude.com/en/articles/12138966-release-notes", "h2", None),
    ("Новости Anthropic", "🟠", "https://www.anthropic.com/news", "anthropic", None),
]


def skachat(url, telo=None):
    for n in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=telo, headers=UA), timeout=20) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if n:
                raise
            time.sleep(2)


def chisto(s):
    s = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", s, flags=re.S)
    s = re.sub(r"<[^>]+>", " ", html.unescape(s))
    s = re.sub(r"\s+", " ", html.unescape(s)).strip()
    return re.sub(r"\s*Data from .{0,40}\(https?://\S+\)\s*$", "", s)


def krakov(d):
    d = d.astimezone(timezone.utc)               # без tzdata: на Windows её нет
    posl = lambda mes: max(x for x in (datetime(d.year, mes, n, 1, tzinfo=timezone.utc) for n in range(25, 32)) if x.weekday() == 6)
    return (d + timedelta(hours=2 if posl(3) <= d < posl(10) else 1)).strftime("%d.%m в %H:%M")


def razobrat(tekst, vid, filtr, adres=""):
    out = []
    if vid == "status":                          # обещание сброса: чаще всего его нет, это не поломка
        d = json.loads(tekst)["data"]
        for k in ("scheduled_reset", "active_watch"):
            x = d.get(k)
            if isinstance(x, dict):
                vremya = [krakov(datetime.fromisoformat(v.replace("Z", "+00:00"))) for v in x.values()
                          if isinstance(v, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT[\d:.]+Z", v)]
                u = (x.get("source") or {}).get("url") or x.get("url") or adres.split("/api")[0]
                out.append({"id": str(x.get("id") or u), "t": "Обещан сброс", "u": u,
                            "o": (x.get("text") or "") + (" (время на сайте, по Кракову: %s)" % ", ".join(vremya) if vremya else "")})
        return out
    if vid == "anthropic":
        for m in re.finditer(r'<a[^>]+href="(/news/[a-z0-9-]+)"[^>]*>(.*?)</a>', tekst, re.S):
            zag = re.search(r"<(h[1-4])[^>]*>(.*?)</\1>", m[2], re.S)
            if zag:                              # без заголовка — это рубрика или картинка
                op = re.search(r"<p[^>]*>(.*?)</p>", m[2], re.S)
                out.append({"id": m[1], "t": chisto(zag[2]), "o": chisto(op[1]) if op else "",
                            "u": "https://www.anthropic.com" + m[1]})
    elif vid == "h2":                            # страница обновлений: подзаголовок = одна новость
        tekst = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", tekst, flags=re.S)
        kuski = re.split(r"<h2[^>]*>(.*?)</h2>", tekst, flags=re.S)
        for zag, telo in zip(kuski[1::2], kuski[2::2]):
            t = chisto(zag)
            out.append({"id": t, "t": t, "o": chisto(re.split(r"<h1|<footer", telo)[0][:6000]), "u": adres})
    else:
        for x in re.findall(r"<(?:item|entry)[ >].*?</(?:item|entry)>", tekst, re.S):
            def g(*imena):
                for i in imena:
                    m = re.search(r"<%s(?: [^>]*)?>(.*?)</%s>" % (i, i), x, re.S)
                    if m:
                        return m[1]
                return ""
            if filtr and not re.search(filtr, " ".join(re.findall(r"<category[^>]*>(.*?)</category>", x, re.S)), re.I):
                continue
            ssylka = chisto(g("link")) or html.unescape((re.search(r'<link[^>]*href="([^"]+)', x) or ["", ""])[1])
            try:
                kogda = krakov(parsedate_to_datetime(chisto(g("pubDate")))) if "reset" in adres else ""
            except (ValueError, TypeError):
                kogda = ""
            out.append({"id": chisto(g("guid", "id")) or ssylka, "t": chisto(g("title")), "k": kogda,
                        "o": chisto(g("description", "content", "summary")), "u": ssylka})
    vid_, res = set(), []
    for n in out:
        if re.fullmatch(r"[\d.\sv]*", n["o"]) and re.search(r"\d+\.\d+\.\d+", n["t"]):
            continue                             # голый номер версии без описания — не новость
        if n["id"] and n["id"] not in vid_:
            vid_.add(n["id"]); res.append(n)
    if not res:
        raise ValueError("лента пустая: сменился формат")
    return res


def po_russki(s):
    """Перевод бесплатным адресом Google; не ответил — оставить английский."""
    if not s:
        return s
    try:
        q = urllib.parse.urlencode({"client": "gtx", "sl": "auto", "tl": "ru", "dt": "t", "q": s})
        r = "".join(k[0] for k in json.loads(skachat("https://translate.googleapis.com/translate_a/single?" + q))[0] if k[0])
        return re.sub(r"Клод\w*", "Claude", re.sub(r"Кодекс\w*", "Codex", r))
    except Exception:
        return s


def soobshchenie(imya, znak, n):
    o = n["o"][:500].rsplit(" ", 1)[0] + "…" if len(n["o"]) > 500 else n["o"]
    e = lambda s: html.escape(s, quote=False)
    chasti = ["%s <b>%s</b>" % (znak, e(imya)), "<b>%s</b>" % e(po_russki(n["t"]))]
    if n.get("k"):                               # твит мог быть написан раньше: «завтра» в нём — не от сегодня
        chasti.append("Уже произошло: %s по Кракову. Твит ниже мог выйти раньше." % n["k"])
    if o and o != n["t"]:
        chasti.append(e(po_russki(o)))
    return "\n".join(chasti + [e(n["u"])])


def poslat(tekst):
    d = urllib.parse.urlencode({"chat_id": os.environ["TG_CHAT"], "text": tekst, "parse_mode": "HTML"}).encode()
    try:
        with urllib.request.urlopen("https://api.telegram.org/bot%s/sendMessage" % os.environ["TG_TOKEN"], d, timeout=20) as r:
            return json.load(r)["ok"]
    except Exception as e:                      # адрес с токеном в журнал не печатать
        try:
            prichina = json.loads(e.read()).get("description", "")
        except Exception:
            prichina = ""
        print("Телеграм не принял:", type(e).__name__, getattr(e, "code", ""), prichina)
        return False


def main():
    suho, primer = "--suho" in sys.argv, "--primer" in sys.argv
    seen = json.load(open(SEEN, encoding="utf-8")) if os.path.exists(SEEN) else {}
    do = json.dumps(seen, sort_keys=True)
    if not seen and not (suho or primer):        # самый первый запуск: проверить ключ и чат живым сообщением
        if not poslat("✅ Бот включён. Буду присылать лимиты и новое в ChatGPT, Codex и Claude."):
            return 1
    slat = print if suho or primer else poslat

    def odna(l):
        try:
            return razobrat(skachat(l[2]), l[3], l[4], l[2]), None
        except Exception as e:
            return None, "%s %s" % (type(e).__name__, e)
    with ThreadPoolExecutor(len(LENTY)) as p:
        otvety = list(p.map(odna, LENTY))
    oshibka = False
    for l, (novosti, beda) in zip(LENTY, otvety):
        imya, znak = l[0], l[1]
        z = seen.get(imya)
        if beda:
            print("✗", imya, beda)
            if z and not (suho or primer):
                z.setdefault("upala", int(time.time()))
                if time.time() - z["upala"] > 86400 and not z.get("skazal"):
                    z["skazal"] = bool(slat("⚠️ Лента «%s» не отвечает сутки." % imya))
            continue
        print("✓", imya, len(novosti))
        if primer:
            if novosti: slat(soobshchenie(imya, znak, novosti[0]) + "\n"); continue
        if z is None:
            seen[imya] = {"ids": [n["id"] for n in novosti]}; continue
        z.pop("upala", None); z.pop("skazal", None)
        novye = [n for n in novosti if n["id"] not in set(z["ids"])][::-1]
        for n in novye[-MAX_ZA_RAZ:]:
            if slat(soobshchenie(imya, znak, n)) is False:
                oshibka = True; continue        # не дошло — не запоминать, повторить в следующий раз
            z["ids"].insert(0, n["id"])
        lishnie = novye[:-MAX_ZA_RAZ]
        if lishnie and slat("%s %s: ещё %d новостей, смотри %s" % (znak, imya, len(lishnie), l[2])) is not False:
            z["ids"] = [n["id"] for n in lishnie] + z["ids"]
        z["ids"] = z["ids"][:1500]
    if not (suho or primer) and json.dumps(seen, sort_keys=True) != do:
        json.dump(seen, open(SEEN, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    return 1 if oshibka else 0


if __name__ == "__main__":
    sys.exit(main())
