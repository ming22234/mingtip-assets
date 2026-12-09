# -*- coding: utf-8 -*-
"""
GitHub Actions 24시간 클라우드 실행용 '밍팁 노트' 3050 여성 올타임 레전드 원고 생성 & 텔레그램 발송기.
매 글이 복붙처럼 보이지 않도록 6가지 축을 완전히 다르게 조합합니다:
1) 7대 생활·인생 분야 (돈·소비 / 건강·수면 / 살림·정리 / 패션·인상 / 부부·가족 / 자존감·취미 / 명강연·인간관계)
2) 6가지 완전히 다른 글 구조 아키타입:
   - story_essay (경험담·감성 수필, 박스/번호 없음)
   - self_checklist (자가진단 체크리스트 박스 + 해석)
   - qa_counseling (실제 고민 Q&A 대화 상담형)
   - versus_compare (VS 비교표 + 반전 포인트)
   - daily_routine (아침·낮·저녁 시간대별 타임라인 루틴)
   - insight_column (명강연·책·연구 인사이트 칼럼)
3) 5가지 존댓말 말투 페르소나 (반말 금지, 결만 다르게)
4) 최근 4편 제목·분야를 프롬프트에 전달해 유사한 문구·조언 반복 차단
5) 5가지 썸네일 레이아웃(명조/고딕) + 5가지 본문 컬러/글자크기(15~16.5px) 테마
6) 주제에 맞는 mingtip 카테고리 자동 매칭 (돈·지원금 / 건강·접종 / 살림·생활 / 관계·대화)
"""
import argparse
import base64
import datetime
import glob
import html as html_lib
import json
import mimetypes
import os
import re
import subprocess
import time
import urllib.request
import uuid

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TOPICS_PATH = os.path.join(REPO_ROOT, "data", "essay_topics.json")
STATE_PATH = os.path.join(REPO_ROOT, "data", "asset_rotation.json")
LIB_THUMBS_DIR = os.path.join(REPO_ROOT, "library", "thumbs")
LIB_SCENES_DIR = os.path.join(REPO_ROOT, "library", "scenes")
REPO_SLUG = "ming22234/mingtip-assets"
BRANCH = "main"

TEXT_MODELS = [
    "gemini-3-flash-preview",
    "gemini-3.1-flash-lite-preview",
    "gemini-3.1-pro-preview",
]

VOICES = [
    {
        "id": "warm_unnie",
        "label": "따뜻한 수다체(해요)",
        "guide": "친한 언니와 카페에서 수다 떨듯 다정하고 자연스러운 존댓말(`~해요`, `~잖아요`, `~더라고요`)을 쓰세요. 인사말 없이 바로 공감 1줄로 시작하세요.",
    },
    {
        "id": "calm_essayist",
        "label": "담백한 수필체(습니다)",
        "guide": "에세이 책처럼 차분하고 정갈한 존댓말(`~습니다`, `~곤 합니다`)을 쓰세요. 반말(`~다`, `~한다`)과 이모티콘(`:)`, `~`)은 절대 쓰지 마세요.",
    },
    {
        "id": "sharp_cider",
        "label": "단호한 사이다체(하세요)",
        "guide": "돌려 말하지 않고 핵심을 찌르는 명쾌한 존댓말(`~하세요`, `~입니다`, `~마세요`)을 쓰세요. 첫 문장부터 단호하고 속 시원하게 시작하세요.",
    },
    {
        "id": "diary_storyteller",
        "label": "잔잔한 경험 기록체",
        "guide": "직접 겪은 일상 장면이나 가족·지인과의 에피소드로 잔잔하게 시작하는 존댓말(`~했어요`, `~였는데`, `~같아요`)을 쓰세요. 훈수 느낌을 빼고 조곤조곤 나누세요.",
    },
    {
        "id": "curator_analyst",
        "label": "지적인 정리·큐레이터체",
        "guide": "강연·연구·생활 노하우를 핵심만 깔끔하게 짚어주는 존댓말(`~라고 합니다`, `~짚어보면`, `~핵심은요`)을 쓰세요.",
    },
]

THUMB_STYLES = ["top_editorial", "bottom_card", "center_dark_magazine", "minimal_typo_poster", "split_left_panel"]
BODY_THEMES = [
    {"name": "warm_terracotta", "accent": "#8c5332", "text": "#2c241e", "muted": "#6b5b4e", "box_bg": "#faf6f0", "box_border": "#e7ddd0", "body_size": 16, "line_height": 1.9, "h3_size": 20, "h3_style": "left_bar"},
    {"name": "sage_toprule", "accent": "#3f6212", "text": "#1f2937", "muted": "#52525b", "box_bg": "#f4f7f0", "box_border": "#d9e3cc", "body_size": 15.5, "line_height": 1.95, "h3_size": 19, "h3_style": "top_rule"},
    {"name": "navy_magazine", "accent": "#1e3a5f", "text": "#1e293b", "muted": "#64748b", "box_bg": "#f1f5f9", "box_border": "#cbd5e1", "body_size": 16.5, "line_height": 1.85, "h3_size": 21, "h3_style": "soft_bar"},
    {"name": "burgundy_book", "accent": "#7f1d1d", "text": "#292524", "muted": "#57534e", "box_bg": "#fdf4f4", "box_border": "#ead6d6", "body_size": 16, "line_height": 2.0, "h3_size": 19, "h3_style": "book_rule"},
    {"name": "charcoal_clean", "accent": "#18181b", "text": "#27272a", "muted": "#71717a", "box_bg": "#f4f4f5", "box_border": "#e4e4e7", "body_size": 15, "line_height": 1.9, "h3_size": 20, "h3_style": "minimal"},
]
POSTER_PALETTES = [
    ("#1B2A4A", "#FFFFFF", "#E6C78B", "#3A4F7A"),
    ("#243B32", "#F7F5F0", "#D9C39A", "#446357"),
    ("#262422", "#FAF8F5", "#E0A97B", "#4A4540"),
    ("#4A2535", "#FDF9FA", "#E8C3B0", "#734256"),
    ("#F6F1E9", "#241E1A", "#8C5332", "#D9CCBC"),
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


def kst_today_str():
    kst = datetime.timezone(datetime.timedelta(hours=9))
    return datetime.datetime.now(kst).strftime("%Y-%m-%d")


def http_json(url, payload, timeout=180):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def gemini_generate_json(api_key, prompt, temperature=0.9):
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
    s = re.sub(r"[^0-9A-Za-z가-힣\s-]", "", text).strip()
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
네이버 블로그 30~50대 여성 독자가 홈피드에서 보고 바로 클릭할 만한 '올타임 레전드' 블로그 주제 14개를 새로 제안해주세요.

이미 사용한 주제(중복 금지):
{json.dumps(used_titles[-30:], ensure_ascii=False)}

반드시 아래 7대 분야를 각 2개씩 골고루 섞으세요 (인간관계/선긋기만 몰리지 않게!):
1. 4050 돈·소비 습관 (category: "돈·지원금")
2. 4050 건강·수면·활력 (category: "건강·접종")
3. 살림·집 정리·공간 (category: "살림·생활")
4. 품격·패션·인상관리 (category: "살림·생활")
5. 부부·자녀·가족 소통 (category: "관계·대화")
6. 자존감·혼자만의 시간 (category: "관계·대화")
7. 명강연·책 인사이트 (category: "관계·대화", 김창옥·이호선·법륜스님·김미경·하버드 연구 등)

archetype은 6가지를 골고루 배정하세요:
`story_essay`, `self_checklist`, `qa_counseling`, `versus_compare`, `daily_routine`, `insight_column`

출력 JSON 배열:
[
  {{"id": "auto-01", "pillar": "분야", "category": "카테고리", "archetype": "아키타입", "figure": "", "topic": "주제", "angle": "전개 방향"}}
]
"""
    new_items = gemini_generate_json(api_key, prompt, temperature=0.95)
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

    # Avoid pillars used in the most recent 2 posts so consecutive days never feel samey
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
            for k in ("thumb_idx", "scene_idx", "thumb_style_idx", "theme_idx", "poster_idx", "voice_idx"):
                data.setdefault(k, 0)
            return data
    return {"thumb_idx": 0, "scene_idx": 0, "thumb_style_idx": 0, "theme_idx": 0, "poster_idx": 0, "voice_idx": 0}


def save_rotation(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def pick_varied_combo(rot, topic_item):
    thumbs = sorted(glob.glob(os.path.join(LIB_THUMBS_DIR, "*.jpg")))
    scenes = sorted(glob.glob(os.path.join(LIB_SCENES_DIR, "*.jpg")))
    archetype = topic_item.get("archetype", "story_essay")

    # Match voice organically while keeping variety
    if archetype == "story_essay":
        voice = VOICES[3] if (rot["voice_idx"] % 2 == 0) else VOICES[1]
    elif archetype == "insight_column":
        voice = VOICES[4]
    else:
        voice = VOICES[rot["voice_idx"] % len(VOICES)]

    t_style = THUMB_STYLES[rot["thumb_style_idx"] % len(THUMB_STYLES)]
    theme = BODY_THEMES[rot["theme_idx"] % len(BODY_THEMES)]
    poster_palette = POSTER_PALETTES[rot["poster_idx"] % len(POSTER_PALETTES)]
    t_path = thumbs[rot["thumb_idx"] % len(thumbs)]
    s1_path = scenes[rot["scene_idx"] % len(scenes)]
    s2_path = scenes[(rot["scene_idx"] + 1) % len(scenes)]

    rot["voice_idx"] = (rot["voice_idx"] + 1) % len(VOICES)
    rot["thumb_style_idx"] = (rot["thumb_style_idx"] + 1) % len(THUMB_STYLES)
    rot["theme_idx"] = (rot["theme_idx"] + 1) % len(BODY_THEMES)
    rot["poster_idx"] = (rot["poster_idx"] + 1) % len(POSTER_PALETTES)
    rot["thumb_idx"] = (rot["thumb_idx"] + 1) % len(thumbs)
    rot["scene_idx"] = (rot["scene_idx"] + 2) % len(scenes)

    return {
        "archetype": archetype,
        "voice": voice,
        "thumb_style": t_style,
        "theme": theme,
        "poster_palette": poster_palette,
        "thumb_bg": t_path,
        "scene_1": s1_path,
        "scene_2": s2_path,
    }


def generate_post_content(api_key, topic_item, combo, recent_titles):
    arch = combo["archetype"]
    voice = combo["voice"]
    figure = topic_item.get("figure", "").strip()

    archetype_specs = {
        "story_essay": """
[글 구조: 1인칭 현실 경험담·수필형 (공백 포함 2,200~2,800자)]
- 번호 리스트(`1. 2. 3.`)나 표, 체크리스트를 **일절 쓰지 마세요!**
- `blocks`는 오직 `paragraph`와 `subheading`(단 2~3개만, 서정적이고 자연스러운 문장)으로만 구성하세요.
- 실제 40대 여성이 직접 겪고 깨달은 일상 이야기를 책 한 챕터처럼 진솔하게 풀어내세요.
""",
        "self_checklist": """
[글 구조: 자가진단 체크리스트형 (공백 포함 2,400~3,100자)]
- 짧은 도입 `paragraph` 3~4개 → **`checklist` 블록**(5~7개의 구체적이고 찔리는 체크 항목 + 마지막에 "몇 개 이상 해당되면~" 해석 1줄) → 가장 중요한 항목 2~3개만 `subheading` + `paragraph`로 현실 해법 풀이 → 담백한 마무리.
""",
        "qa_counseling": """
[글 구조: 현실 고민 Q&A 상담형 (공백 포함 2,600~3,300자)]
- 짧은 도입 `paragraph` 2~3개 → 실제 4050 여성이 가장 많이 겪는 고민 **3개를 `qa_pair` 블록**(`question`, `answer_paragraphs`)으로 속 시원하게 답변!
- 중간에 `subheading`으로 분위기를 환기하고, 마지막에 따뜻한 정리 `paragraph` 2~3개로 끝내세요.
""",
        "versus_compare": """
[글 구조: VS 비교·반전형 (공백 포함 2,400~3,000자)]
- 통념을 깨는 도입 `paragraph` 3~4개 → **`table` 블록**(3~4개 행, `col1`: 항목/상황, `col2`: 흔한 실수/손해 습관, `col3`: 달라지는 한 끗/지혜) → 표에서 가장 의외인 핵심 2~3가지를 `subheading` + `paragraph`로 깊이 해설 → 깔끔한 마무리.
""",
        "daily_routine": """
[글 구조: 시간대별 하루 루틴형 (공백 포함 2,300~2,900자)]
- 공감 도입 `paragraph` 3개 → **`routine_step` 블록 3~4개**(예: `time_badge`: `"아침 5분"`, `title`: `"..."`, `paragraphs`: 구체적 실천법과 체감 변화) → 마지막에 무리하지 않고 시작하는 팁 `paragraph` 2~3개.
""",
        "insight_column": """
[글 구조: 명강연·책·연구 인사이트 칼럼형 (공백 포함 2,800~3,500자)]
- 강연/연구/책의 흥미로운 일화나 질문으로 시작 → 핵심 메시지 `callout` 1개 → 2~3개의 `subheading` + `paragraph`로 일상 적용법 풀이 → 여운 있는 마무리.
""",
    }

    figure_note = ""
    if figure:
        figure_note = f"- 핵심 출처/인물: **{figure}** (널리 알려진 핵심 철학·연구·메시지를 자연스럽게 녹이되, 가짜 방송 날짜나 허구 인터뷰는 지어내지 마세요.)\n"

    prompt = f"""
당신은 네이버 블로그 '밍팁 노트'의 필자입니다.
30~50대 여성 독자가 네이버 홈피드에서 보고 공감하고 저장하는 완성도 높은 블로그 글을 작성합니다.

[오늘의 주제]
- 분야: {topic_item['pillar']}
- 주제: {topic_item['topic']}
- 전개 방향: {topic_item['angle']}
{figure_note}
[최근 이미 발행한 글들 — 아래와 비슷한 표현·도입·조언을 절대 반복하지 마세요!]
{json.dumps(recent_titles, ensure_ascii=False)}

[오늘의 말투 — {voice['label']}]
- {voice['guide']}
- **반말(`~다`, `~한다`)은 절대 쓰지 말고 반드시 존댓말로 일관되게 쓰세요.**

{archetype_specs[arch]}

[절대 금지 규칙]
1. "안녕하세요, 밍팁입니다 :)" 같은 판에 박힌 첫인사를 쓰지 마세요.
2. "여러분은 어떻게 생각하시나요? 댓글로 알려주세요", "공감과 이웃추가 부탁드립니다" 같은 상투적 마무리 CTA를 절대 쓰지 마세요.
3. 본문 텍스트에 마크다운 기호(`**`, `###`, `- `)를 넣지 마세요. 강조할 단어만 순수 `paragraph` 본문 문단에서만 가끔 `<strong>단어</strong>`를 쓰세요.
4. **제목(`titles`), 썸네일(`thumb_lines`), 글귀(`highlight_quote`), 소제목(`subheading`), 콜아웃(`callout`), 표(`table`), 질문(`question`), 루틴 제목(`title`)에는 `<strong>` 등 HTML 태그를 절대 넣지 마세요.**
5. `thumb_lines`: 썸네일용 굵은 3줄 (1줄 12자 이내, 2줄 16자 이내, 3줄 15자 이내).
6. `highlight_quote`: 이 글의 가장 울림 있는 핵심 한 문장 (34자 이내, HTML 태그 금지).

반드시 아래 JSON 스키마로만 응답하세요 (`blocks` 배열 안에 필요한 타입만 자유롭게 조합):
{{
  "titles": ["클릭하고 싶은 홈피드 제목 1", "제목 2", "제목 3"],
  "thumb_lines": ["1줄", "2줄", "3줄"],
  "highlight_quote": "핵심 한 문장",
  "blocks": [
    {{"type": "paragraph", "lines": ["문장1", "문장2"], "muted": false}},
    {{"type": "subheading", "text": "소제목"}},
    {{"type": "callout", "label": "핵심 한마디", "text": "강조 문장"}},
    {{"type": "checklist", "title": "자가진단 체크리스트", "items": ["항목1", "항목2"], "footer": "3개 이상 해당된다면~"}},
    {{"type": "table", "headers": ["항목", "흔한 실수", "바꾸는 한 끗"], "rows": [["행1-1", "행1-2", "행1-3"]]}},
    {{"type": "qa_pair", "question": "Q. 실제 고민 질문", "paragraphs": [["답변 문단1 줄1", "줄2"], ["답변 문단2"]]}},
    {{"type": "routine_step", "time_badge": "아침 5분", "title": "루틴 제목", "paragraphs": [["설명 문단1"], ["설명 문단2"]]}}
  ],
  "hashtags": ["#태그1", "#태그2", "#태그3", "#태그4", "#태그5", "#태그6", "#태그7", "#태그8"]
}}
"""
    return gemini_generate_json(api_key, prompt, temperature=0.92)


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


def strip_tags(text):
    return re.sub(r"<[^>]+>", "", str(text or "")).replace("**", "").strip()


def build_thumbnail_image(combo, thumb_lines, out_path):
    style = combo["thumb_style"]
    bg_path = combo["thumb_bg"]
    lines = [strip_tags(l) for l in (thumb_lines + ["", "", ""])[:3]]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    if style == "top_editorial":
        im = Image.open(bg_path).convert("RGB").resize((900, 900), Image.LANCZOS)
        overlay = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        for y in range(300):
            alpha = int(215 * max(0.0, 1.0 - (y / 300.0) ** 1.6))
            odraw.line([(0, y), (900, y)], fill=(250, 244, 235, alpha))
        im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(im)
        f1 = fit_font(draw, lines[0], FONT_GOTHIC_BOLD, 48, 820, 32)
        f2 = fit_font(draw, lines[1], FONT_GOTHIC_BOLD, 44, 820, 30)
        f3 = fit_font(draw, lines[2], FONT_GOTHIC_BOLD, 48, 820, 32)
        draw.text((450, 82), lines[0], font=f1, fill="#8C5332", anchor="mm")
        draw.text((450, 152), lines[1], font=f2, fill="#2A211B", anchor="mm")
        draw.text((450, 222), lines[2], font=f3, fill="#2A211B", anchor="mm")

    elif style == "bottom_card":
        im = Image.open(bg_path).convert("RGB").resize((900, 900), Image.LANCZOS)
        overlay = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        odraw.rounded_rectangle([44, 560, 856, 856], radius=22, fill=(255, 253, 250, 235), outline=(228, 218, 206, 255), width=2)
        im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(im)
        f1 = fit_font(draw, lines[0], FONT_SERIF_BOLD, 42, 740, 28)
        f2 = fit_font(draw, lines[1], FONT_SERIF_BOLD, 44, 740, 30)
        f3 = fit_font(draw, lines[2], FONT_GOTHIC_BOLD, 42, 740, 28)
        draw.text((86, 616), lines[0], font=f1, fill=combo["theme"]["accent"])
        draw.text((86, 684), lines[1], font=f2, fill="#1F1B18")
        draw.text((86, 756), lines[2], font=f3, fill="#3F3731")

    elif style == "center_dark_magazine":
        im = Image.open(bg_path).convert("RGB").resize((900, 900), Image.LANCZOS)
        overlay = Image.new("RGBA", (900, 900), (18, 16, 15, 140))
        im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(im)
        draw.rectangle([42, 42, 858, 858], outline="#E6CFA8", width=2)
        f1 = fit_font(draw, lines[0], FONT_SERIF_BOLD, 50, 760, 32)
        f2 = fit_font(draw, lines[1], FONT_GOTHIC_BOLD, 48, 760, 30)
        f3 = fit_font(draw, lines[2], FONT_GOTHIC_BOLD, 48, 760, 30)
        draw.text((450, 340), lines[0], font=f1, fill="#F3D8A8", anchor="mm")
        draw.line([(360, 396), (540, 396)], fill="#E6CFA8", width=2)
        draw.text((450, 462), lines[1], font=f2, fill="#FFFFFF", anchor="mm")
        draw.text((450, 536), lines[2], font=f3, fill="#FFFFFF", anchor="mm")

    elif style == "minimal_typo_poster":
        bg_hex, fg_hex, acc_hex, line_hex = combo["poster_palette"]
        im = Image.new("RGB", (900, 900), bg_hex)
        draw = ImageDraw.Draw(im)
        draw.rectangle([48, 48, 852, 852], outline=line_hex, width=2)
        f1 = fit_font(draw, lines[0], FONT_SERIF_BOLD, 54, 720, 34)
        f2 = fit_font(draw, lines[1], FONT_GOTHIC_BOLD, 52, 720, 32)
        f3 = fit_font(draw, lines[2], FONT_GOTHIC_BOLD, 54, 720, 32)
        draw.text((450, 290), lines[0], font=f1, fill=acc_hex, anchor="mm")
        draw.line([(380, 368), (520, 368)], fill=line_hex, width=3)
        draw.text((450, 456), lines[1], font=f2, fill=fg_hex, anchor="mm")
        draw.text((450, 544), lines[2], font=f3, fill=fg_hex, anchor="mm")
        f_foot = ImageFont.truetype(FONT_GOTHIC_REG, 22)
        draw.text((450, 770), "밍팁 노트", font=f_foot, fill=acc_hex, anchor="mm")

    else:  # split_left_panel
        bg_hex, fg_hex, acc_hex, _ = combo["poster_palette"]
        im = Image.new("RGB", (900, 900), bg_hex)
        right = Image.open(bg_path).convert("RGB").resize((900, 900), Image.LANCZOS)
        im.paste(right.crop((210, 0, 690, 900)), (420, 0))
        draw = ImageDraw.Draw(im)
        f1 = fit_font(draw, lines[0], FONT_SERIF_BOLD, 38, 340, 24)
        f2 = fit_font(draw, lines[1], FONT_GOTHIC_BOLD, 38, 340, 24)
        f3 = fit_font(draw, lines[2], FONT_GOTHIC_BOLD, 40, 340, 24)
        draw.line([(44, 245), (124, 245)], fill=acc_hex, width=4)
        draw.text((44, 290), lines[0], font=f1, fill=acc_hex)
        draw.text((44, 375), lines[1], font=f2, fill=fg_hex)
        draw.text((44, 455), lines[2], font=f3, fill=fg_hex)

    im.save(out_path, quality=90, optimize=True)
    return out_path


def build_quote_card_image(quote_text, combo, out_path):
    quote_text = strip_tags(quote_text)
    bg_hex, fg_hex, acc_hex, line_hex = combo["poster_palette"]
    W, H = 900, 540
    im = Image.new("RGB", (W, H), bg_hex)
    draw = ImageDraw.Draw(im)
    draw.rounded_rectangle([32, 32, W - 32, H - 32], radius=20, outline=line_hex, width=2)
    f_mark = ImageFont.truetype(FONT_SERIF_BOLD, 70)
    draw.text((W // 2, 114), "“", font=f_mark, fill=acc_hex, anchor="mm")
    f_body = ImageFont.truetype(FONT_SERIF_BOLD, 36)
    wrapped = wrap_korean(draw, quote_text.strip(), f_body, 740)
    if len(wrapped) > 3:
        f_body = ImageFont.truetype(FONT_SERIF_BOLD, 30)
        wrapped = wrap_korean(draw, quote_text.strip(), f_body, 740)[:4]
    total_h = len(wrapped) * 52
    start_y = (H // 2) - (total_h // 2) + 18
    for idx, line in enumerate(wrapped):
        draw.text((W // 2, start_y + idx * 52), line, font=f_body, fill=fg_hex, anchor="mm")
    f_foot = ImageFont.truetype(FONT_GOTHIC_REG, 19)
    draw.text((W // 2, H - 64), "밍팁 노트", font=f_foot, fill=acc_hex, anchor="mm")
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
    elif hs in ("top_rule", "book_rule"):
        col = acc if hs == "top_rule" else theme["text"]
        st = f"font-size:{sz}px; font-weight:bold; color:{col}; margin:0; line-height:1.5;"
        return (
            f'<p><br></p>\n'
            f'<hr style="border:none; border-top:1px solid {theme["box_border"]}; margin:0 0 14px 0;">\n'
            f'<h3 style="{st}">{esc}</h3>\n<p><br></p>'
        )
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
        f'{label_html}<strong style="font-size:{theme["body_size"]+1.5}px; color:{theme["text"]};">{html_lib.escape(clean_text)}</strong>'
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
        f'<img src="{url}" alt="{html_lib.escape(alt_text)}" style="max-width:100%; width:{width}px; height:auto; border-radius:12px; border:1px solid #ece4da;">'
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
        img_positions[max(1, total_b // 3)] = body_imgs[0]
    if len(body_imgs) >= 2:
        img_positions[max(2, (total_b * 2) // 3)] = body_imgs[1]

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

    tags = " ".join(post_data.get("hashtags", []))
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
    <span style="font-size:12px; color:#d6ccc2;">구조: <b>{arch}</b> · 말투: <b>{voice["label"]}</b> · 썸네일: <b>{combo["thumb_style"]}</b> · {theme["body_size"]}px</span>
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
      <span style="font-size:13px; color:{theme["muted"]}; margin-left:8px;">(주제 설정: <b>일상·생각</b> · 분야: <b>{html_lib.escape(topic_item["pillar"])}</b>)</span>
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
    alert('✅ 본문 + 이미지가 복사되었습니다! 스마트에디터에 Ctrl+V 후 썸네일 1장만 맨 위에 드래그하세요.');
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

        p1 = os.path.join(post_dir_abs, "01.jpg")
        build_thumbnail_image(combo, post_data.get("thumb_lines", []), p1)

        body_imgs = []
        s1, s2 = combo["scene_1"], combo["scene_2"]
        body_imgs.append(("scene1", "이미지1", s1, raw_url(f"library/scenes/{os.path.basename(s1)}")))

        if arch in ("story_essay", "daily_routine"):
            body_imgs.append(("scene2", "이미지2", s2, raw_url(f"library/scenes/{os.path.basename(s2)}")))
        else:
            p_quote = os.path.join(post_dir_abs, "quote.png")
            quote = post_data.get("highlight_quote") or (post_data.get("titles", [""])[0])
            build_quote_card_image(quote, combo, p_quote)
            body_imgs.append(("card", "글귀카드", p_quote, raw_url(f"{post_dir_rel}/quote.png")))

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
