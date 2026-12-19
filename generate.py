import json, random, time
from collections import Counter

from gemini import ask_json

KEEP = 15  # 難易度ごとに、1回で追加する問題数
ASK = 18   # 重複などで減る分を見込んで、少し多めに作ってもらう
LEVELS = {
    1: "初級(グループ名・結成・デビュー・人数・リーダー・愛称など、ファンなら誰でも知っている基本情報)",
    2: "中級(出身地・メンバーカラー・センター曲・出演作・公演など、少し詳しいファン向けの情報)",
    3: "上級(元所属・特技・細かい日付・エピソードなど、マイナーで詳しい人だけが知る情報)",
}
GN = {"L": "=LOVE", "N": "≠ME", "J": "≒JOY"}

kb = open("knowledge.txt", encoding="utf-8").read()
try:
    auto = [l.strip() for l in open("knowledge_auto.txt", encoding="utf-8") if l.strip() and not l.startswith("#")]
except FileNotFoundError:
    auto = []
bank = json.load(open("questions.json", encoding="utf-8"))
# 古くなった問題の訂正（corrections.json）を、毎回ここで適用する
try:
    for c in json.load(open("corrections.json", encoding="utf-8")):
        for b in list(bank):
            if c["q_contains"] in b["q"]:
                if c.get("delete"):
                    bank.remove(b)
                else:
                    b.update(c["update"])
except FileNotFoundError:
    pass
seen = {b["q"] for b in bank}
total_added = 0
errors = []


def make(level):
    """指定した難易度の問題をAIに作ってもらい、問題集に足す。足した数を返す"""
    global kb
    old = [b["q"] for b in bank][-40:]
    cnt = Counter()
    for b in bank:
        if b.get("d", 2) == level:
            for x in b.get("g", ["L"]):
                cnt[x] += 1
    focus = min(GN, key=lambda k: cnt[k])  # この難易度で問題が一番少ないグループを中心に作る
    print(f"level {level}: focus {GN[focus]}", dict(cnt))
    kbx = kb
    if auto:
        kbx += "\n【自動で集めた情報（出典つき・抜粋）】\n" + "\n".join(random.sample(auto, min(len(auto), 150)))
    prompt = f"""あなたは早押しクイズの作問者です。次の【知識ベース】に書かれている事実だけを使い、難易度「{LEVELS[level]}」の問題を日本語で{ASK}問作ってください。
- 知識ベースに無い事実は絶対に使わない。
- 問題文は前半が難しく、後半で答えが絞れる形にする。年齢は出さず生年月日で問う。
- 今回は特に{GN[focus]}の問題を8問以上入れる。グループ・メンバーに偏りが出ないよう、全メンバーを均等に扱い、まだ出ていないメンバーや話題を優先する。
- 各問題に、問う内容のグループ g を付ける。["L"]=LOVE、["N"]=≠ME、["J"]=≒JOY、複数グループにまたがる内容はそれらを全て入れる(例 ["L","N","J"])。
- 答えは短い語句。答えが人名なら、alt にひらがな表記・愛称・名字のみ・名前のみを必ず含める。
- 問題文に答えそのものを含めない。
- メンバー人数・メンバー構成・「現在」「最新」など、時間で変わる情報は問わない。ニュースを問うときは、問題文に「2026年12月時点」のように日付を入れる。
- メンバー構成や人数が変わると正解が変わる問い（最年少・最年長・最長身・最小柄・人数・リーダー・現在の〜）は、知識ベースに「現在」と確かに書いてあるときだけ作る。作るときは問題文の冒頭に「2026年12月時点で、」と付ける。
- 出題パターンを散らす。毎回「愛称が〜の」のような同じ型にせず、出身地・生年月日・メンバーカラー・楽曲・センター・出演作・日付・数字・エピソードなど、聞き方と話題をばらばらにする。
- 次の既出問題と重複しない: {json.dumps(old, ensure_ascii=False)}
出力はJSON配列のみ: [{{"q":"問題文","a":"正解","alt":["許容表記"],"g":["L"]}}]

【知識ベース】
{kbx}"""
    items = ask_json(prompt)
    added = 0
    for it in (items if isinstance(items, list) else []):
        if added >= KEEP:
            break
        try:
            q, a, alt = it["q"].strip(), it["a"].strip(), [str(x) for x in it.get("alt", [])]
        except Exception:
            continue
        if not q or not a or q in seen or a in q or len(q) > 150:
            continue
        gs = [x for x in it.get("g", []) if x in GN] or [x for x, k in GN.items() if k in q] or ["L"]
        bank.append({"q": q, "a": a, "alt": alt, "d": level, "g": gs})
        seen.add(q)
        added += 1
    print(f"level {level}: added {added}")
    return added


for level in LEVELS:
    try:
        total_added += make(level)
        json.dump(bank, open("questions.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)  # 1つ成功するごとに保存
    except SystemExit as e:
        print("skip level", level, e)
        errors.append(f"level {level}: {e}")
    time.sleep(15)  # 無料枠の回数制限に引っかからないように間をあける

print(f"added {total_added}, total {len(bank)}")
if total_added == 0:
    msg = "1問も追加できませんでした: " + " / ".join(errors)
    print("::error::" + msg[:400])
    raise SystemExit(msg)
