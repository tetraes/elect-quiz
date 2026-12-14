"""Gemini API を呼ぶ共通部品（使えるモデルを自動で選ぶ）"""
import json, os, re, sys, time, urllib.error, urllib.request

KEY = os.environ["GEMINI_API_KEY"]
BASE = "https://generativelanguage.googleapis.com/v1beta"
_model = None


def model():
    global _model
    if _model:
        return _model
    env = os.environ.get("GEMINI_MODEL")
    if env:
        _model = env
        return _model
    req = urllib.request.Request(f"{BASE}/models?pageSize=200", headers={"x-goog-api-key": KEY})
    try:
        items = json.load(urllib.request.urlopen(req, timeout=60)).get("models", [])
    except urllib.error.HTTPError as e:
        sys.exit(f"モデル一覧を取れませんでした HTTP {e.code}: {e.read().decode()[:300]}")
    names = [m["name"].split("/")[-1] for m in items if "generateContent" in m.get("supportedGenerationMethods", [])]
    plain = [n for n in names if re.fullmatch(r"gemini-[\d.]+-flash", n)]
    plain.sort(key=lambda n: [int(x) for x in re.findall(r"\d+", n)], reverse=True)
    other = [n for n in names if "flash" in n and not re.search(r"image|tts|live|audio|thinking", n)]
    if plain:
        _model = plain[0]
    elif other:
        _model = sorted(other)[-1]
    else:
        sys.exit("使えるモデルが見つかりません: " + ", ".join(names[:20]))
    print("model:", _model)
    return _model


def ask_json(prompt, timeout=180):
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }).encode()
    for attempt in range(3):
        req = urllib.request.Request(
            f"{BASE}/models/{model()}:generateContent", data=body,
            headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
        try:
            res = json.load(urllib.request.urlopen(req, timeout=timeout))
            return json.loads(res["candidates"][0]["content"]["parts"][0]["text"])
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 503) and attempt < 2:
                time.sleep(30)
                continue
            sys.exit(f"生成に失敗 HTTP {e.code}: {e.read().decode()[:500]}")
