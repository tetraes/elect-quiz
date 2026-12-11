import json, os, urllib.request

MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")  # 動かない時はここを変える
KEY = os.environ["GEMINI_API_KEY"]
COUNT = 15

kb = open("knowledge.txt", encoding="utf-8").read()
bank = json.load(open("questions.json", encoding="utf-8"))
old = [b["q"] for b in bank][-40:]

prompt = f"""あなたは早押しクイズの作問者です。次の【知識ベース】に書かれている事実だけを使い、日本語で問題を{COUNT}問作ってください。
- 知識ベースに無い事実は絶対に使わない。マイナーな内容も歓迎。
- 問題文は前半が難しく、後半で答えが絞れる形にする。年齢は出さず生年月日で問う。
- 各問題に難易度 d を付ける。1=初級(グループ名・結成・デビュー・人数・リーダー・愛称など有名な基本情報)、2=中級(出身地・メンバーカラー・センター曲・出演作など)、3=上級(元所属・特技・細かい日付・エピソードなどマイナーな情報)。初級・中級・上級をバランスよく含める。
- 答えは短い語句。答えが人名なら、alt にひらがな表記・愛称・名字のみ・名前のみを必ず含める。
- 問題文に答えそのものを含めない。
- 次の既出問題と重複しない: {json.dumps(old, ensure_ascii=False)}
出力はJSON配列のみ: [{{"q":"問題文","a":"正解","alt":["許容表記"],"d":2}}]

【知識ベース】
{kb}"""

req = urllib.request.Request(
    f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
    data=json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }).encode(),
    headers={"Content-Type": "application/json", "x-goog-api-key": KEY},
)
res = json.load(urllib.request.urlopen(req, timeout=120))
items = json.loads(res["candidates"][0]["content"]["parts"][0]["text"])

seen = {b["q"] for b in bank}
added = 0
for it in items:
    try:
        q, a, alt = it["q"].strip(), it["a"].strip(), [str(x) for x in it.get("alt", [])]
    except Exception:
        continue
    if not q or not a or q in seen or a in q or len(q) > 150:
        continue
    d = it.get("d") if it.get("d") in (1, 2, 3) else 2
    bank.append({"q": q, "a": a, "alt": alt, "d": d})
    seen.add(q)
    added += 1

json.dump(bank, open("questions.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print(f"added {added}, total {len(bank)}")
