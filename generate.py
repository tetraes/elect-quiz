import json, os, re, sys, urllib.error, urllib.request

KEY = os.environ["GEMINI_API_KEY"]
BASE = "https://generativelanguage.googleapis.com/v1beta"


def pick_model():
    """使えるモデルの一覧から、最新の flash を自動で選ぶ"""
    env = os.environ.get("GEMINI_MODEL")
    if env:
        return env
    req = urllib.request.Request(f"{BASE}/models?pageSize=200", headers={"x-goog-api-key": KEY})
    items = json.load(urllib.request.urlopen(req, timeout=60)).get("models", [])
    names = [m["name"].split("/")[-1] for m in items if "generateContent" in m.get("supportedGenerationMethods", [])]
    plain = [n for n in names if re.fullmatch(r"gemini-[\d.]+-flash", n)]
    plain.sort(key=lambda n: [int(x) for x in re.findall(r"\d+", n)], reverse=True)
    if plain:
        return plain[0]
    other = [n for n in names if "flash" in n and not re.search(r"image|tts|live|audio|thinking", n)]
    if other:
        return sorted(other)[-1]
    sys.exit("使えるモデルが見つかりません: " + ", ".join(names[:20]))


try:
    MODEL = pick_model()
except urllib.error.HTTPError as e:
    sys.exit(f"モデル一覧を取れませんでした HTTP {e.code}: {e.read().decode()[:300]}")
print("model:", MODEL)
COUNT = 15

kb = open("knowledge.txt", encoding="utf-8").read()
bank = json.load(open("questions.json", encoding="utf-8"))
old = [b["q"] for b in bank][-40:]

from collections import Counter
GN = {"L": "=LOVE", "N": "≠ME", "J": "≒JOY"}
cnt = Counter()
for b in bank:
    for x in b.get("g", ["L"]):
        cnt[x] += 1
focus = min(GN, key=lambda k: cnt[k])  # 問題が一番少ないグループを中心に作る
print("focus:", GN[focus], dict(cnt))

prompt = f"""あなたは早押しクイズの作問者です。次の【知識ベース】に書かれている事実だけを使い、日本語で問題を{COUNT}問作ってください。
- 知識ベースに無い事実は絶対に使わない。マイナーな内容も歓迎。
- 問題文は前半が難しく、後半で答えが絞れる形にする。年齢は出さず生年月日で問う。
- 今回は特に{GN[focus]}の問題を10問以上入れる。グループ・メンバーに偏りが出ないよう、全メンバーを均等に扱い、まだ出ていないメンバーや話題を優先する。
- 各問題に、問う内容のグループ g を付ける。["L"]=LOVE、["N"]=≠ME、["J"]=≒JOY、複数グループにまたがる内容はそれらを全て入れる(例 ["L","N","J"])。
- 各問題に難易度 d を付ける。1=初級(グループ名・結成・デビュー・人数・リーダー・愛称など有名な基本情報)、2=中級(出身地・メンバーカラー・センター曲・出演作など)、3=上級(元所属・特技・細かい日付・エピソードなどマイナーな情報)。初級・中級・上級をバランスよく含める。
- 答えは短い語句。答えが人名なら、alt にひらがな表記・愛称・名字のみ・名前のみを必ず含める。
- 問題文に答えそのものを含めない。
- 次の既出問題と重複しない: {json.dumps(old, ensure_ascii=False)}
出力はJSON配列のみ: [{{"q":"問題文","a":"正解","alt":["許容表記"],"d":2,"g":["L"]}}]

【知識ベース】
{kb}"""

req = urllib.request.Request(
    f"{BASE}/models/{MODEL}:generateContent",
    data=json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }).encode(),
    headers={"Content-Type": "application/json", "x-goog-api-key": KEY},
)
try:
    res = json.load(urllib.request.urlopen(req, timeout=120))
except urllib.error.HTTPError as e:
    sys.exit(f"生成に失敗 HTTP {e.code}: {e.read().decode()[:500]}")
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
    gs = [x for x in it.get("g", []) if x in GN] or [x for x, k in GN.items() if k in q] or ["L"]
    bank.append({"q": q, "a": a, "alt": alt, "d": d, "g": gs})
    seen.add(q)
    added += 1

json.dump(bank, open("questions.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print(f"added {added}, total {len(bank)}")
