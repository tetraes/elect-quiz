import json, random
from collections import Counter

from gemini import ask_json

COUNT = 15

kb = open("knowledge.txt", encoding="utf-8").read()
try:
    auto = [l.strip() for l in open("knowledge_auto.txt", encoding="utf-8") if l.strip() and not l.startswith("#")]
except FileNotFoundError:
    auto = []
if auto:
    kb += "\n【自動で集めた情報（出典つき・新しい順に偏らず抜粋）】\n" + "\n".join(random.sample(auto, min(len(auto), 150)))
bank = json.load(open("questions.json", encoding="utf-8"))
old = [b["q"] for b in bank][-40:]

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

items = ask_json(prompt)

seen = {b["q"] for b in bank}
added = 0
for it in (items if isinstance(items, list) else []):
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
