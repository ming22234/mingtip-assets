# -*- coding: utf-8 -*-
"""
GitHub Actions 24시간 클라우드 실행용 '밍팁 노트' 3050 여성 홈피드·검색 최적화 원고 생성기.
핵심 원칙 (네이버 고성과 블로그 벤치마크 반영):
1) AI 문학투·추상어 전면 금지 → 1줄 15~24자 생활 구어체 + 현실 숫자/사례 의무화
2) 완독률 최적화 분량 (1,500~2,300자)
3) 이미지 중복 재사용 0% → 매 글마다 내용과 100% 일치하는 고유 이미지 4장 신규 생성
   (고대비 홈피드 썸네일 / 핵심 요약 Q&A 카드 / 본문 구조화 인포그래픽 / 저장용 한 줄 카드)
4) 고클릭 제목 공식 ([현실 숫자·따옴표] + [4050 검색 키워드] + [명확한 결론])
5) 7대 3050 생활 분야 & 6가지 글 구조 아키타입 & 5가지 존댓말 결 순환
"""
import argparse
import base64
import datetime
import glob
import html as html_lib
import json
import mimetypes
import os
import random
import re
import subprocess
import time
import urllib.request
import uuid

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TOPICS_PATH = os.path.join(REPO_ROOT, "data", "essay_topics.json")
STATE_PATH = os.path.join(REPO_ROOT, "data", "asset_rotation.json")
LIB_THUMBS_DIR = os.path.join(REPO_ROOT, "library", "thumbs")
REPO_SLUG = "ming22234/mingtip-assets"
BRANCH = "main"

TEXT_MODELS = [
    "gemini-3-flash-preview",
    "gemini-3.1-flash-lite-preview",
    "gemini-3.1-pro-preview",
]

VOICES = [
    {
        "id": "warm_mom",
        "label": "생활 밀착 수다체(해요)",
        "guide": "옆집 40대 친구와 현실 수다 떨듯 쉽고 솔직한 존댓말(`~해요`, `~더라고요`, `~잖아요`)로 쓰세요. 어려운 한자어·문학 표현 절대 금지.",
    },
    {
        "id": "sharp_coach",
        "label": "단호한 현실 코치체(하세요)",
        "guide": "돌려 말하지 않고 팩트와 숫자부터 짚어주는 명쾌한 존댓말(`~하세요`, `~입니다`, `~마세요`)로 쓰세요. 짧은 문장으로 툭툭 끊어치세요.",
    },
    {
        "id": "diary_real",
        "label": "솔직한 경험 기록체(했어요)",
        "guide": "직접 겪은 현실 일화(예: 카드 명세서 확인, 주말 청소, 가족과의 대화)로 시작해 조곤조곤 풀어내는 존댓말(`~했어요`, `~였거든요`)로 쓰세요.",
    },
    {
        "id": "clean_guide",
        "label": "깔끔한 실전 정리체(습니다)",
        "guide": "군더더기 없이 핵심 기준과 실천법만 담백하게 정리하는 존댓말(`~습니다`, `~합니다`)로 쓰세요. 반말(`~다`, `~한다`)과 이모티콘은 절대 쓰지 마세요.",
    },
]

THUMB_STYLES = ["high_contrast_dark", "bold_yellow_hook", "clean_poster_bold", "bottom_magazine_card", "split_editorial"]
BODY_THEMES = [
    {"name": "warm_terracotta", "accent": "#9a3412", "text": "#1c1917", "muted": "#57534e", "box_bg": "#faf6f0", "box_border": "#e7ddd0", "body_size": 16, "line_height": 1.9, "h3_size": 20, "h3_style": "left_bar"},
    {"name": "sage_clean", "accent": "#365314", "text": "#1f2937", "muted": "#4b5563", "box_bg": "#f4f7f0", "box_border": "#d9e3cc", "body_size": 15.5, "line_height": 1.9, "h3_size": 19, "h3_style": "top_rule"},
    {"name": "navy_pro", "accent": "#1e3a5f", "text": "#0f172a", "muted": "#475569", "box_bg": "#f1f5f9", "box_border": "#cbd5e1", "body_size": 16, "line_height": 1.85, "h3_size": 20, "h3_style": "soft_bar"},
    {"name": "burgundy_crisp", "accent": "#881337", "text": "#1c1917", "muted": "#57534e", "box_bg": "#fdf2f4", "box_border": "#f0d4da", "body_size": 16, "line_height": 1.95, "h3_size": 19, "h3_style": "top_rule"},
    {"name": "charcoal_minimal", "accent": "#18181b", "text": "#27272a", "muted": "#52525b", "box_bg": "#f4f4f5", "box_border": "#d4d4d8", "body_size": 15.5, "line_height": 1.9, "h3_size": 20, "h3_style": "minimal"},
]
POSTER_PALETTES = [
    ("#14213D", "#FFFFFF", "#FDE047", "#334770"),  # Deep Navy + Bright Yellow
    ("#1E352F", "#F8FAFC", "#FCD34D", "#3B5C53"),  # Deep Forest + Warm Gold
    ("#1F1D1B", "#FFFFFF", "#FB923C", "#44403C"),  # Rich Charcoal + Orange
    ("#3B1D2A", "#FFFFFF", "#FDE68A", "#633549"),  # Deep Plum + Cream Gold
    ("#F7F3EC", "#1C1917", "#9A3412", "#D6CBB8"),  # Warm Paper + Terracotta
]


def find_fonts():
    gb = next((p for p in [
        "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
        "/usr/share/fonts/truetype/nanum/NanumBarunGothicBold.ttf",
        r"C:\Windows\Fonts\NanumGothicBold.ttf",
        r"C:\Windows\Fonts\malgunbd.ttf",
    ] if os.path.isfile(p)), None)
    gr = next((p for p in [
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        "/usr/share/fonts/truetype/nanum/NanumBarunGothic.ttf",
        r"C:\Windows\Fonts\NanumGothic.ttf",
        r"C:\Windows\Fonts\malgun.ttf",
    ] if os.path.isfile(p)), None)
    sb = next((p for p in [
        "/usr/share/fonts/truetype/nanum/NanumMyeongjoBold.ttf",
        r"C:\Windows\Fonts\batang.ttc",
        r"C:\Windows\Fonts\NanumGothicBold.ttf",
    ] if os.path.isfile(p)), gb)
    if not gb or not gr:
        raise RuntimeError("Korean TTF fonts not found")
    return gb, gr, sb


FONT_GOTHIC_BOLD, FONT_GOTHIC_REG, FONT_SERIF_BOLD = find_fonts()


def strip_tags(text):
    return re.sub(r"<[^>]+>", "", str(text or "")).replace("**", "").strip()


def kst_today_str():
    kst = datetime.timezone(datetime.timedelta(hours=9))
    return datetime.datetime.now(kst).strftime("%Y-%m-%d")


def http_json(url, payload, timeout=180):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def gemini_generate_json(api_key, prompt, temperature=0.88):
    last_err = None
    for model in TEXT_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"},
        }
        for attempt in range(3):
            try:
                res = http_json(url, payload, timeout=180)
                parts = res["candidates"][0]["content"]["parts"]
                text = "".join(p.get("text", "") for p in parts).strip()
                if text.startswith("```"):
                    text = re.sub(r"^```(?:json)?\s*", "", text)
                    text = re.sub(r"\s*```$", "", text)
                return json.loads(text)
            except Exception as e:
                last_err = e
                print(f"[WARN] Text model {model} (try {attempt+1}/3) failed: {e}", flush=True)
                time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"All Gemini text models failed: {last_err}")


def slugify(text):
    s = re.sub(r"[^0-9A-Za-z가-힣\s-]", "", strip_tags(text)).strip()
    s = re.sub(r"\s+", "-", s)
    return s[:36].strip("-") or "essay"


def load_topics():
    with open(TOPICS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_topics(topics):
    with open(TOPICS_PATH, "w", encoding="utf-8") as f:
        json.dump(topics, f, ensure_ascii=False, indent=2)


def replenish_topics_if_needed(api_key, topics, needed):
    unused = [t for t in topics if not t.get("used")]
    if len(unused) >= needed:
        return topics

    used_titles = [t["topic"] for t in topics]
    prompt = f"""
네이버 블로그 30~50대 여성 독자가 모바일 홈피드나 검색에서 바로 클릭할 '현실 밀착형' 주제 14개를 새로 제안해주세요.

이미 사용한 주제(중복 금지):
{json.dumps(used_titles[-30:], ensure_ascii=False)}

중요: 추상적·시적인 제목 금지! 구체적인 현실 숫자(금액, 시간, 개수)나 실제 생활 키워드(가계부, 식비, 냉장고, 갱년기, 수면, 학원비, 시댁, 거절, 당근 등)가 들어가야 합니다.
아래 7대 분야를 각 2개씩 배정하세요:
1. 4050 돈·소비 습관 (category: "돈·지원금")
2. 4050 건강·수면·활력 (category: "건강·접종")
3. 살림·집 정리·공간 (category: "살림·생활")
4. 품격·패션·인상관리 (category: "살림·생활")
5. 부부·자녀·가족 소통 (category: "관계·대화")
6. 자존감·혼자만의 시간 (category: "관계·대화")
7. 명강연·책 인사이트 (category: "관계·대화")

archetype은 6가지 중 골고루 배정: `story_essay`, `self_checklist`, `qa_counseling`, `versus_compare`, `daily_routine`, `insight_column`

출력 JSON 배열:
[{{"id": "auto-01", "pillar": "분야", "category": "카테고리", "archetype": "아키타입", "figure": "", "topic": "주제", "angle": "구체적 현실 전개"}}]
"""
    new_items = gemini_generate_json(api_key, prompt, temperature=0.92)
    stamp = datetime.datetime.now().strftime("%m%d%H%M")
    for idx, item in enumerate(new_items, 1):
        if item.get("topic") and item["topic"] not in used_titles:
            topics.append({
                "id": f"auto-{stamp}-{idx:02d}",
                "pillar": item.get("pillar", "살림·집 정리·공간"),
                "category": item.get("category", "살림·생활"),
                "archetype": item.get("archetype", "story_essay"),
                "figure": item.get("figure", ""),
                "topic": item["topic"],
                "angle": item.get("angle", ""),
                "used": False,
            })
    save_topics(topics)
    return topics


def pick_topics(api_key, count):
    topics = load_topics()
    topics = replenish_topics_if_needed(api_key, topics, count)
    unused = [t for t in topics if not t.get("used")]

    recent_used = [t for t in topics if t.get("used")][-2:]
    recent_pillars = {t.get("pillar", "") for t in recent_used}

    selected = []
    used_pillars = set(recent_pillars)
    used_archetypes = set()

    for item in unused:
        if len(selected) >= count:
            break
        if item.get("pillar") not in used_pillars and item.get("archetype") not in used_archetypes:
            selected.append(item)
            used_pillars.add(item.get("pillar"))
            used_archetypes.add(item.get("archetype"))
    for item in unused:
        if len(selected) >= count:
            break
        if item not in selected and item.get("pillar") not in {s.get("pillar") for s in selected}:
            selected.append(item)
    for item in unused:
        if len(selected) >= count:
            break
        if item not in selected:
            selected.append(item)

    recent_titles = [t["topic"] for t in topics if t.get("used")][-4:]
    return topics, selected, recent_titles


def load_rotation():
    if os.path.isfile(STATE_PATH):
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            for k in ("thumb_idx", "thumb_style_idx", "theme_idx", "poster_idx", "voice_idx"):
                data.setdefault(k, 0)
            return data
    return {"thumb_idx": 0, "thumb_style_idx": 0, "theme_idx": 0, "poster_idx": 0, "voice_idx": 0}


def save_rotation(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def pick_varied_combo(rot, topic_item):
    thumbs = sorted(glob.glob(os.path.join(LIB_THUMBS_DIR, "*.jpg")))
    archetype = topic_item.get("archetype", "story_essay")
    voice = VOICES[rot["voice_idx"] % len(VOICES)]
    t_style = THUMB_STYLES[rot["thumb_style_idx"] % len(THUMB_STYLES)]
    theme = BODY_THEMES[rot["theme_idx"] % len(BODY_THEMES)]
    poster_palette = POSTER_PALETTES[rot["poster_idx"] % len(POSTER_PALETTES)]
    t_path = thumbs[rot["thumb_idx"] % len(thumbs)]

    rot["voice_idx"] = (rot["voice_idx"] + 1) % len(VOICES)
    rot["thumb_style_idx"] = (rot["thumb_style_idx"] + 1) % len(THUMB_STYLES)
    rot["theme_idx"] = (rot["theme_idx"] + 1) % len(BODY_THEMES)
    rot["poster_idx"] = (rot["poster_idx"] + 1) % len(POSTER_PALETTES)
    rot["thumb_idx"] = (rot["thumb_idx"] + 1) % len(thumbs)

    return {
        "archetype": archetype,
        "voice": voice,
        "thumb_style": t_style,
        "theme": theme,
        "poster_palette": poster_palette,
        "thumb_bg": t_path,
    }


def generate_post_content(api_key, topic_item, combo, recent_titles):
    arch = combo["archetype"]
    voice = combo["voice"]
    figure = topic_item.get("figure", "").strip()

    archetype_specs = {
        "story_essay": "1인칭 현실 경험담(1,500~2,000자). 번호·표·체크리스트 없이 `paragraph`와 자연스러운 `subheading` 2~3개로만 구성.",
        "self_checklist": "자가진단 체크리스트형(1,600~2,200자). 현실 도입 → `checklist` 블록(5~6개 찔리는 항목 + 해석 1줄) → 핵심 2~3개만 현실 해법 풀이.",
        "qa_counseling": "현실 고민 Q&A 상담형(1,700~2,200자). 짧은 도입 → 실제 4050이 가장 많이 겪는 고민 3개를 `qa_pair` 블록으로 현실 답변.",
        "versus_compare": "VS 비교·반전형(1,600~2,200자). 통념 깨는 도입 → `table` 블록(3~4개 행) → 가장 의외인 포인트 2~3개만 짧고 명쾌하게 해설.",
        "daily_routine": "시간대별 하루 루틴형(1,600~2,100자). 공감 도입 → `routine_step` 블록 3개(아침/낮/저녁 등) + 바로 시작할 1가지 팁.",
        "insight_column": "명강연·연구 인사이트형(1,700~2,300자). 흥미로운 현실 질문으로 시작 → 핵심 메시지 `callout` 1개 → 일상 적용법 2~3개.",
    }

    figure_note = f"- 핵심 인물/출처: **{figure}** (널리 알려진 핵심 메시지 위주, 가짜 날짜·허구 인터뷰 금지)\n" if figure else ""

    prompt = f"""
당신은 조회수가 잘 나오는 40대 한국인 생활·공감 네이버 블로거입니다.
실제 30~50대 여성이 모바일로 1분 만에 끝까지 읽고 공감·저장하는 글을 작성하세요.

[오늘의 주제]
- 분야: {topic_item['pillar']}
- 주제: {topic_item['topic']}
- 전개 방향: {topic_item['angle']}
{figure_note}
[최근 발행 글 — 비슷한 도입·조언 반복 금지]
{json.dumps(recent_titles, ensure_ascii=False)}

[오늘의 말투 — {voice['label']}]
- {voice['guide']}
- **반말(`~다`, `~한다`) 금지. 반드시 존댓말로 일관되게 쓰세요.**

[글 구조 및 분량]
- {archetype_specs[arch]}
- **분량은 공백 포함 1,500~2,200자** (절대 2,500자 넘기지 마세요! 모바일 완독률이 핵심입니다.)
- **모바일 1줄 1호흡**: 각 `paragraph`의 `lines`는 **한 줄당 14~24자 내외의 짧은 문장 2~3줄**로 끊어 쓰세요.

[AI 티 완전 제거 — 절대 금지 표현]
- 아래 같은 AI 문학투·추상어는 **절대 쓰지 마세요**:
  `인생의 정오`, `오후의 볕`, `햇살이 길게 늘어지는`, `차 한 잔의 여유`, `온전히 나만의 시간`, `오롯이`, `고귀한 갑옷`, `무방비한 노출`, `경제적 존엄성`, `무거운 에너지`, `독보적인 품격`, `각자의 궤도`, `풍요롭게 만들어`, `유물`
- 첫 3줄에 날씨/햇살 묘사 금지! 바로 **구체적인 현실 장면·숫자·생활 단어**(예: 카드 명세서, 학원비, 식비 10만 원, 냉장고 소스, 종량제 봉투, 당근마켓, 단톡방, 5분 루틴, 40대 평균 등)로 시작하세요.
- "안녕하세요, 밍팁입니다 :)", "댓글로 알려주세요", "공감과 이웃추가 부탁드립니다" 금지.

[제목 및 이미지 텍스트 규칙 — 매우 중요]
1. `titles` 3개: 시적·추상적 제목 금지! 반드시 **`[현실 따옴표 또는 구체적 숫자] + [40대/50대 검색 키워드] + [명확한 결론]`**으로 작성하세요.
   (좋은 예: `"월 600 버는데 왜 늘 빠듯할까" 40대 집 돈 새는 곳 3곳`, `미니멀라이프 요요 막는 법, 버리기 말고 '이 기준'만 지키세요`)
2. **HTML 태그 금지 영역**: `titles`, `thumb_lines`, `tldr_card`, `visual_card`, `highlight_quote`, `subheading`, `callout`, `table`, `qa_pair.question`, `routine_step.title`에는 `<strong>` 같은 HTML 태그를 절대 넣지 마세요! (`<strong>`은 오직 `paragraph` 본문 문단에서만 가끔 사용)
3. `tldr_card`: 글 상단에 들어갈 핵심 요약 Q&A 그래픽 카드용 (`q`: 28자 이내 핵심 질문, `a`: 55자 이내 명쾌한 한 줄 답).
4. `visual_card`: 본문 중간에 들어갈 고유 인포그래픽 카드용 (`title`: 18자 이내, `rows`: 정확히 3~4개 항목 — 각 항목 `left` 10자 이내, `right` 26자 이내).
5. `highlight_quote`: 글 마지막에 저장하고 싶은 현실 한 줄/실천 문장 (32자 이내).

반드시 아래 JSON 스키마로만 응답하세요:
{{
  "titles": ["고클릭 제목 1", "고클릭 제목 2", "고클릭 제목 3"],
  "thumb_lines": ["따옴표/숫자 훅 (12자 이내)", "핵심 상황 (15자 이내)", "결론 (14자 이내)"],
  "tldr_card": {{
    "q": "핵심 질문 (28자 이내)",
    "a": "핵심 요약 답변 (55자 이내)"
  }},
  "visual_card": {{
    "title": "한눈에 보는 핵심 정리 (18자 이내)",
    "rows": [
      {{"left": "항목1", "right": "구체적 핵심 내용 1 (26자 이내)"}},
      {{"left": "항목2", "right": "구체적 핵심 내용 2 (26자 이내)"}},
      {{"left": "항목3", "right": "구체적 핵심 내용 3 (26자 이내)"}}
    ]
  }},
  "highlight_quote": "저장하고 싶은 현실 한 줄 (32자 이내)",
  "blocks": [
    {{"type": "paragraph", "lines": ["짧은 1줄", "짧은 2줄"], "muted": false}},
    {{"type": "subheading", "text": "소제목"}},
    {{"type": "callout", "label": "핵심 기준", "text": "강조 문장"}},
    {{"type": "checklist", "title": "자가진단 체크리스트", "items": ["항목1", "항목2"], "footer": "3개 이상 해당되면~"}},
    {{"type": "table", "headers": ["항목", "흔한 실수", "바꾸는 한 끗"], "rows": [["행1-1", "행1-2", "행1-3"]]}},
    {{"type": "qa_pair", "question": "Q. 실제 고민 질문", "paragraphs": [["짧은 답변 1줄", "짧은 답변 2줄"]]}},
    {{"type": "routine_step", "time_badge": "아침 5분", "title": "루틴 제목", "paragraphs": [["짧은 설명 1줄", "짧은 설명 2줄"]]}}
  ],
  "hashtags": ["#40대검색태그1", "#태그2", "#태그3", "#태그4", "#태그5", "#태그6", "#태그7", "#태그8"]
}}
"""
    return gemini_generate_json(api_key, prompt, temperature=0.88)


def fit_font(draw, text, font_path, start_size, max_width, min_size=20):
    size = start_size
    while size >= min_size:
        font = ImageFont.truetype(font_path, size)
        bbox = draw.textbbox((0, 0), text, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            return font
        size -= 2
    return ImageFont.truetype(font_path, min_size)


def wrap_korean(draw, text, font, max_width):
    words = text.split(" ")
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def load_unique_bg(bg_path, seed_str):
    """Apply subtle unique crop & brightness/color shift so every thumbnail has a unique hash."""
    rng = random.Random(seed_str)
    im = Image.open(bg_path).convert("RGB")
    w, h = im.size
    dx = rng.randint(0, max(1, int(w * 0.08)))
    dy = rng.randint(0, max(1, int(h * 0.08)))
    crop_w = int(w * 0.92)
    crop_h = int(h * 0.92)
    im = im.crop((dx, dy, dx + crop_w, dy + crop_h)).resize((900, 900), Image.LANCZOS)
    im = ImageEnhance.Brightness(im).enhance(rng.uniform(0.95, 1.05))
    im = ImageEnhance.Color(im).enhance(rng.uniform(0.92, 1.08))
    return im


def build_thumbnail_image(combo, thumb_lines, seed_str, out_path):
    style = combo["thumb_style"]
    lines = [strip_tags(l) for l in (thumb_lines + ["", "", ""])[:3]]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    bg_hex, fg_hex, acc_hex, line_hex = combo["poster_palette"]

    if style == "high_contrast_dark":
        im = load_unique_bg(combo["thumb_bg"], seed_str)
        overlay = Image.new("RGBA", (900, 900), (15, 18, 24, 155))
        im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(im)
        f1 = fit_font(draw, lines[0], FONT_GOTHIC_BOLD, 56, 780, 34)
        f2 = fit_font(draw, lines[1], FONT_GOTHIC_BOLD, 54, 780, 32)
        f3 = fit_font(draw, lines[2], FONT_GOTHIC_BOLD, 56, 780, 34)
        draw.text((450, 310), lines[0], font=f1, fill="#FDE047", anchor="mm")
        draw.line([(360, 378), (540, 378)], fill="#FDE047", width=4)
        draw.text((450, 456), lines[1], font=f2, fill="#FFFFFF", anchor="mm")
        draw.text((450, 540), lines[2], font=f3, fill="#FFFFFF", anchor="mm")

    elif style == "bold_yellow_hook":
        im = load_unique_bg(combo["thumb_bg"], seed_str)
        overlay = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        for y in range(420, 900):
            alpha = int(225 * ((y - 420) / 480.0))
            odraw.line([(0, y), (900, y)], fill=(18, 16, 15, alpha))
        im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(im)
        f1 = fit_font(draw, lines[0], FONT_GOTHIC_BOLD, 50, 800, 32)
        f2 = fit_font(draw, lines[1], FONT_GOTHIC_BOLD, 52, 800, 32)
        f3 = fit_font(draw, lines[2], FONT_GOTHIC_BOLD, 52, 800, 32)
        draw.text((64, 590), lines[0], font=f1, fill="#FDE047")
        draw.text((64, 670), lines[1], font=f2, fill="#FFFFFF")
        draw.text((64, 750), lines[2], font=f3, fill="#FFFFFF")

    elif style == "clean_poster_bold":
        im = Image.new("RGB", (900, 900), bg_hex)
        draw = ImageDraw.Draw(im)
        draw.rectangle([44, 44, 856, 856], outline=line_hex, width=3)
        f1 = fit_font(draw, lines[0], FONT_GOTHIC_BOLD, 56, 740, 34)
        f2 = fit_font(draw, lines[1], FONT_GOTHIC_BOLD, 54, 740, 32)
        f3 = fit_font(draw, lines[2], FONT_GOTHIC_BOLD, 56, 740, 34)
        draw.text((450, 290), lines[0], font=f1, fill=acc_hex, anchor="mm")
        draw.line([(360, 372), (540, 372)], fill=line_hex, width=4)
        draw.text((450, 464), lines[1], font=f2, fill=fg_hex, anchor="mm")
        draw.text((450, 556), lines[2], font=f3, fill=fg_hex, anchor="mm")

    elif style == "bottom_magazine_card":
        im = load_unique_bg(combo["thumb_bg"], seed_str)
        overlay = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        odraw.rounded_rectangle([40, 545, 860, 860], radius=20, fill=(255, 255, 255, 242), outline=(220, 215, 208, 255), width=2)
        im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(im)
        f1 = fit_font(draw, lines[0], FONT_GOTHIC_BOLD, 46, 740, 30)
        f2 = fit_font(draw, lines[1], FONT_GOTHIC_BOLD, 46, 740, 30)
        f3 = fit_font(draw, lines[2], FONT_GOTHIC_BOLD, 46, 740, 30)
        draw.text((82, 594), lines[0], font=f1, fill=combo["theme"]["accent"])
        draw.text((82, 668), lines[1], font=f2, fill="#111827")
        draw.text((82, 744), lines[2], font=f3, fill="#111827")

    else:  # split_editorial
        im = Image.new("RGB", (900, 900), bg_hex)
        right = load_unique_bg(combo["thumb_bg"], seed_str)
        im.paste(right.crop((210, 0, 690, 900)), (420, 0))
        draw = ImageDraw.Draw(im)
        f1 = fit_font(draw, lines[0], FONT_GOTHIC_BOLD, 40, 344, 24)
        f2 = fit_font(draw, lines[1], FONT_GOTHIC_BOLD, 40, 344, 24)
        f3 = fit_font(draw, lines[2], FONT_GOTHIC_BOLD, 42, 344, 24)
        draw.line([(42, 235), (132, 235)], fill=acc_hex, width=5)
        draw.text((42, 285), lines[0], font=f1, fill=acc_hex)
        draw.text((42, 375), lines[1], font=f2, fill=fg_hex)
        draw.text((42, 460), lines[2], font=f3, fill=fg_hex)

    im.save(out_path, quality=90, optimize=True)
    return out_path


def build_tldr_card_image(tldr, theme, out_path):
    """Unique top Q&A summary graphic card (modeled on high-retention Naver blogs)."""
    q = strip_tags(tldr.get("q", ""))
    a = strip_tags(tldr.get("a", ""))
    W, H = 900, 440
    im = Image.new("RGB", (W, H), "#FFFFFF")
    draw = ImageDraw.Draw(im)
    draw.rounded_rectangle([20, 20, W - 20, H - 20], radius=20, fill=theme["box_bg"], outline=theme["box_border"], width=2)
    draw.rounded_rectangle([54, 52, 244, 94], radius=21, fill=theme["accent"])
    f_badge = ImageFont.truetype(FONT_GOTHIC_BOLD, 21)
    draw.text((149, 73), "핵심 10초 요약", font=f_badge, fill="#FFFFFF", anchor="mm")

    fq = fit_font(draw, f"Q. {q}", FONT_GOTHIC_BOLD, 29, 790, 21)
    draw.text((54, 124), f"Q. {q}", font=fq, fill=theme["text"])
    draw.line([(54, 182), (W - 54, 182)], fill=theme["box_border"], width=2)

    fa = ImageFont.truetype(FONT_GOTHIC_BOLD, 26)
    wrapped = wrap_korean(draw, f"A. {a}", fa, 790)[:3]
    for idx, line in enumerate(wrapped):
        draw.text((54, 214 + idx * 48), line, font=fa, fill=theme["accent"] if idx == 0 else theme["text"])

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    im.save(out_path, optimize=True)
    return out_path


def build_visual_infographic_image(vcard, theme, out_path):
    """Unique per-post structured infographic card matching the post's exact content."""
    title = strip_tags(vcard.get("title", "핵심 포인트 정리"))
    rows = (vcard.get("rows") or [])[:4]
    if not rows:
        return None
    W = 900
    row_h = 122
    gap = 18
    H = 210 + len(rows) * (row_h + gap) + 56

    im = Image.new("RGB", (W, H), theme["box_bg"])
    draw = ImageDraw.Draw(im)
    draw.rounded_rectangle([24, 24, W - 24, H - 24], radius=22, fill="#FFFFFF", outline=theme["box_border"], width=2)

    ft = fit_font(draw, title, FONT_GOTHIC_BOLD, 34, 780, 24)
    draw.text((60, 74), title, font=ft, fill=theme["text"])
    draw.line([(60, 138), (W - 60, 138)], fill=theme["accent"], width=3)

    y = 172
    f_num = ImageFont.truetype(FONT_GOTHIC_BOLD, 21)
    for idx, row in enumerate(rows, 1):
        left = strip_tags(row.get("left", f"포인트 {idx}"))
        right = strip_tags(row.get("right", ""))
        draw.rounded_rectangle([60, y, W - 60, y + row_h], radius=14, fill=theme["box_bg"], outline=theme["box_border"], width=1)
        draw.rounded_rectangle([82, y + 20, 128, y + 52], radius=8, fill=theme["accent"])
        draw.text((105, y + 36), f"0{idx}", font=f_num, fill="#FFFFFF", anchor="mm")
        fl = fit_font(draw, left, FONT_GOTHIC_BOLD, 24, 670, 18)
        fr = fit_font(draw, right, FONT_GOTHIC_REG, 23, 730, 18)
        draw.text((144, y + 23), left, font=fl, fill=theme["accent"])
        draw.text((82, y + 70), right, font=fr, fill=theme["text"])
        y += row_h + gap

    f_foot = ImageFont.truetype(FONT_GOTHIC_REG, 18)
    draw.text((W // 2, H - 46), "밍팁 노트", font=f_foot, fill=theme["muted"], anchor="mm")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    im.save(out_path, optimize=True)
    return out_path


def build_takeaway_card_image(quote_text, combo, out_path):
    quote_text = strip_tags(quote_text)
    bg_hex, fg_hex, acc_hex, line_hex = combo["poster_palette"]
    W, H = 900, 480
    im = Image.new("RGB", (W, H), bg_hex)
    draw = ImageDraw.Draw(im)
    draw.rounded_rectangle([30, 30, W - 30, H - 30], radius=18, outline=line_hex, width=2)
    f_mark = ImageFont.truetype(FONT_SERIF_BOLD, 66)
    draw.text((W // 2, 102), "“", font=f_mark, fill=acc_hex, anchor="mm")
    f_body = ImageFont.truetype(FONT_GOTHIC_BOLD, 34)
    wrapped = wrap_korean(draw, quote_text, f_body, 740)
    if len(wrapped) > 3:
        f_body = ImageFont.truetype(FONT_GOTHIC_BOLD, 28)
        wrapped = wrap_korean(draw, quote_text, f_body, 740)[:4]
    total_h = len(wrapped) * 50
    start_y = (H // 2) - (total_h // 2) + 20
    for idx, line in enumerate(wrapped):
        draw.text((W // 2, start_y + idx * 50), line, font=f_body, fill=fg_hex, anchor="mm")
    f_foot = ImageFont.truetype(FONT_GOTHIC_REG, 18)
    draw.text((W // 2, H - 56), "밍팁 노트", font=f_foot, fill=acc_hex, anchor="mm")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    im.save(out_path, optimize=True)
    return out_path


def to_data_uri(path):
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else "image/png"
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def sanitize_inline(text):
    text = str(text).replace("**", "")
    parts = re.split(r"(<strong>.*?</strong>)", text)
    out = []
    for part in parts:
        if part.startswith("<strong>") and part.endswith("</strong>"):
            out.append(f"<strong>{html_lib.escape(part[8:-9])}</strong>")
        else:
            out.append(html_lib.escape(part))
    return "".join(out)


def render_para_lines(lines, theme, muted=False):
    color = theme["muted"] if muted else theme["text"]
    body = "<br>".join(sanitize_inline(line) for line in lines if str(line).strip())
    if not body:
        return ""
    return f'<p style="font-size:{theme["body_size"]}px; line-height:{theme["line_height"]}; color:{color}; margin:0;">{body}</p>\n<p><br></p>'


def render_h3(title, theme):
    hs = theme["h3_style"]
    acc = theme["accent"]
    sz = theme["h3_size"]
    esc = html_lib.escape(strip_tags(title))
    if hs == "left_bar":
        st = f"font-size:{sz}px; font-weight:bold; color:{theme['text']}; border-left:5px solid {acc}; padding-left:12px; margin:0; line-height:1.5;"
        return f'<p><br></p>\n<h3 style="{st}">{esc}</h3>\n<p><br></p>'
    elif hs == "top_rule":
        st = f"font-size:{sz}px; font-weight:bold; color:{acc}; margin:0; line-height:1.5;"
        return f'<p><br></p>\n<hr style="border:none; border-top:1px solid {theme["box_border"]}; margin:0 0 14px 0;">\n<h3 style="{st}">{esc}</h3>\n<p><br></p>'
    elif hs == "soft_bar":
        st = f"font-size:{sz}px; font-weight:bold; color:{acc}; background:{theme['box_bg']}; padding:10px 14px; border-radius:6px; margin:0; line-height:1.5;"
        return f'<p><br></p>\n<h3 style="{st}">{esc}</h3>\n<p><br></p>'
    else:
        st = f"font-size:{sz}px; font-weight:bold; color:{theme['text']}; margin:0; line-height:1.5;"
        return f'<p><br></p>\n<h3 style="{st}">{esc}</h3>\n<p><br></p>'


def render_callout(label, text, theme):
    clean_label = strip_tags(label)
    clean_text = strip_tags(text)
    label_html = f'<span style="font-size:13px; color:{theme["accent"]}; font-weight:bold;">{html_lib.escape(clean_label)}</span><br>' if clean_label else ""
    return (
        '<table style="width:100%; border-collapse:collapse; margin:0;"><tbody><tr>'
        f'<td style="background:{theme["box_bg"]}; border:1px solid {theme["box_border"]}; border-left:4px solid {theme["accent"]}; padding:15px 18px; line-height:1.7;">'
        f'{label_html}<strong style="font-size:{theme["body_size"]+1}px; color:{theme["text"]};">{html_lib.escape(clean_text)}</strong>'
        '</td></tr></tbody></table>\n<p><br></p>'
    )


def render_checklist(block, theme):
    title = strip_tags(block.get("title", "자가진단 체크리스트"))
    items = block.get("items", [])
    footer = block.get("footer", "")
    rows_html = "".join(
        f'<div style="margin:0 0 10px 0; font-size:{theme["body_size"]}px; line-height:1.7; color:{theme["text"]};">☐ &nbsp;{sanitize_inline(it)}</div>'
        for it in items
    )
    foot_html = f'<div style="margin-top:12px; padding-top:10px; border-top:1px solid {theme["box_border"]}; font-size:14px; font-weight:bold; color:{theme["accent"]};">{sanitize_inline(footer)}</div>' if footer else ""
    return (
        '<table style="width:100%; border-collapse:collapse; margin:0;"><tbody><tr>'
        f'<td style="background:{theme["box_bg"]}; border:1px solid {theme["box_border"]}; padding:20px 22px;">'
        f'<div style="font-size:17px; font-weight:bold; color:{theme["accent"]}; margin-bottom:14px;">✔ {html_lib.escape(title)}</div>'
        f'{rows_html}{foot_html}'
        '</td></tr></tbody></table>\n<p><br></p>'
    )


def render_table(block, theme):
    headers = block.get("headers", ["항목", "흔한 실수", "바꾸는 한 끗"])
    rows = block.get("rows", [])
    if not rows:
        return ""
    h_cells = "".join(
        f'<th style="background:{theme["accent"] if i == 0 else theme["box_bg"]}; color:{"#fff" if i == 0 else theme["text"]}; padding:10px 12px; border:1px solid {theme["box_border"]}; text-align:left;">{html_lib.escape(strip_tags(h))}</th>'
        for i, h in enumerate(headers[:3])
    )
    body_rows = []
    for idx, r in enumerate(rows[:5], 1):
        if isinstance(r, dict):
            vals = [r.get("col1") or r.get("situation") or f"항목 {idx}", r.get("col2") or r.get("before") or "", r.get("col3") or r.get("after") or ""]
        else:
            vals = list(r) + ["", "", ""]
        body_rows.append(
            f'<tr>'
            f'<td style="padding:11px 12px; border:1px solid {theme["box_border"]}; font-weight:bold; color:{theme["text"]}; width:24%;">{html_lib.escape(strip_tags(vals[0]) or f"항목 {idx}")}</td>'
            f'<td style="padding:11px 12px; border:1px solid {theme["box_border"]}; color:{theme["muted"]}; width:36%;">{html_lib.escape(strip_tags(vals[1]))}</td>'
            f'<td style="padding:11px 12px; border:1px solid {theme["box_border"]}; font-weight:bold; color:{theme["accent"]}; width:40%;">{html_lib.escape(strip_tags(vals[2]))}</td>'
            f'</tr>'
        )
    return (
        '<table style="width:100%; border-collapse:collapse; margin:0; font-size:15px; line-height:1.65;">'
        f'<tbody><tr>{h_cells}</tr>{"".join(body_rows)}</tbody></table>\n<p><br></p>'
    )


def render_qa_pair(block, theme):
    q = strip_tags(block.get("question", ""))
    paras = block.get("paragraphs", [])
    out = [
        '<p><br></p>',
        '<table style="width:100%; border-collapse:collapse; margin:0;"><tbody><tr>'
        f'<td style="background:{theme["box_bg"]}; border-left:4px solid {theme["accent"]}; padding:13px 16px; font-size:{theme["body_size"]+1}px; font-weight:bold; color:{theme["accent"]}; line-height:1.6;">'
        f'{html_lib.escape(q)}'
        '</td></tr></tbody></table>',
        '<p><br></p>',
    ]
    for p_lines in paras:
        if isinstance(p_lines, str):
            p_lines = [p_lines]
        out.append(render_para_lines(p_lines, theme))
    return "\n".join(out)


def render_routine_step(block, theme):
    badge = strip_tags(block.get("time_badge", "루틴"))
    title = strip_tags(block.get("title", ""))
    paras = block.get("paragraphs", [])
    out = [
        '<p><br></p>',
        f'<hr style="border:none; border-top:1px solid {theme["box_border"]}; margin:0 0 14px 0;">',
        f'<p style="margin:0 0 6px 0;"><span style="background:{theme["accent"]}; color:#fff; padding:3px 10px; border-radius:4px; font-size:13px; font-weight:bold;">{html_lib.escape(badge)}</span></p>',
        f'<h3 style="font-size:{theme["h3_size"]}px; font-weight:bold; color:{theme["text"]}; margin:0; line-height:1.5;">{html_lib.escape(title)}</h3>',
        '<p><br></p>',
    ]
    for p_lines in paras:
        if isinstance(p_lines, str):
            p_lines = [p_lines]
        out.append(render_para_lines(p_lines, theme))
    return "\n".join(out)


def render_img(url, alt_text, width=640):
    return (
        f'<p style="text-align:center; margin:0;">'
        f'<img src="{url}" alt="{html_lib.escape(strip_tags(alt_text))}" style="max-width:100%; width:{width}px; height:auto; border-radius:12px; border:1px solid #ece4da;">'
        '</p>\n<p><br></p>'
    )


def build_post_html(date_str, slug, topic_item, post_data, combo, thumb_path, body_imgs, out_html_path):
    theme = combo["theme"]
    arch = combo["archetype"]
    voice = combo["voice"]
    category = topic_item.get("category", "관계·대화")
    d_thumb = to_data_uri(thumb_path)
    titles = [strip_tags(t) for t in post_data.get("titles", [topic_item["topic"]])]
    main_title = titles[0]

    raw_blocks = post_data.get("blocks", [])
    total_b = max(1, len(raw_blocks))
    img_positions = {}
    if len(body_imgs) >= 1:
        img_positions[min(1, total_b - 1)] = body_imgs[0]  # Top 10-second Q&A summary card right after opening
    if len(body_imgs) >= 2:
        img_positions[max(2, total_b // 2)] = body_imgs[1]  # Mid structured infographic card
    if len(body_imgs) >= 3:
        img_positions[max(3, total_b - 2)] = body_imgs[2]  # Closing takeaway card

    rendered = []
    for idx, blk in enumerate(raw_blocks):
        btype = blk.get("type", "paragraph")
        if btype == "paragraph":
            rendered.append(render_para_lines(blk.get("lines", []), theme, muted=blk.get("muted", False)))
        elif btype == "subheading":
            rendered.append(render_h3(blk.get("text", ""), theme))
        elif btype == "callout":
            rendered.append(render_callout(blk.get("label", ""), blk.get("text", ""), theme))
        elif btype == "checklist":
            rendered.append(render_checklist(blk, theme))
        elif btype == "table":
            rendered.append(render_table(blk, theme))
        elif btype == "qa_pair":
            rendered.append(render_qa_pair(blk, theme))
        elif btype == "routine_step":
            rendered.append(render_routine_step(blk, theme))

        if idx in img_positions:
            _, label, _, rurl = img_positions[idx]
            rendered.append(render_img(rurl, f"{main_title} {label}"))

    tags = " ".join(strip_tags(t) for t in post_data.get("hashtags", []))
    rendered.append(f'<p style="font-size:14px; color:{theme["muted"]}; line-height:1.8; margin:0;">{html_lib.escape(tags)}</p>')

    body_html = "\n".join(x for x in rendered if x)
    titles_li = "\n".join(f"      <li><b>{html_lib.escape(t)}</b></li>" for t in titles[:3])

    dl_buttons = [f'<a class="btn btn-dl" href="{d_thumb}" download="{slug}_01.jpg">💾 썸네일</a>']
    for i, (_, label, lp, _) in enumerate(body_imgs, 2):
        ext = os.path.splitext(lp)[1].lower()
        dl_buttons.append(f'<a class="btn btn-dl" href="{to_data_uri(lp)}" download="{slug}_{i:02d}{ext}">💾 {label}</a>')
    dl_buttons.append('<button class="btn btn-copy" onclick="copyBlogContent()">📋 본문 서식 통째로 복사</button>')

    html_doc = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html_lib.escape(main_title)}</title>
<style>
  body {{
    margin: 0; padding: 0; background: #f3f2ef;
    font-family: 'Pretendard', 'NanumGothic', 'Malgun Gothic', -apple-system, sans-serif;
    color: {theme["text"]};
  }}
  .toolbar {{
    position: sticky; top: 0; z-index: 100; background: #1f1d1b; color: #ffffff;
    padding: 14px 24px; display: flex; flex-wrap: wrap; justify-content: space-between;
    align-items: center; gap: 12px; box-shadow: 0 4px 12px rgba(0,0,0,0.18);
  }}
  .toolbar .btn-group {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  .btn {{
    border: none; border-radius: 8px; padding: 9px 14px; font-size: 13px; font-weight: 700;
    cursor: pointer; text-decoration: none; display: inline-flex; align-items: center; gap: 5px;
  }}
  .btn-copy {{ background: #22c55e; color: #052e16; }}
  .btn-dl {{ background: {theme["accent"]}; color: #ffffff; }}
  .paper {{
    max-width: 760px; margin: 28px auto 60px; background: #ffffff; border-radius: 16px;
    padding: 36px 40px; box-shadow: 0 4px 24px rgba(0, 0, 0, 0.07);
  }}
  .meta-box {{
    background: {theme["box_bg"]}; border: 1px solid {theme["box_border"]}; border-radius: 12px;
    padding: 16px 20px; margin-bottom: 26px; font-size: 14px; line-height: 1.75;
  }}
  .thumb-preview {{
    text-align: center; margin: 0 0 26px 0; padding: 14px; background: #fafafa;
    border: 1px dashed {theme["box_border"]}; border-radius: 12px;
  }}
  #blog-body p {{ margin: 0; }}
  @media (max-width: 640px) {{
    .paper {{ padding: 22px 18px; margin: 14px auto 40px; }}
    .toolbar {{ padding: 12px 14px; }}
  }}
</style>
</head>
<body>

<div class="toolbar">
  <div>
    <strong>📝 밍팁 노트 ({date_str}) · {html_lib.escape(topic_item["pillar"])}</strong><br>
    <span style="font-size:12px; color:#d6ccc2;">구조: <b>{arch}</b> · 말투: <b>{voice["label"]}</b> · 고유 이미지 4장 (중복 0%)</span>
  </div>
  <div class="btn-group">
    {"".join(dl_buttons)}
  </div>
</div>

<div class="paper">
  <div class="meta-box">
    <div style="margin-bottom:10px; padding-bottom:10px; border-bottom:1px solid {theme["box_border"]};">
      <strong>📂 추천 카테고리 :</strong>
      <span style="background:{theme["accent"]}; color:#fff; padding:4px 10px; border-radius:6px; font-weight:bold; font-size:13px; margin-left:6px;">{html_lib.escape(category)}</span>
      <span style="font-size:13px; color:{theme["muted"]}; margin-left:8px;">(주제 설정: <b>일상·생각</b> · 팁: 폰 실사 1장 추가하면 노출↑)</span>
    </div>
    <strong>💡 추천 제목 3선</strong>
    <ol style="margin:8px 0 0 0; padding-left:20px;">
{titles_li}
    </ol>
  </div>

  <div class="thumb-preview">
    <div style="font-size:12px; color:{theme["accent"]}; font-weight:bold; margin-bottom:10px;">📌 대표 썸네일 (텔레그램 이미지 또는 💾 썸네일을 맨 위에 드래그)</div>
    <img src="{d_thumb}" alt="{html_lib.escape(main_title)} 대표 썸네일" style="max-width:340px; width:100%; height:auto; border-radius:12px; border:1px solid {theme["box_border"]};">
  </div>

  <div id="blog-body">
{body_html}
  </div>
</div>

<script>
function copyBlogContent() {{
  const node = document.getElementById('blog-body');
  const range = document.createRange();
  range.selectNodeContents(node);
  const sel = window.getSelection();
  sel.removeAllRanges();
  sel.addRange(range);
  try {{
    document.execCommand('copy');
    alert('✅ 본문 + 고유 이미지 3장이 복사되었습니다! 스마트에디터에 Ctrl+V 후 썸네일 1장만 맨 위에 드래그하세요.');
  }} catch (err) {{
    alert('복사 실패: 본문 영역을 마우스로 드래그해 Ctrl+C 해주세요.');
  }}
  sel.removeAllRanges();
}}
</script>

</body>
</html>
"""
    os.makedirs(os.path.dirname(out_html_path), exist_ok=True)
    with open(out_html_path, "w", encoding="utf-8") as f:
        f.write(html_doc)
    return out_html_path


def git_commit_and_push(date_str):
    subprocess.run(["git", "config", "user.name", "github-actions[bot]"], cwd=REPO_ROOT, check=False)
    subprocess.run(["git", "config", "user.email", "github-actions[bot]@users.noreply.github.com"], cwd=REPO_ROOT, check=False)
    subprocess.run(["git", "add", "data/", "generated/"], cwd=REPO_ROOT, check=True)
    diff = subprocess.run(["git", "diff", "--staged", "--quiet"], cwd=REPO_ROOT)
    if diff.returncode != 0:
        subprocess.run(["git", "commit", "-m", f"chore: generate daily essays ({date_str})"], cwd=REPO_ROOT, check=True)
        subprocess.run(["git", "push"], cwd=REPO_ROOT, check=True)
        print("[GIT] Pushed generated images & updated history.", flush=True)
        time.sleep(3)


def telegram_multipart(bot_token, method, fields, file_field, file_path):
    boundary = f"----MingtipBoundary{uuid.uuid4().hex}"
    body = bytearray()
    for k, v in fields.items():
        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode("utf-8"))
        body.extend(f"{v}\r\n".encode("utf-8"))

    filename = os.path.basename(file_path)
    mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    with open(file_path, "rb") as f:
        file_bytes = f.read()

    body.extend(f"--{boundary}\r\n".encode("utf-8"))
    body.extend(f'Content-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n'.encode("utf-8"))
    body.extend(f"Content-Type: {mime}\r\n\r\n".encode("utf-8"))
    body.extend(file_bytes)
    body.extend(b"\r\n")
    body.extend(f"--{boundary}--\r\n".encode("utf-8"))

    url = f"https://api.telegram.org/bot{bot_token}/{method}"
    req = urllib.request.Request(url, data=bytes(body), headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    if not res.get("ok"):
        raise RuntimeError(f"Telegram {method} failed: {res}")
    return res


def send_post_set_to_telegram(bot_token, chat_id, idx, total, topic_item, post_data, combo, thumb_path, html_path):
    titles = [strip_tags(t) for t in post_data.get("titles", [])]
    title_block = "\n".join(f"{i}. {t}" for i, t in enumerate(titles[:3], 1))
    cat = topic_item.get("category", "관계·대화")
    caption = (
        f"📝 [밍팁 원고 {idx}/{total}] {topic_item['pillar']}\n"
        f"🧩 구조: {combo['archetype']} | 🎙 {combo['voice']['label']}\n"
        f"📂 카테고리: {cat} (주제: 일상·생각)\n\n"
        f"💡 추천 제목:\n{title_block}\n\n"
        f"✅ 1) 아래 HTML → 본문 복사→Ctrl+V\n"
        f"✅ 2) 이 썸네일 1장만 맨 위에 드래그"
    )
    if len(caption) > 1000:
        caption = caption[:995] + "..."

    telegram_multipart(bot_token, "sendPhoto", {"chat_id": chat_id, "caption": caption}, "photo", thumb_path)
    time.sleep(1)
    telegram_multipart(
        bot_token,
        "sendDocument",
        {"chat_id": chat_id, "caption": f"📎 복붙용 HTML ({idx}/{total}) - {titles[0] if titles else ''}"},
        "document",
        html_path,
    )


def raw_url(rel_path):
    rel_posix = rel_path.replace("\\", "/").lstrip("/")
    return f"https://raw.githubusercontent.com/{REPO_SLUG}/{BRANCH}/{rel_posix}"


def run(count=2, push_git=True, dry_run=False):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY env var is required")
    if not dry_run and (not bot_token or not chat_id):
        raise RuntimeError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID env vars are required")

    date_str = kst_today_str()
    topics, selected, recent_titles = pick_topics(api_key, count)
    rot = load_rotation()

    pending_sends = []
    for idx, topic_item in enumerate(selected, 1):
        combo = pick_varied_combo(rot, topic_item)
        arch = combo["archetype"]
        print(f"\n=== [{idx}/{len(selected)}] [{topic_item['pillar']}] {topic_item['topic']} | arch={arch} | voice={combo['voice']['id']} ===", flush=True)
        post_data = generate_post_content(api_key, topic_item, combo, recent_titles)

        post_dir_rel = f"generated/{date_str}/{topic_item['id']}"
        post_dir_abs = os.path.join(REPO_ROOT, "generated", date_str, topic_item["id"])
        os.makedirs(post_dir_abs, exist_ok=True)

        # 4 100%-unique per-post images (ZERO reused scene files!)
        p1 = os.path.join(post_dir_abs, "01_thumb.jpg")
        build_thumbnail_image(combo, post_data.get("thumb_lines", []), f"{date_str}-{topic_item['id']}", p1)

        body_imgs = []
        p2 = os.path.join(post_dir_abs, "02_tldr.png")
        build_tldr_card_image(post_data.get("tldr_card", {}), combo["theme"], p2)
        body_imgs.append(("tldr", "핵심요약", p2, raw_url(f"{post_dir_rel}/02_tldr.png")))

        p3 = os.path.join(post_dir_abs, "03_visual.png")
        built_v = build_visual_infographic_image(post_data.get("visual_card", {}), combo["theme"], p3)
        if built_v:
            body_imgs.append(("visual", "정리표", p3, raw_url(f"{post_dir_rel}/03_visual.png")))

        p4 = os.path.join(post_dir_abs, "04_takeaway.png")
        quote = post_data.get("highlight_quote") or (post_data.get("titles", [""])[0])
        build_takeaway_card_image(quote, combo, p4)
        body_imgs.append(("takeaway", "한줄카드", p4, raw_url(f"{post_dir_rel}/04_takeaway.png")))

        slug = f"{date_str}_{slugify(topic_item['topic'])}"
        html_path = os.path.join(post_dir_abs, f"{slug}.html")
        build_post_html(date_str, slug, topic_item, post_data, combo, p1, body_imgs, html_path)

        topic_item["used"] = True
        topic_item["used_date"] = date_str
        recent_titles.append(topic_item["topic"])
        pending_sends.append((idx, topic_item, post_data, combo, p1, html_path))

    save_topics(topics)
    save_rotation(rot)

    if push_git:
        git_commit_and_push(date_str)

    if not dry_run:
        for idx, topic_item, post_data, combo, p1, html_path in pending_sends:
            print(f"  -> Sending [{idx}/{len(pending_sends)}] to Telegram...", flush=True)
            send_post_set_to_telegram(bot_token, chat_id, idx, len(pending_sends), topic_item, post_data, combo, p1, html_path)
            time.sleep(1.5)
    print("\nALL DONE!", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=2)
    parser.add_argument("--no-push", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    run(count=args.count, push_git=not args.no_push, dry_run=args.dry_run)
