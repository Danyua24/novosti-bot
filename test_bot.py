# -*- coding: utf-8 -*-
"""Проверка без сети и без Телеграма: python test_bot.py"""
import io, json, os, sys, tempfile, contextlib
import bot
bot.SEEN = os.path.join(tempfile.mkdtemp(), "seen.json")
bot.LENTY = [("Л", "🔥", "a", "rss", None), ("Б", "🟠", "b", "rss", None)]
bot.po_russki = lambda s: s
os.environ.update(TG_TOKEN="x", TG_CHAT="1")
ids, padaet, ushlo, prinimaet = [1, 2, 3], False, [], True
def skachat(u, telo=None):
    if u == "b" and padaet: raise OSError("нет связи")
    return "".join("<item><guid>%s</guid><title>Н%s</title><link>http://x/%s</link><description>o&lt;b&gt;%s</description></item>" % (i, i, i, i) for i in ids)
bot.skachat = skachat
def poslat(t):
    if prinimaet: ushlo.append(t)
    return prinimaet
bot.poslat = poslat
def shag():
    ushlo.clear(); sys.argv = ["bot.py"]
    with contextlib.redirect_stdout(io.StringIO()): return bot.main()
prinimaet = False; assert shag() == 1 and not os.path.exists(bot.SEEN), "ключ не принят — ошибка"
prinimaet = True; assert shag() == 0 and len(ushlo) == 1 and "включён" in ushlo[0], "первый запуск — одно приветствие"
assert shag() == 0 and not ushlo, "без нового — молчать"
ids = [4, 1, 2, 3]; shag(); assert len(ushlo) == 2 and "Н4" in ushlo[0], ushlo
shag(); assert not ushlo, "повтор одной новости"
ids = [5] + ids; prinimaet = False; assert shag() == 1
prinimaet = True; shag(); assert len(ushlo) == 2, "недошедшее должно прийти в следующий раз"
ids = [6] + ids; padaet = True; shag(); assert len(ushlo) == 1, "упавшая лента не держит остальные"
d = json.load(open(bot.SEEN, encoding="utf-8")); d["Б"]["upala"] -= 90000; json.dump(d, open(bot.SEEN, "w", encoding="utf-8"))
shag(); assert len(ushlo) == 1 and "сутки" in ushlo[0]; shag(); assert not ushlo, "о падении — один раз"
padaet = False; shag(); assert len(ushlo) == 1 and "Н6" in ushlo[0], "после подъёма догнать пропущенное"
ids = list(range(20, 6, -1)) + ids; shag(); assert len(ushlo) == 14 and "ещё 8" in ushlo[6], len(ushlo)
shag(); assert not ushlo
print("OK: 12 проверок")
from bot import razobrat
st = lambda x: json.dumps({"data": {"scheduled_reset": x, "active_watch": None}})
assert razobrat(st(None), "status", None, "https://s/api/v1/status") == []
r = razobrat(st({"id": "7", "text": "tomorrow", "expected_at": "2026-12-28T00:00:00.000Z", "source": {"url": "http://x/7"}}), "status", None, "https://s/api/v1/status")
assert len(r) == 1 and "28.12 в 01:00" in r[0]["o"] and r[0]["u"] == "http://x/7", r
from datetime import datetime
for utc, zhdu in (("2026-07-01T10:00+00:00", "01.07 в 12:00"), ("2026-10-25T00:59+00:00", "25.10 в 02:59"), ("2026-10-25T01:00+00:00", "25.10 в 02:00"), ("2027-03-28T01:00+00:00", "28.03 в 03:00")):
    assert bot.krakov(datetime.fromisoformat(utc)) == zhdu, utc
print("OK: обещание сброса и время")
