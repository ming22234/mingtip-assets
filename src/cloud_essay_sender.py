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
import io
import json
import mimetypes
import os
import random
import re
import subprocess
import time
import urllib.parse
import urllib.request
import uuid

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TOPICS_PATH = os.path.join(REPO_ROOT, "data", "essay_topics.json")
STATE_PATH = os.path.join(REPO_ROOT, "data", "asset_rotation.json")
USED_PHOTOS_PATH = os.path.join(REPO_ROOT, "data", "used_photo_urls.json")
CUSTOM_THUMBS_DIR = os.path.join(REPO_ROOT, "library", "custom_thumbs")
QUEUE_DIR = os.path.join(REPO_ROOT, "queue")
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

THUMB_STYLES = [
    "high_contrast_dark",
    "bold_yellow_hook",
    "bottom_magazine_card",
    "split_editorial",
    "top_band_serif",
    "right_panel_split",
    "polaroid_frame",
    "clean_poster_bold",
]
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
[{{"id": "auto-01", "keyword": "실제 네이버 검색 키워드 (예: 40대 부부 생활비)", "pillar": "분야", "category": "카테고리", "archetype": "아키타입", "figure": "", "topic": "주제", "angle": "구체적 현실 전개"}}]
"""
    new_items = gemini_generate_json(api_key, prompt, temperature=0.92)
    stamp = datetime.datetime.now().strftime("%m%d%H%M")
    for idx, item in enumerate(new_items, 1):
        if item.get("topic") and item["topic"] not in used_titles:
            topics.append({
                "id": f"auto-{stamp}-{idx:02d}",
                "keyword": item.get("keyword", ""),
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
    archetype = topic_item.get("archetype", "story_essay")
    voice = VOICES[rot["voice_idx"] % len(VOICES)]
    t_style = THUMB_STYLES[rot["thumb_style_idx"] % len(THUMB_STYLES)]
    theme = BODY_THEMES[rot["theme_idx"] % len(BODY_THEMES)]
    poster_palette = POSTER_PALETTES[rot["poster_idx"] % len(POSTER_PALETTES)]
    card_skin = rot["poster_idx"] % 3

    rot["voice_idx"] = (rot["voice_idx"] + 1) % len(VOICES)
    rot["thumb_style_idx"] = (rot["thumb_style_idx"] + 1) % len(THUMB_STYLES)
    rot["theme_idx"] = (rot["theme_idx"] + 1) % len(BODY_THEMES)
    rot["poster_idx"] = (rot["poster_idx"] + 1) % len(POSTER_PALETTES)

    return {
        "archetype": archetype,
        "voice": voice,
        "thumb_style": t_style,
        "theme": theme,
        "poster_palette": poster_palette,
        "card_skin": card_skin,
    }


def generate_post_content(api_key, topic_item, combo, recent_titles):
    arch = combo["archetype"]
    voice = combo["voice"]
    figure = topic_item.get("figure", "").strip()
    keyword = topic_item.get("keyword", "").strip()

    archetype_specs = {
        "story_essay": (
            "현실 수치·사례 심층 해부형(2,600~3,400자). 실제 40대 가정의 구체적 금액·상황 사례 도입 `paragraph` 3개 → "
            "원인·해법 `subheading` 3~4개(각 소제목당 구체적 숫자·사례가 담긴 `paragraph` 3~4개) → "
            "Before/After 비교 `table` 1개(4행) → 흔히 실패하는 함정 `qa_pair` 2개."
        ),
        "self_checklist": (
            "자가진단 + 단계별 솔루션 로드맵형(2,600~3,400자). 현실 도입 `paragraph` 3개 → `checklist` 블록 1개(7~8개 구체적 항목 + 개수별 단계 판정) → "
            "단계별 맞춤 해법 `subheading` 3개(각 `paragraph` 3~4개) → 비교 기준 `table` 1개 → 역효과 주의 `highlight` 1개."
        ),
        "qa_counseling": (
            "상황별 실전 대사·대응 사전형(2,600~3,500자). 공감 도입 `paragraph` 2~3개 → 실제 난처한 상황 `qa_pair` 4개(각 답변에 '최악의 반응 / 추천 한마디 / 왜 통하는지 해설'을 `paragraph` 3~4개로 깊이 있게 풀이) → "
            "한눈에 보는 상황별 대응 `table` 1개(4행) → 마무리 `paragraph` 2개."
        ),
        "versus_compare": (
            "착각 깨기·실속 비교 가이드형(2,600~3,500자). 통념 깨는 도입 `paragraph` 3개 → A vs B vs C 상세 비교 `table` 1개(4~5행) → "
            "오해 vs 진실 심층 해설 `subheading` 3~4개(각 `paragraph` 3~4개, 구체적 수치·예외 조건 포함) → 실전 선택 `checklist` 1개."
        ),
        "daily_routine": (
            "시간대/주간별 실전 기록형(2,600~3,400자). 공감 도입 `paragraph` 2~3개 → `routine_step` 4개(구체적 시간·소요시간·도구·실제 체감 변화까지 각 `paragraph` 3개씩) → "
            "2주차 고비 돌파 `qa_pair` 2개 → 바쁜 날 최소 루틴 `table` 1개."
        ),
        "insight_column": (
            "명강연·전문가 실전 적용 심층형(2,600~3,400자). 현실 고민 도입 `paragraph` 3개 → 핵심 원리 `highlight` 1개 → "
            "일상 적용 시나리오 `subheading` 3~4개(각 `paragraph` 3~4개, 구체적 대화·사례 포함) → 피해야 할 태도 vs 바꾸는 태도 `table` 1개 → 실전 `qa_pair` 2개."
        ),
    }

    figure_note = f"- 핵심 인물/출처: **{figure}** (널리 알려진 핵심 메시지 위주, 가짜 날짜·허구 인터뷰 금지)\n" if figure else ""
    keyword_note = (
        f"- **필수 네이버 검색 키워드**: `{keyword}`\n"
        f"  → 추천 제목 1번(`titles[0]`)의 앞쪽에 `{keyword}`를 반드시 자연스럽게 포함하고, 본문에도 3~4회 자연스럽게 녹이세요. 첫 번째 해시태그도 `#{keyword.replace(' ', '')}`로 넣으세요.\n"
        if keyword
        else ""
    )

    prompt = f"""
당신은 네이버 검색 상위 노출(DIA+ 체류시간 2분 이상)을 만드는 40대 한국인 생활·정보 전문 블로거입니다.
30~50대 여성이 검색해서 들어왔을 때 "아, 여기 다 정리돼 있네" 하며 끝까지 읽고 저장할 만큼 **구체적이고 밀도 높은 심층 글**을 작성하세요.

[오늘의 주제]
- 분야: {topic_item['pillar']}
- 주제: {topic_item['topic']}
- 전개 방향: {topic_item['angle']}
{keyword_note}{figure_note}
[최근 발행 글 — 비슷한 도입·조언·구조 반복 금지]
{json.dumps(recent_titles, ensure_ascii=False)}

[오늘의 말투 — {voice['label']}]
- {voice['guide']}
- **반말(`~다`, `~한다`) 금지. 반드시 존댓말로 일관되게 쓰세요.**

[글 구조 및 분량 — 얕은 요약 금지, 진짜 정보 밀도 확보!]
- {archetype_specs[arch]}
- **분량은 반드시 공백 포함 2,600~3,500자**로 충분히 깊게 작성하세요. (2,200자 미만의 얕은 글 금지!)
- **구체적 근거 필수**: 뻔한 교과서 조언("규칙적으로 하세요", "소통이 중요해요") 금지! 반드시 **구체적인 숫자(금액·비율·시간·온도·횟수), 실제 상황별 예시, 흔히 실패하는 함정, 예외 조건**을 넣으세요.
- **인간적인 줄바꿈**: 각 `paragraph`의 `lines`는 **2~3문장(한 줄 20~32자 내외)**으로 읽기 편하게 끊고, 소제목마다 단순 2문단 나열이 아니라 이유 → 구체적 방법 → 현실 팁/주의사항 흐름으로 깊이를 주세요.

[AI 티 완전 제거 — 절대 금지 표현]
- 금지어: `인생의 정오`, `오후의 볕`, `햇살이 길게 늘어지는`, `차 한 잔의 여유`, `온전히 나만의 시간`, `오롯이`, `고귀한 갑옷`, `무방비한 노출`, `경제적 존엄성`, `무거운 에너지`, `독보적인 품격`, `각자의 궤도`, `풍요롭게 만들어`, `유물`
- 첫 2~3줄에 날씨/햇살 묘사 금지! 바로 **구체적인 현실 장면·숫자·생활 단어**(카드 명세서, 학원비, 식비, 냉장고, 종량제 봉투, 당근마켓, 단톡방, 5분 등)로 시작하세요.
- "안녕하세요, 밍팁입니다 :)", "댓글로 알려주세요", "공감과 이웃추가 부탁드립니다" 금지.

[제목 및 이미지 텍스트 규칙]
1. `titles` 3개: 시적·추상적 제목 금지! **`[현실 따옴표 또는 구체적 숫자] + [40대/50대 검색 키워드] + [명확한 결론]`**으로 작성.
2. **HTML 태그 금지 영역**: `titles`, `thumb_lines`, `tldr_card`, `visual_card`, `highlight_quote`, `subheading`, `highlight`, `table`, `qa_pair.question`에는 `<strong>` 등 HTML 태그를 절대 넣지 마세요. (`<strong>`은 오직 `paragraph` 본문에서만 가끔 사용)
3. `tldr_card`: 상단 핵심 요약 Q&A 그래픽 카드용 (`q`: 28자 이내, `a`: 55자 이내).
4. `visual_card`: 본문 중간 고유 인포그래픽 카드용 (`title`: 18자 이내, `rows`: 3개 항목 — `left` 10자 이내, `right` 26자 이내).
5. `highlight_quote`: 마지막 저장용 현실 한 줄 (32자 이내).
6. `photo_query`: 대표 썸네일용 영문 실사 사진 검색어 2~4단어 (예: `organized refrigerator kitchen`, `healthy salad bowl table`).
7. `body_photo_queries`: 본문 중간에 들어갈 **서로 다른 장면의 영문 라이프스타일 사진 검색어 2개** 배열 (예: `["cozy apartment living room sunlight", "warm herbal tea cup wooden table"]`).

반드시 아래 JSON 스키마로만 응답하세요 (`blocks`에는 오늘 아키타입에 허용된 타입만 사용):
{{
  "titles": ["고클릭 제목 1", "고클릭 제목 2", "고클릭 제목 3"],
  "thumb_lines": ["따옴표/숫자 훅 (12자 이내)", "핵심 상황 (15자 이내)", "결론 (14자 이내)"],
  "photo_query": "대표 썸네일 영문 검색어 2~4단어",
  "body_photo_queries": ["본문 사진1 영문 검색어 2~4단어", "본문 사진2 영문 검색어 2~4단어"],
  "tldr_card": {{"q": "핵심 질문", "a": "핵심 요약 답변"}},
  "visual_card": {{
    "title": "한눈에 보는 핵심 정리",
    "rows": [
      {{"left": "항목1", "right": "구체적 핵심 내용 1"}},
      {{"left": "항목2", "right": "구체적 핵심 내용 2"}},
      {{"left": "항목3", "right": "구체적 핵심 내용 3"}}
    ]
  }},
  "highlight_quote": "저장하고 싶은 현실 한 줄",
  "blocks": [
    {{"type": "paragraph", "lines": ["자연스러운 첫 문장", "이어지는 두 번째 문장"]}},
    {{"type": "subheading", "text": "소제목"}},
    {{"type": "highlight", "text": "글에서 강조할 핵심 한 문장"}},
    {{"type": "checklist", "title": "자가진단 체크리스트", "items": ["항목1", "항목2"], "footer": "3개 이상 해당되면~"}},
    {{"type": "table", "headers": ["항목", "흔한 실수", "바꾸는 한 끗"], "rows": [["행1-1", "행1-2", "행1-3"]]}},
    {{"type": "qa_pair", "question": "Q. 실제 고민 질문", "paragraphs": [["답변 첫 문장", "답변 두 번째 문장"]]}}
  ],
  "hashtags": ["#40대검색태그1", "#태그2", "#태그3", "#태그4", "#태그5", "#태그6", "#태그7", "#태그8"]
}}
"""
    return gemini_generate_json(api_key, prompt, temperature=0.85)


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


def load_used_photos():
    if os.path.isfile(USED_PHOTOS_PATH):
        with open(USED_PHOTOS_PATH, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()


def save_used_photos(used_set):
    with open(USED_PHOTOS_PATH, "w", encoding="utf-8") as f:
        json.dump(sorted(used_set), f, ensure_ascii=False, indent=2)


def center_crop_square(im, size=900):
    im = im.convert("RGB")
    w, h = im.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    return im.crop((left, top, left + side, top + side)).resize((size, size), Image.LANCZOS)


def center_crop_landscape(im, width=900, height=600):
    im = im.convert("RGB")
    w, h = im.size
    target_ratio = width / float(height)
    cur_ratio = w / float(h)
    if cur_ratio > target_ratio:
        new_w = int(h * target_ratio)
        left = (w - new_w) // 2
        box = (left, 0, left + new_w, h)
    else:
        new_h = int(w / target_ratio)
        top = (h - new_h) // 2
        box = (0, top, w, top + new_h)
    return im.crop(box).resize((width, height), Image.LANCZOS)


def verify_photo_with_gemini(api_key, pil_im, topic_text, scene_hint=""):
    """Use Gemini Vision to reject off-topic, weird, clipart, or low-quality stock photos before inserting into a blog post."""
    if not api_key or not topic_text:
        return True
    try:
        thumb = pil_im.convert("RGB").copy()
        thumb.thumbnail((420, 420), Image.LANCZOS)
        buf = io.BytesIO()
        thumb.save(buf, format="JPEG", quality=75)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        prompt = (
            f"당신은 한국 30~50대 라이프스타일 네이버 블로그의 까다로운 이미지 검수 에디터입니다.\n"
            f"글 주제: {topic_text}\n"
            f"요청 장면: {scene_hint or topic_text}\n\n"
            f"이 사진이 위 블로그 글에 자연스럽고 세련되게 어울리는 고화질 실사 사진인지 엄격히 판정하세요.\n"
            f"다음 중 하나라도 해당되면 반드시 ok=false로 탈락시키세요:\n"
            f"1) 글 주제와 동떨어지거나 뜬금없는 사물·동물·풍경·외국 문화(예: 한국 결혼식/축의금 글인데 서양 달러 지폐나 엉뚱한 만화/그래픽)\n"
            f"2) 촌스러운 클립아트, 일러스트, 빈티지 스캔, 과도한 텍스트/워터마크/로고\n"
            f"3) 기괴하거나 부담스러운 인물 클로즈업, 흐릿하거나 어두운 저화질 사진\n\n"
            f"반드시 JSON만 반환하세요: {{\"ok\": true 또는 false, \"reason\": \"15자 이내 사유\"}}"
        )
        payload = {
            "contents": [{
                "role": "user",
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": "image/jpeg", "data": b64}},
                ],
            }],
            "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
        }
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
        res = http_json(url, payload, timeout=30)
        parts = res["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts).strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text)
            text = re.sub(r"\s*```$", "", text)
        verdict = json.loads(text)
        ok = bool(verdict.get("ok"))
        reason = verdict.get("reason", "")
        print(f"    [VISION] {'PASS' if ok else 'REJECT'} ({reason})", flush=True)
        return ok
    except Exception as e:
        print(f"    [VISION WARN] check skipped ({e})", flush=True)
        return True


def fetch_unique_topic_photo(query, used_urls, landscape=False, api_key="", topic_text=""):
    """Fetch a brand-new, curated high-aesthetic StockSnap photo verified by Gemini Vision against the Korean topic."""
    headers = {"User-Agent": "MingtipBlogBot/1.0 (https://github.com/ming22234/mingtip-assets)"}
    q = (query or "").strip()
    if not q:
        return None
    words = q.split()
    queries = [q]
    if len(words) > 2:
        queries.append(" ".join(words[:2]))

    candidates = []
    seen_c = set()
    for cur_q in queries:
        try:
            ov_url = (
                f"https://api.openverse.org/v1/images/?q={urllib.parse.quote(cur_q)}"
                "&source=stocksnap&page_size=15&extension=jpg"
            )
            req = urllib.request.Request(ov_url, headers=headers)
            with urllib.request.urlopen(req, timeout=12) as r:
                for item in json.loads(r.read().decode("utf-8")).get("results", []):
                    u = item.get("url")
                    if u and u not in used_urls and u not in seen_c:
                        candidates.append(u)
                        seen_c.add(u)
            if len(candidates) >= 8:
                break
        except Exception as e:
            print(f"[WARN] Openverse stock search failed ({cur_q}): {e}", flush=True)

    checked = 0
    for u in candidates:
        if checked >= 6:
            break
        try:
            req = urllib.request.Request(u, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as r:
                raw = r.read()
            im = Image.open(io.BytesIO(raw))
            im.load()
            if min(im.size) < 480:
                continue
            checked += 1
            if api_key and topic_text and not verify_photo_with_gemini(api_key, im, topic_text, scene_hint=q):
                continue
            used_urls.add(u)
            print(f"  -> Fetched verified stock photo: {u[:80]}", flush=True)
            return center_crop_landscape(im, 900, 600) if landscape else center_crop_square(im, 900)
        except Exception:
            continue
    print(f"  -> No verified matching photo found for '{q}'; skipping to avoid off-topic image.", flush=True)
    return None


def build_thumbnail_image(combo, thumb_lines, photo_query, used_urls, out_path, topic_id="", api_key="", topic_text=""):
    style = combo["thumb_style"]
    lines = [strip_tags(l) for l in (thumb_lines + ["", "", ""])[:3]]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    bg_hex, fg_hex, acc_hex, line_hex = combo["poster_palette"]

    real_photo = None
    custom_path = os.path.join(CUSTOM_THUMBS_DIR, f"{topic_id}.jpg") if topic_id else ""
    if custom_path and os.path.isfile(custom_path):
        print(f"  -> Using 1-of-1 custom illustration: {topic_id}.jpg", flush=True)
        real_photo = Image.open(custom_path).convert("RGB").resize((900, 900), Image.LANCZOS)
        if style == "clean_poster_bold":
            style = "bold_yellow_hook"  # Always showcase bespoke illustration!
    elif style != "clean_poster_bold":
        real_photo = fetch_unique_topic_photo(photo_query, used_urls, api_key=api_key, topic_text=topic_text)
        if real_photo is None:
            style = "clean_poster_bold"  # Never recycle old illustrations!

    if style == "high_contrast_dark":
        im = real_photo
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
        im = real_photo
        overlay = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        for y in range(400, 900):
            alpha = int(230 * ((y - 400) / 500.0))
            odraw.line([(0, y), (900, y)], fill=(15, 15, 15, alpha))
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
        im = real_photo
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

    elif style == "top_band_serif":
        im = real_photo
        overlay = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        odraw.rectangle([0, 0, 900, 315], fill=(252, 249, 244, 232))
        odraw.line([(0, 315), (900, 315)], fill=(224, 216, 204, 255), width=2)
        im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(im)
        f1 = fit_font(draw, lines[0], FONT_SERIF_BOLD, 44, 780, 28)
        f2 = fit_font(draw, lines[1], FONT_SERIF_BOLD, 48, 780, 30)
        f3 = fit_font(draw, lines[2], FONT_GOTHIC_BOLD, 44, 780, 28)
        draw.text((450, 80), lines[0], font=f1, fill=combo["theme"]["accent"], anchor="mm")
        draw.text((450, 156), lines[1], font=f2, fill="#111827", anchor="mm")
        draw.text((450, 232), lines[2], font=f3, fill="#374151", anchor="mm")

    elif style == "right_panel_split":
        im = Image.new("RGB", (900, 900), bg_hex)
        im.paste(real_photo.crop((210, 0, 690, 900)), (0, 0))
        draw = ImageDraw.Draw(im)
        f1 = fit_font(draw, lines[0], FONT_SERIF_BOLD, 38, 344, 24)
        f2 = fit_font(draw, lines[1], FONT_GOTHIC_BOLD, 40, 344, 24)
        f3 = fit_font(draw, lines[2], FONT_GOTHIC_BOLD, 40, 344, 24)
        draw.line([(516, 235), (606, 235)], fill=acc_hex, width=5)
        draw.text((516, 285), lines[0], font=f1, fill=acc_hex)
        draw.text((516, 375), lines[1], font=f2, fill=fg_hex)
        draw.text((516, 460), lines[2], font=f3, fill=fg_hex)

    elif style == "polaroid_frame":
        im = Image.new("RGB", (900, 900), "#FFFFFF")
        top_photo = real_photo.crop((0, 160, 900, 710)).resize((820, 500), Image.LANCZOS)
        im.paste(top_photo, (40, 40))
        draw = ImageDraw.Draw(im)
        draw.rectangle([40, 40, 860, 540], outline="#E5E7EB", width=2)
        f1 = fit_font(draw, lines[0], FONT_GOTHIC_BOLD, 42, 780, 26)
        f2 = fit_font(draw, lines[1], FONT_GOTHIC_BOLD, 46, 780, 28)
        f3 = fit_font(draw, lines[2], FONT_GOTHIC_BOLD, 44, 780, 28)
        draw.text((450, 610), lines[0], font=f1, fill=combo["theme"]["accent"], anchor="mm")
        draw.text((450, 690), lines[1], font=f2, fill="#111827", anchor="mm")
        draw.text((450, 770), lines[2], font=f3, fill="#374151", anchor="mm")

    else:  # split_editorial
        im = Image.new("RGB", (900, 900), bg_hex)
        im.paste(real_photo.crop((210, 0, 690, 900)), (420, 0))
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


def build_visual_infographic_image(vcard, combo, out_path):
    """Tight, zero-dead-whitespace editorial summary image with 3 rotating skins (no AI pill badges)."""
    title = strip_tags(vcard.get("title", "핵심 포인트 정리"))
    rows = (vcard.get("rows") or [])[:4]
    if not rows:
        return None

    theme = combo["theme"]
    skin = combo.get("card_skin", 0) % 3
    W = 900
    pad_x = 64
    pad_top = 56
    pad_bot = 52
    row_h = 98

    H = pad_top + 74 + len(rows) * row_h + pad_bot

    if skin == 0:  # Clean white editorial list
        bg_col, title_col, acc_col, text_col, div_col = "#FFFFFF", "#111827", theme["accent"], "#374151", "#E5E7EB"
    elif skin == 1:  # Warm paper magazine note
        bg_col, title_col, acc_col, text_col, div_col = "#FAF7F2", "#1C1917", theme["accent"], "#44403C", "#E6DEC8"
    else:  # Sleek dark card
        bg_hex, fg_hex, acc_hex, line_hex = combo["poster_palette"]
        if bg_hex == "#F7F3EC":
            bg_hex, fg_hex, acc_hex, line_hex = "#1E293B", "#F8FAFC", "#FDE047", "#334155"
        bg_col, title_col, acc_col, text_col, div_col = bg_hex, fg_hex, acc_hex, "#E2E8F0", line_hex

    im = Image.new("RGB", (W, H), bg_col)
    draw = ImageDraw.Draw(im)
    if skin == 0:
        draw.rectangle([0, 0, W - 1, H - 1], outline="#E5E7EB", width=2)
        draw.rectangle([0, 0, 10, H], fill=acc_col)
    elif skin == 1:
        draw.line([(pad_x, 28), (W - pad_x, 28)], fill=acc_col, width=3)
        draw.line([(pad_x, H - 28), (W - pad_x, H - 28)], fill=div_col, width=2)
    else:
        draw.rectangle([20, 20, W - 20, H - 20], outline=div_col, width=1)

    ft = fit_font(draw, title, FONT_GOTHIC_BOLD, 32, W - pad_x * 2, 23)
    draw.text((pad_x, pad_top), title, font=ft, fill=title_col)
    draw.line([(pad_x, pad_top + 52), (W - pad_x, pad_top + 52)], fill=div_col, width=2)

    y = pad_top + 74
    for idx, row in enumerate(rows, 1):
        left = strip_tags(row.get("left", f"{idx}"))
        right = strip_tags(row.get("right", ""))
        fl = fit_font(draw, f"{idx}. {left}", FONT_GOTHIC_BOLD, 24, W - pad_x * 2, 18)
        fr = fit_font(draw, right, FONT_GOTHIC_REG, 22, W - pad_x * 2, 17)
        draw.text((pad_x, y + 6), f"{idx}. {left}", font=fl, fill=acc_col)
        draw.text((pad_x, y + 44), right, font=fr, fill=text_col)
        if idx < len(rows):
            draw.line([(pad_x, y + row_h - 8), (W - pad_x, y + row_h - 8)], fill=div_col, width=1)
        y += row_h

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    im.save(out_path, optimize=True)
    return out_path


def build_takeaway_card_image(quote_text, combo, out_path):
    """Tight, auto-height editorial quote image (ZERO dead bottom space, 3 rotating skins)."""
    quote_text = strip_tags(quote_text)
    theme = combo["theme"]
    skin = combo.get("card_skin", 0) % 3
    W = 900

    tmp = Image.new("RGB", (W, 400), "#FFFFFF")
    tdraw = ImageDraw.Draw(tmp)
    font_path = FONT_SERIF_BOLD if skin in (0, 1) else FONT_GOTHIC_BOLD
    f_body = ImageFont.truetype(font_path, 34)
    wrapped = wrap_korean(tdraw, quote_text, f_body, 720)
    if len(wrapped) > 3:
        f_body = ImageFont.truetype(font_path, 28)
        wrapped = wrap_korean(tdraw, quote_text, f_body, 720)[:4]

    line_h = 50
    pad_y = 62
    H = pad_y * 2 + len(wrapped) * line_h

    if skin == 0:  # Minimal white book-quote with left accent line
        im = Image.new("RGB", (W, H), "#FFFFFF")
        draw = ImageDraw.Draw(im)
        draw.rectangle([0, 0, W - 1, H - 1], outline="#E5E7EB", width=2)
        draw.rectangle([52, pad_y - 6, 58, H - pad_y + 6], fill=theme["accent"])
        for idx, line in enumerate(wrapped):
            draw.text((86, pad_y + idx * line_h + 6), line, font=f_body, fill="#1F2937")
    elif skin == 1:  # Warm paper subtle top/bottom rules
        im = Image.new("RGB", (W, H), "#FAF7F2")
        draw = ImageDraw.Draw(im)
        draw.line([(80, 32), (W - 80, 32)], fill=theme["accent"], width=2)
        draw.line([(80, H - 32), (W - 80, H - 32)], fill="#DDD4C5", width=2)
        for idx, line in enumerate(wrapped):
            draw.text((W // 2, pad_y + idx * line_h + 22), line, font=f_body, fill="#1C1917", anchor="mm")
    else:  # Sleek dark editorial
        bg_hex, fg_hex, acc_hex, line_hex = combo["poster_palette"]
        if bg_hex == "#F7F3EC":
            bg_hex, fg_hex, acc_hex, line_hex = "#1E293B", "#F8FAFC", "#FDE047", "#334155"
        im = Image.new("RGB", (W, H), bg_hex)
        draw = ImageDraw.Draw(im)
        draw.rectangle([22, 22, W - 22, H - 22], outline=line_hex, width=1)
        for idx, line in enumerate(wrapped):
            draw.text((W // 2, pad_y + idx * line_h + 22), line, font=f_body, fill=fg_hex, anchor="mm")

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
    """Clean, natural human-blogger subheading (no flashy background boxes that break on paste)."""
    esc = html_lib.escape(strip_tags(title))
    col = theme["accent"] if theme["h3_style"] in ("top_rule", "soft_bar") else theme["text"]
    hr = f'<hr style="border:none; border-top:1px solid {theme["box_border"]}; margin:0 0 14px 0;">\n' if theme["h3_style"] == "top_rule" else ""
    return (
        f'<p><br></p>\n{hr}'
        f'<p style="font-size:{theme["h3_size"]}px; font-weight:bold; color:{col}; line-height:1.5; margin:0;">{esc}</p>\n'
        f'<p><br></p>'
    )


def render_highlight(text, theme):
    """Natural bold accent line instead of heavy table callout box."""
    clean_text = strip_tags(text)
    if not clean_text:
        return ""
    return (
        f'<p style="font-size:{theme["body_size"]+1}px; font-weight:bold; color:{theme["accent"]}; line-height:1.8; margin:0;">'
        f'{html_lib.escape(clean_text)}</p>\n<p><br></p>'
    )


def render_checklist(block, theme):
    """Clean human-style checklist using simple lines (never breaks in SmartEditor)."""
    title = strip_tags(block.get("title", "자가진단 체크리스트"))
    items = block.get("items", [])
    footer = strip_tags(block.get("footer", ""))
    out = [
        '<p><br></p>',
        f'<p style="font-size:{theme["h3_size"]-1}px; font-weight:bold; color:{theme["accent"]}; line-height:1.6; margin:0;">✔ {html_lib.escape(title)}</p>',
        '<p><br></p>',
    ]
    lines_html = "<br>".join(f'☐ {sanitize_inline(it)}' for it in items)
    out.append(f'<p style="font-size:{theme["body_size"]}px; line-height:2.0; color:{theme["text"]}; margin:0;">{lines_html}</p>')
    out.append('<p><br></p>')
    if footer:
        out.append(f'<p style="font-size:{theme["body_size"]}px; font-weight:bold; color:{theme["accent"]}; line-height:1.8; margin:0;">{html_lib.escape(footer)}</p>')
        out.append('<p><br></p>')
    return "\n".join(out)


def render_table(block, theme):
    headers = block.get("headers", ["항목", "흔한 실수", "바꾸는 한 끗"])
    rows = block.get("rows", [])
    if not rows:
        return ""
    h_cells = "".join(
        f'<th style="background:{theme["box_bg"]}; color:{theme["text"]}; padding:10px 12px; border:1px solid {theme["box_border"]}; text-align:left; font-weight:bold;">{html_lib.escape(strip_tags(h))}</th>'
        for h in headers[:3]
    )
    body_rows = []
    for idx, r in enumerate(rows[:5], 1):
        if isinstance(r, dict):
            vals = [r.get("col1") or r.get("situation") or f"항목 {idx}", r.get("col2") or r.get("before") or "", r.get("col3") or r.get("after") or ""]
        else:
            vals = list(r) + ["", "", ""]
        body_rows.append(
            f'<tr>'
            f'<td style="padding:10px 12px; border:1px solid {theme["box_border"]}; font-weight:bold; color:{theme["text"]}; width:24%;">{html_lib.escape(strip_tags(vals[0]) or f"항목 {idx}")}</td>'
            f'<td style="padding:10px 12px; border:1px solid {theme["box_border"]}; color:{theme["muted"]}; width:36%;">{html_lib.escape(strip_tags(vals[1]))}</td>'
            f'<td style="padding:10px 12px; border:1px solid {theme["box_border"]}; font-weight:bold; color:{theme["accent"]}; width:40%;">{html_lib.escape(strip_tags(vals[2]))}</td>'
            f'</tr>'
        )
    return (
        '<table style="width:100%; border-collapse:collapse; margin:0; font-size:15px; line-height:1.65;">'
        f'<tbody><tr>{h_cells}</tr>{"".join(body_rows)}</tbody></table>\n<p><br></p>'
    )


def render_qa_pair(block, theme):
    """Natural human Q&A style using bold colored Q line + clean blank-line paragraphs."""
    q = strip_tags(block.get("question", ""))
    paras = block.get("paragraphs", [])
    out = [
        '<p><br></p>',
        f'<p style="font-size:{theme["body_size"]+1.5}px; font-weight:bold; color:{theme["accent"]}; line-height:1.6; margin:0;">{html_lib.escape(q)}</p>',
        '<p><br></p>',
    ]
    for p_lines in paras:
        if isinstance(p_lines, str):
            p_lines = [p_lines]
        out.append(render_para_lines(p_lines, theme))
    return "\n".join(out)


def render_routine_step(block, theme):
    badge = strip_tags(block.get("time_badge", ""))
    title = strip_tags(block.get("title", ""))
    heading = f"{badge} — {title}" if badge else title
    paras = block.get("paragraphs", [])
    out = [render_h3(heading, theme)]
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
    n_imgs = len(body_imgs)
    if n_imgs == 1:
        img_positions[max(1, total_b // 2)] = body_imgs[0]
    elif n_imgs > 1:
        used_pos = set()
        for k, bimg in enumerate(body_imgs):
            frac = (k + 1) / float(n_imgs + 1)
            pos = max(1, min(total_b - 1, int(round(total_b * frac))))
            while pos in used_pos and pos < total_b - 1:
                pos += 1
            while pos in used_pos and pos > 0:
                pos -= 1
            used_pos.add(pos)
            img_positions[pos] = bimg

    rendered = []
    for idx, blk in enumerate(raw_blocks):
        btype = blk.get("type", "paragraph")
        if btype == "paragraph":
            rendered.append(render_para_lines(blk.get("lines", []), theme, muted=blk.get("muted", False)))
        elif btype == "subheading":
            rendered.append(render_h3(blk.get("text", ""), theme))
        elif btype in ("callout", "highlight"):
            rendered.append(render_highlight(blk.get("text", ""), theme))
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
    <span style="font-size:12px; color:#d6ccc2;">구조: <b>{arch}</b> · 말투: <b>{voice["label"]}</b> · 고유 이미지 {1 + len(body_imgs)}장 (중복 0%)</span>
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
    alert('✅ 본문 + 고유 이미지 {len(body_imgs)}장이 복사되었습니다! 스마트에디터에 Ctrl+V 후 썸네일 1장만 맨 위에 드래그하세요.');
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
    for folder in ("data", "generated", "queue"):
        if os.path.exists(os.path.join(REPO_ROOT, folder)):
            subprocess.run(["git", "add", folder], cwd=REPO_ROOT, check=True)
    diff = subprocess.run(["git", "diff", "--staged", "--quiet"], cwd=REPO_ROOT)
    if diff.returncode != 0:
        subprocess.run(["git", "commit", "-m", f"chore: deliver daily essays ({date_str})"], cwd=REPO_ROOT, check=True)
        subprocess.run(["git", "push"], cwd=REPO_ROOT, check=True)
        print("[GIT] Pushed updated queue/generated history.", flush=True)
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


def pop_queued_posts(count):
    """Return up to `count` unsent Antigravity-crafted posts from queue/*/meta.json (FIFO)."""
    if not os.path.isdir(QUEUE_DIR):
        return [], 0
    meta_files = sorted(glob.glob(os.path.join(QUEUE_DIR, "*", "meta.json")))
    unsent = []
    for mf in meta_files:
        try:
            with open(mf, "r", encoding="utf-8") as f:
                meta = json.load(f)
            if not meta.get("sent"):
                unsent.append((mf, meta))
        except Exception as e:
            print(f"[WARN] Bad queue meta {mf}: {e}", flush=True)
    picked = unsent[:count]
    remaining_after = max(0, len(unsent) - len(picked))
    return picked, remaining_after


def send_queued_set_to_telegram(bot_token, chat_id, idx, total, meta, folder, remaining_after):
    titles = [strip_tags(t) for t in meta.get("titles", [meta.get("topic", "오늘의 원고")])]
    title_block = "\n".join(f"{i}. {t}" for i, t in enumerate(titles[:3], 1))
    cat = meta.get("category", "관계·대화")
    pillar = meta.get("pillar", "3050 라이프")
    reminder = (
        f"\n\n🔔 대기열에 고퀄리티 원고가 {remaining_after}편 남았습니다. 안티그래비티에서 다음 주 원고를 보충해 주세요!"
        if remaining_after <= 2
        else ""
    )
    caption = (
        f"✨ [밍팁 고퀄리티 원고 {idx}/{total}] {pillar}\n"
        f"📂 카테고리: {cat} (주제: 일상·생각)\n\n"
        f"💡 추천 제목:\n{title_block}\n\n"
        f"✅ 1) 아래 HTML → 본문 복사→Ctrl+V\n"
        f"✅ 2) 이 썸네일 1장만 맨 위에 드래그{reminder}"
    )
    if len(caption) > 1000:
        caption = caption[:995] + "..."

    thumb_path = os.path.join(folder, meta.get("thumb_file", "01_thumb.jpg"))
    html_path = os.path.join(folder, meta.get("html_file", "post.html"))
    telegram_multipart(bot_token, "sendPhoto", {"chat_id": chat_id, "caption": caption}, "photo", thumb_path)
    time.sleep(1)
    telegram_multipart(
        bot_token,
        "sendDocument",
        {"chat_id": chat_id, "caption": f"📎 복붙용 HTML ({idx}/{total}) - {titles[0] if titles else ''}"},
        "document",
        html_path,
    )


def run(count=2, push_git=True, dry_run=False):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not dry_run and (not bot_token or not chat_id):
        raise RuntimeError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID env vars are required")

    date_str = kst_today_str()

    # 1) Queue-First: deliver pre-crafted Antigravity high-quality posts if available!
    queued_items, remaining_after = pop_queued_posts(count)
    delivered = 0
    for idx, (meta_path, meta) in enumerate(queued_items, 1):
        folder = os.path.dirname(meta_path)
        print(f"\n=== [QUEUE {idx}/{count}] Delivering: {meta.get('topic', meta_path)} ===", flush=True)
        if not dry_run:
            send_queued_set_to_telegram(bot_token, chat_id, idx, count, meta, folder, remaining_after)
            time.sleep(1.5)
        meta["sent"] = True
        meta["sent_date"] = date_str
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        delivered += 1

    # 2) Fallback: if queue had fewer than `count`, auto-generate the rest so you NEVER miss a day
    need_gen = count - delivered
    if need_gen <= 0:
        if push_git:
            git_commit_and_push(date_str)
        print("\nALL QUEUED POSTS DELIVERED!", flush=True)
        return

    if not api_key:
        raise RuntimeError("GEMINI_API_KEY env var is required for fallback generation")

    topics, selected, recent_titles = pick_topics(api_key, need_gen)
    rot = load_rotation()
    used_photos = load_used_photos()

    pending_sends = []
    for offset, topic_item in enumerate(selected, 1):
        idx = delivered + offset
        combo = pick_varied_combo(rot, topic_item)
        arch = combo["archetype"]
        print(f"\n=== [AUTO {idx}/{count}] [{topic_item['pillar']}] {topic_item['topic']} | arch={arch} | voice={combo['voice']['id']} ===", flush=True)
        post_data = generate_post_content(api_key, topic_item, combo, recent_titles)

        post_dir_rel = f"generated/{date_str}/{topic_item['id']}"
        post_dir_abs = os.path.join(REPO_ROOT, "generated", date_str, topic_item["id"])
        os.makedirs(post_dir_abs, exist_ok=True)

        p1 = os.path.join(post_dir_abs, "01_thumb.jpg")
        build_thumbnail_image(
            combo, post_data.get("thumb_lines", []), post_data.get("photo_query", ""),
            used_photos, p1, topic_id=topic_item["id"], api_key=api_key, topic_text=topic_item["topic"],
        )

        body_imgs = []
        b_queries = post_data.get("body_photo_queries") or []
        if isinstance(b_queries, str):
            b_queries = [b_queries]
        if not b_queries and post_data.get("photo_query"):
            b_queries = [post_data["photo_query"]]

        if b_queries:
            ph1 = fetch_unique_topic_photo(b_queries[0], used_photos, landscape=True, api_key=api_key, topic_text=topic_item["topic"])
            if ph1 is not None:
                p_ph1 = os.path.join(post_dir_abs, "02_photo1.jpg")
                ph1.save(p_ph1, quality=88, optimize=True)
                body_imgs.append(("photo1", "실사1", p_ph1, raw_url(f"{post_dir_rel}/02_photo1.jpg")))

        if post_data.get("visual_card"):
            p2 = os.path.join(post_dir_abs, "03_visual.png")
            built_v = build_visual_infographic_image(post_data.get("visual_card", {}), combo, p2)
            if built_v:
                body_imgs.append(("visual", "정리표", p2, raw_url(f"{post_dir_rel}/03_visual.png")))

        if len(b_queries) >= 2:
            ph2 = fetch_unique_topic_photo(b_queries[1], used_photos, landscape=True, api_key=api_key, topic_text=topic_item["topic"])
            if ph2 is not None:
                p_ph2 = os.path.join(post_dir_abs, "04_photo2.jpg")
                ph2.save(p_ph2, quality=88, optimize=True)
                body_imgs.append(("photo2", "실사2", p_ph2, raw_url(f"{post_dir_rel}/04_photo2.jpg")))

        p3 = os.path.join(post_dir_abs, "05_takeaway.png")
        quote = post_data.get("highlight_quote") or (post_data.get("titles", [""])[0])
        build_takeaway_card_image(quote, combo, p3)
        body_imgs.append(("takeaway", "한줄카드", p3, raw_url(f"{post_dir_rel}/05_takeaway.png")))

        slug = f"{date_str}_{slugify(topic_item['topic'])}"
        html_path = os.path.join(post_dir_abs, f"{slug}.html")
        build_post_html(date_str, slug, topic_item, post_data, combo, p1, body_imgs, html_path)

        topic_item["used"] = True
        topic_item["used_date"] = date_str
        recent_titles.append(topic_item["topic"])
        pending_sends.append((idx, topic_item, post_data, combo, p1, html_path))

    save_topics(topics)
    save_rotation(rot)
    save_used_photos(used_photos)

    if push_git:
        git_commit_and_push(date_str)

    if not dry_run:
        for idx, topic_item, post_data, combo, p1, html_path in pending_sends:
            print(f"  -> Sending [{idx}/{count}] to Telegram...", flush=True)
            send_post_set_to_telegram(bot_token, chat_id, idx, count, topic_item, post_data, combo, p1, html_path)
            time.sleep(1.5)
    print("\nALL DONE!", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=2)
    parser.add_argument("--no-push", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    run(count=args.count, push_git=not args.no_push, dry_run=args.dry_run)
