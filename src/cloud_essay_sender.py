# -*- coding: utf-8 -*-
"""
GitHub Actions 24시간 클라우드 실행용 '밍팁 노트 관계·대화' 자동 원고 생성 & 텔레그램 발송기.
네이버 저품질/템플릿화를 피하기 위해 매 글마다:
- 4가지 서로 다른 글 포맷 & 분량 (2,000~4,300자)
- 5가지 서로 다른 썸네일 레이아웃 & 폰트(명조/고딕)
- 5가지 서로 다른 본문 디자인 테마 & 글자 크기(15~17px)
- 유동적인 이미지 개수(2~3장) 및 다양한 화풍/카드 스킨
을 자동 조합하여 서로 완전히 다른 느낌의 원고 2편을 생성·발송합니다.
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

FORMATS = ["short_punchy", "deep_column", "before_after_table", "essay_letter"]
THUMB_STYLES = ["top_editorial", "bottom_card", "center_dark_magazine", "minimal_typo_poster", "split_left_panel"]
BODY_THEMES = [
    {
        "name": "warm_terracotta",
        "accent": "#8c5332",
        "text": "#2c241e",
        "muted": "#6b5b4e",
        "box_bg": "#faf6f0",
        "box_border": "#e7ddd0",
        "body_size": 16,
        "line_height": 1.9,
        "h3_size": 20,
        "h3_style": "left_bar",
    },
    {
        "name": "sage_underline",
        "accent": "#3f6212",
        "text": "#1f2937",
        "muted": "#52525b",
        "box_bg": "#f4f7f0",
        "box_border": "#d9e3cc",
        "body_size": 15.5,
        "line_height": 1.95,
        "h3_size": 19,
        "h3_style": "underline",
    },
    {
        "name": "navy_magazine",
        "accent": "#1e3a5f",
        "text": "#1e293b",
        "muted": "#64748b",
        "box_bg": "#f1f5f9",
        "box_border": "#cbd5e1",
        "body_size": 16.5,
        "line_height": 1.85,
        "h3_size": 21,
        "h3_style": "soft_bar",
    },
    {
        "name": "burgundy_book",
        "accent": "#7f1d1d",
        "text": "#292524",
        "muted": "#57534e",
        "box_bg": "#fdf4f4",
        "box_border": "#ead6d6",
        "body_size": 16,
        "line_height": 2.0,
        "h3_size": 19,
        "h3_style": "book_rule",
    },
    {
        "name": "charcoal_clean",
        "accent": "#18181b",
        "text": "#27272a",
        "muted": "#71717a",
        "box_bg": "#f4f4f5",
        "box_border": "#e4e4e7",
        "body_size": 15,
        "line_height": 1.9,
        "h3_size": 20,
        "h3_style": "minimal",
    },
]
POSTER_PALETTES = [
    ("#1B2A4A", "#FFFFFF", "#E6C78B", "#3A4F7A"),  # Deep Navy + Gold
    ("#243B32", "#F7F5F0", "#D9C39A", "#446357"),  # Forest Sage + Sand
    ("#262422", "#FAF8F5", "#E0A97B", "#4A4540"),  # Warm Charcoal + Terracotta
    ("#4A2535", "#FDF9FA", "#E8C3B0", "#734256"),  # Muted Plum + Rose Gold
    ("#F6F1E9", "#241E1A", "#8C5332", "#D9CCBC"),  # Warm Paper + Espresso
]


def find_fonts():
    gothic_bold_candidates = [
        "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
        "/usr/share/fonts/truetype/nanum/NanumBarunGothicBold.ttf",
        r"C:\Windows\Fonts\NanumGothicBold.ttf",
        r"C:\Windows\Fonts\malgunbd.ttf",
    ]
    gothic_reg_candidates = [
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        "/usr/share/fonts/truetype/nanum/NanumBarunGothic.ttf",
        r"C:\Windows\Fonts\NanumGothic.ttf",
        r"C:\Windows\Fonts\malgun.ttf",
    ]
    serif_bold_candidates = [
        "/usr/share/fonts/truetype/nanum/NanumMyeongjoBold.ttf",
        r"C:\Windows\Fonts\batang.ttc",
        r"C:\Windows\Fonts\NanumGothicBold.ttf",
    ]
    gb = next((p for p in gothic_bold_candidates if os.path.isfile(p)), None)
    gr = next((p for p in gothic_reg_candidates if os.path.isfile(p)), None)
    sb = next((p for p in serif_bold_candidates if os.path.isfile(p)), gb)
    if not gb or not gr:
        raise RuntimeError("Korean TTF fonts not found")
    return gb, gr, sb


FONT_GOTHIC_BOLD, FONT_GOTHIC_REG, FONT_SERIF_BOLD = find_fonts()


def kst_today_str():
    kst = datetime.timezone(datetime.timedelta(hours=9))
    return datetime.datetime.now(kst).strftime("%Y-%m-%d")


def http_json(url, payload, timeout=180):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def gemini_generate_json(api_key, prompt, temperature=0.85):
    last_err = None
    for model in TEXT_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
            },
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
네이버 블로그 30~50대 여성 독자가 홈피드에서 클릭할 만한 '인간관계·대화법·삶의 태도·자존감·가족 소통' 올타임 레전드 블로그 주제 15개를 새로 제안해주세요.

이미 사용한 주제 목록(절대 중복 금지):
{json.dumps(used_titles, ensure_ascii=False)}

5대 분야(pillar)를 골고루 섞어 JSON 배열로만 반환하세요:
- 만만하게 보이지 않는 대화법
- 인간관계 정리·거리두기
- 품격 있게 나이 드는 습관·말투
- 가족·부부·자녀 소통
- 자존감·마음관리

출력 JSON 스키마:
[
  {{"id": "auto-01", "pillar": "분야명", "topic": "클릭하고 싶은 구체적 주제", "angle": "핵심 전개 포인트 1줄"}}
]
"""
    new_items = gemini_generate_json(api_key, prompt, temperature=0.9)
    stamp = datetime.datetime.now().strftime("%m%d%H%M")
    for idx, item in enumerate(new_items, 1):
        if item.get("topic") and item["topic"] not in used_titles:
            topics.append(
                {
                    "id": f"auto-{stamp}-{idx:02d}",
                    "pillar": item.get("pillar", "만만하게 보이지 않는 대화법"),
                    "topic": item["topic"],
                    "angle": item.get("angle", ""),
                    "used": False,
                }
            )
    save_topics(topics)
    return topics


def pick_topics(api_key, count):
    topics = load_topics()
    topics = replenish_topics_if_needed(api_key, topics, count)
    unused = [t for t in topics if not t.get("used")]

    selected = []
    used_pillars = set()
    for item in unused:
        if len(selected) >= count:
            break
        if item["pillar"] not in used_pillars:
            selected.append(item)
            used_pillars.add(item["pillar"])
    for item in unused:
        if len(selected) >= count:
            break
        if item not in selected:
            selected.append(item)
    return topics, selected


def load_rotation():
    if os.path.isfile(STATE_PATH):
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            for k in ("thumb_idx", "scene_idx", "format_idx", "thumb_style_idx", "theme_idx", "poster_idx"):
                data.setdefault(k, 0)
            return data
    return {"thumb_idx": 0, "scene_idx": 0, "format_idx": 0, "thumb_style_idx": 0, "theme_idx": 0, "poster_idx": 0}


def save_rotation(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def pick_varied_combo(rot):
    thumbs = sorted(glob.glob(os.path.join(LIB_THUMBS_DIR, "*.jpg")))
    scenes = sorted(glob.glob(os.path.join(LIB_SCENES_DIR, "*.jpg")))
    if not thumbs or len(scenes) < 2:
        raise RuntimeError("Illustration library is missing files")

    fmt = FORMATS[rot["format_idx"] % len(FORMATS)]
    t_style = THUMB_STYLES[rot["thumb_style_idx"] % len(THUMB_STYLES)]
    theme = BODY_THEMES[rot["theme_idx"] % len(BODY_THEMES)]
    poster_palette = POSTER_PALETTES[rot["poster_idx"] % len(POSTER_PALETTES)]

    t_path = thumbs[rot["thumb_idx"] % len(thumbs)]
    s1_path = scenes[rot["scene_idx"] % len(scenes)]
    s2_path = scenes[(rot["scene_idx"] + 1) % len(scenes)]

    rot["format_idx"] = (rot["format_idx"] + 1) % len(FORMATS)
    rot["thumb_style_idx"] = (rot["thumb_style_idx"] + 1) % len(THUMB_STYLES)
    rot["theme_idx"] = (rot["theme_idx"] + 1) % len(BODY_THEMES)
    rot["poster_idx"] = (rot["poster_idx"] + 1) % len(POSTER_PALETTES)
    rot["thumb_idx"] = (rot["thumb_idx"] + 1) % len(thumbs)
    rot["scene_idx"] = (rot["scene_idx"] + 2) % len(scenes)

    return {
        "format": fmt,
        "thumb_style": t_style,
        "theme": theme,
        "poster_palette": poster_palette,
        "thumb_bg": t_path,
        "scene_1": s1_path,
        "scene_2": s2_path,
    }


def generate_post_content(api_key, topic_item, fmt):
    format_guides = {
        "short_punchy": """
[오늘의 글 포맷: 짧고 강렬한 사이다 에세이형 (공백 포함 2,000~2,500자)]
- 상투적인 "안녕하세요, 밍팁입니다" 인사말을 빼고, 바로 공감을 찌르는 구체적 장면이나 질문 1줄로 시작하세요.
- `why_section`은 생략(`null`)하고, 바로 핵심 포인트 3개(`main_points`, 각 4~5문단으로 속도감 있게)로 들어가세요.
- `bonus_section`도 생략(`null`)하고, 담백하고 여운 남는 마무리(`closing_section`, 3문단)로 깔끔하게 끝내세요.
- `comparison_rows`는 빈 배열 `[]`로 두세요.
""",
        "deep_column": """
[오늘의 글 포맷: 깊이 있는 심리·경험 칼럼형 (공백 포함 3,600~4,300자)]
- 자연스러운 개인 경험담 도입부(6~8문단) → `why_section`(심리적 배경 분석, 5~7문단) → `main_points` 3개(각 7~9문단, 실제 대사 예시와 현실 반응 포함) → `bonus_section`(말보다 중요한 2가지 태도, 4문단) → `closing_section`(4~5문단).
- `comparison_rows`는 빈 배열 `[]`로 두세요.
""",
        "before_after_table": """
[오늘의 글 포맷: Before/After 실전 비교표형 (공백 포함 2,600~3,200자)]
- 짧은 공감 도입부(4~5문단) → `why_section`(짧은 핵심 원인 3~4문단) → **`comparison_rows`에 정확히 3~4개의 실전 비교표 행**(흔히 하는 손해 보는 말/행동 vs 품격 있게 바꾸는 한마디)을 넣으세요!
- `main_points`는 3개(각 4~5문단으로 핵심만 명쾌하게)로 구성하고, `bonus_section`은 생략(`null`)하세요.
- `closing_section`은 3~4문단으로 단단하게 마무리하세요.
""",
        "essay_letter": """
[오늘의 글 포맷: 번호 없는 감성 수필·에세이형 (공백 포함 2,300~2,900자)]
- `1. 2. 3.` 같은 번호 매기기를 쓰지 마세요! 책 한 챕터 읽는 것처럼 자연스러운 수필 톤으로 작성하세요.
- 도입부(4~5문단) → `why_section`은 생략(`null`) → `main_points`는 **정확히 2개 또는 3개**의 서정적인 소제목(번호 없이, 예: `억지로 맞추던 모임을 내려놓았을 때`), `callout_quote`는 꼭 필요한 1곳에만 넣고 나머지는 빈 문자열 `""`로 두어 단조로움을 피하세요.
- `bonus_section` 생략(`null`), `comparison_rows`는 빈 배열 `[]`, 따뜻한 마무리(`closing_section`, 3~4문단).
""",
    }

    prompt = f"""
당신은 네이버 블로그 '밍팁 노트'의 운영자입니다.
30~50대 여성 독자가 네이버 홈피드에서 보고 공감하는 '관계·대화·삶의 태도' 글을 작성합니다.
저품질/기계적 반복을 피하기 위해 아래 지정된 포맷과 분량을 정확히 지키세요.

[오늘의 주제]
- 분야: {topic_item['pillar']}
- 주제: {topic_item['topic']}
- 전개 방향: {topic_item['angle']}

{format_guides[fmt]}

[공통 말투 및 금지 규칙]
1. 실제 사람이 쓴 것처럼 자연스러운 구어체(`~해요`, `~죠`, `~거든요`, `~더라고요`)를 쓰되, 매 글마다 도입 리듬과 표현이 겹치지 않게 생생하게 쓰세요.
2. 문단은 모바일 가독성을 위해 1~3문장 단위로 끊어 `paragraphs` 배열에 넣으세요.
3. **절대 금지**:
   - "여러분은 어떻게 생각하시나요? 댓글로 알려주세요", "공감과 이웃추가 부탁드립니다", "앞으로도 좋은 글로 찾아뵙겠습니다" 같은 상투적 댓글/공감/이웃추가 유도 문구는 **절대 넣지 마세요.**
   - 본문에 마크다운 기호(`**`, `###`, `- `)를 넣지 마세요. 강조할 단어만 가끔 `<strong>단어</strong>` 태그를 쓰세요.
4. `thumb_lines` (정확히 3줄): 썸네일용 굵은 제목 (1줄 12자 이내, 2줄 16자 이내, 3줄 15자 이내).
5. `highlight_quote`: 글에서 가장 울림 있는 1~2문장(35자 이내, 감성 글귀 카드 이미지 제작용).
6. `summary_card`: 요약 카드가 필요한 포맷에서 사용할 3줄 요약 데이터 (각 항목 간결하게).

반드시 아래 JSON 스키마로만 응답하세요:
{{
  "titles": ["추천 제목 1", "추천 제목 2", "추천 제목 3"],
  "thumb_lines": ["1줄", "2줄", "3줄"],
  "highlight_quote": "글에서 가장 울림 있는 핵심 한 문장",
  "intro_paragraphs": [
    {{"lines": ["문장1", "문장2"], "muted": false}}
  ],
  "why_section": null,
  "comparison_rows": [
    {{"situation": "상황", "before": "흔히 하는 말/반응", "after": "우아하게 바꾸는 한마디"}}
  ],
  "main_points": [
    {{
      "heading": "소제목",
      "callout_label": "",
      "callout_quote": "",
      "paragraphs": [{{"lines": ["문장1", "문장2"], "muted": false}}]
    }}
  ],
  "bonus_section": null,
  "closing_section": {{
    "heading": "마무리 소제목",
    "paragraphs": [{{"lines": ["문장1", "문장2"], "muted": false}}]
  }},
  "hashtags": ["#태그1", "#태그2", "#태그3", "#태그4", "#태그5", "#태그6", "#태그7", "#태그8"],
  "summary_card": {{
    "badge": "핵심 정리",
    "title_line1": "제목 1줄",
    "title_line2": "제목 2줄",
    "items": [
      {{"num": "01", "label": "포인트1", "quote": "핵심 문장1", "tip": "실천 팁1"}},
      {{"num": "02", "label": "포인트2", "quote": "핵심 문장2", "tip": "실천 팁2"}},
      {{"num": "03", "label": "포인트3", "quote": "핵심 문장3", "tip": "실천 팁3"}}
    ],
    "attitude_title": "함께 챙길 2가지",
    "attitude_1": "① ...",
    "attitude_2": "② ..."
  }}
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
    lines = []
    cur = ""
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


def build_thumbnail_image(combo, thumb_lines, out_path):
    style = combo["thumb_style"]
    bg_path = combo["thumb_bg"]
    lines = [l.strip() for l in (thumb_lines + ["", "", ""])[:3]]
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
        overlay = Image.new("RGBA", (900, 900), (18, 16, 15, 138))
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
        right_crop = right.crop((210, 0, 690, 900))  # 480x900
        im.paste(right_crop, (420, 0))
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
    """Minimalist 1-sentence editorial quote card (different look from summary card)."""
    bg_hex, fg_hex, acc_hex, line_hex = combo["poster_palette"]
    W, H = 900, 560
    im = Image.new("RGB", (W, H), bg_hex)
    draw = ImageDraw.Draw(im)
    draw.rounded_rectangle([32, 32, W - 32, H - 32], radius=20, outline=line_hex, width=2)

    f_mark = ImageFont.truetype(FONT_SERIF_BOLD, 72)
    draw.text((W // 2, 118), "“", font=f_mark, fill=acc_hex, anchor="mm")

    f_body = ImageFont.truetype(FONT_SERIF_BOLD, 36)
    wrapped = wrap_korean(draw, quote_text.strip(), f_body, 740)
    if len(wrapped) > 3:
        f_body = ImageFont.truetype(FONT_SERIF_BOLD, 30)
        wrapped = wrap_korean(draw, quote_text.strip(), f_body, 740)[:4]

    total_h = len(wrapped) * 54
    start_y = (H // 2) - (total_h // 2) + 20
    for idx, line in enumerate(wrapped):
        draw.text((W // 2, start_y + idx * 54), line, font=f_body, fill=fg_hex, anchor="mm")

    f_foot = ImageFont.truetype(FONT_GOTHIC_REG, 19)
    draw.text((W // 2, H - 68), "밍팁 노트", font=f_foot, fill=acc_hex, anchor="mm")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    im.save(out_path, optimize=True)
    return out_path


def build_summary_card_image(card, theme, out_path):
    W, H = 900, 1020
    bg = Image.new("RGB", (W, H), theme["box_bg"])
    draw = ImageDraw.Draw(bg)

    f_num = ImageFont.truetype(FONT_GOTHIC_BOLD, 22)
    f_sec = ImageFont.truetype(FONT_GOTHIC_BOLD, 23)
    f_foot = ImageFont.truetype(FONT_GOTHIC_REG, 19)

    draw.rounded_rectangle([28, 28, W - 28, H - 28], radius=22, fill="#FFFFFF", outline=theme["box_border"], width=2)

    t1 = card.get("title_line1", "")
    t2 = card.get("title_line2", "")
    ft1 = fit_font(draw, t1, FONT_GOTHIC_BOLD, 38, 770, 26)
    ft2 = fit_font(draw, t2, FONT_GOTHIC_BOLD, 38, 770, 26)
    draw.text((64, 86), t1, font=ft1, fill=theme["text"])
    draw.text((64, 140), t2, font=ft2, fill=theme["accent"])
    draw.line([(64, 208), (W - 64, 208)], fill=theme["box_border"], width=2)

    items = card.get("items", [])[:3]
    y = 236
    for idx, item in enumerate(items, 1):
        num = item.get("num", f"0{idx}")
        label = item.get("label", "")
        quote = item.get("quote", "")
        tip = item.get("tip", "")
        draw.rounded_rectangle([64, y, W - 64, y + 160], radius=14, fill=theme["box_bg"], outline=theme["box_border"], width=1)
        draw.rounded_rectangle([88, y + 22, 136, y + 54], radius=8, fill=theme["accent"])
        draw.text((112, y + 38), num, font=f_num, fill="#FFFFFF", anchor="mm")
        flabel = fit_font(draw, label, FONT_GOTHIC_BOLD, 23, 660, 18)
        fquote = fit_font(draw, quote, FONT_GOTHIC_BOLD, 27, 720, 20)
        ftip = fit_font(draw, "›  " + tip, FONT_GOTHIC_REG, 21, 720, 17)
        draw.text((152, y + 26), label, font=flabel, fill=theme["muted"])
        draw.text((88, y + 74), quote, font=fquote, fill=theme["text"])
        draw.text((88, y + 116), "›  " + tip, font=ftip, fill=theme["muted"])
        y += 180

    draw.rounded_rectangle([64, y + 10, W - 64, y + 166], radius=14, fill=theme["accent"])
    att_title = card.get("attitude_title", "함께 챙길 2가지")
    att1 = card.get("attitude_1", "")
    att2 = card.get("attitude_2", "")
    draw.text((92, y + 34), att_title, font=f_sec, fill="#FDE68A")
    fa1 = fit_font(draw, att1, FONT_GOTHIC_REG, 21, 720, 17)
    fa2 = fit_font(draw, att2, FONT_GOTHIC_REG, 21, 720, 17)
    draw.text((92, y + 80), att1, font=fa1, fill="#FFFFFF")
    draw.text((92, y + 116), att2, font=fa2, fill="#FFFFFF")

    draw.text((W // 2, H - 52), "밍팁 노트", font=f_foot, fill=theme["muted"], anchor="mm")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    bg.save(out_path, optimize=True)
    return out_path


def to_data_uri(path):
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else "image/png"
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def sanitize_inline(text):
    text = text.replace("**", "")
    parts = re.split(r"(<strong>.*?</strong>)", text)
    out = []
    for part in parts:
        if part.startswith("<strong>") and part.endswith("</strong>"):
            inner = html_lib.escape(part[8:-9])
            out.append(f"<strong>{inner}</strong>")
        else:
            out.append(html_lib.escape(part))
    return "".join(out)


def render_para(p_obj, theme):
    lines = p_obj.get("lines", []) if isinstance(p_obj, dict) else [str(p_obj)]
    muted = p_obj.get("muted", False) if isinstance(p_obj, dict) else False
    color = theme["muted"] if muted else theme["text"]
    body = "<br>".join(sanitize_inline(line) for line in lines if line.strip())
    return (
        f'<p style="font-size:{theme["body_size"]}px; line-height:{theme["line_height"]}; '
        f'color:{color}; margin:0;">{body}</p>\n<p><br></p>'
    )


def render_h3(title, theme):
    hs = theme["h3_style"]
    acc = theme["accent"]
    sz = theme["h3_size"]
    esc = html_lib.escape(title)
    if hs == "left_bar":
        st = f"font-size:{sz}px; font-weight:bold; color:{theme['text']}; border-left:5px solid {acc}; padding-left:12px; margin:0; line-height:1.5;"
    elif hs == "underline":
        st = f"font-size:{sz}px; font-weight:bold; color:{acc}; border-bottom:2px solid {theme['box_border']}; padding-bottom:8px; margin:0; line-height:1.5;"
    elif hs == "soft_bar":
        st = f"font-size:{sz}px; font-weight:bold; color:{acc}; background:{theme['box_bg']}; padding:10px 14px; border-radius:6px; margin:0; line-height:1.5;"
    elif hs == "book_rule":
        st = f"font-size:{sz}px; font-weight:bold; color:{theme['text']}; border-top:1px solid {theme['box_border']}; border-bottom:1px solid {theme['box_border']}; padding:10px 4px; margin:0; line-height:1.5;"
    else:
        st = f"font-size:{sz}px; font-weight:bold; color:{theme['text']}; margin:0; line-height:1.5;"
    return f'<p><br></p>\n<h3 style="{st}">{esc}</h3>\n<p><br></p>'


def render_callout(label, quote, theme):
    label_html = (
        f'<span style="font-size:13px; color:{theme["accent"]}; font-weight:bold;">{html_lib.escape(label)}</span><br>'
        if label
        else ""
    )
    return (
        '<table style="width:100%; border-collapse:collapse; margin:0;">'
        "<tbody><tr>"
        f'<td style="background:{theme["box_bg"]}; border:1px solid {theme["box_border"]}; border-left:4px solid {theme["accent"]}; padding:15px 18px; line-height:1.7;">'
        f'{label_html}<strong style="font-size:{theme["body_size"]+1.5}px; color:{theme["text"]};">{html_lib.escape(quote)}</strong>'
        "</td></tr></tbody></table>\n<p><br></p>"
    )


def render_comparison_table(rows, theme):
    if not rows:
        return ""
    tr_html = [
        f'<tr>'
        f'<th style="background:{theme["accent"]}; color:#fff; padding:10px 12px; border:1px solid {theme["box_border"]}; text-align:left; width:22%;">상황</th>'
        f'<th style="background:{theme["box_bg"]}; color:{theme["muted"]}; padding:10px 12px; border:1px solid {theme["box_border"]}; text-align:left; width:36%;">피해야 할 반응</th>'
        f'<th style="background:{theme["box_bg"]}; color:{theme["accent"]}; padding:10px 12px; border:1px solid {theme["box_border"]}; text-align:left; width:42%;">분위기 바꾸는 한마디</th>'
        f'</tr>'
    ]
    for r in rows[:4]:
        tr_html.append(
            f'<tr>'
            f'<td style="padding:11px 12px; border:1px solid {theme["box_border"]}; font-weight:bold; color:{theme["text"]};">{html_lib.escape(r.get("situation", ""))}</td>'
            f'<td style="padding:11px 12px; border:1px solid {theme["box_border"]}; color:{theme["muted"]};">{html_lib.escape(r.get("before", ""))}</td>'
            f'<td style="padding:11px 12px; border:1px solid {theme["box_border"]}; font-weight:bold; color:{theme["accent"]};">{html_lib.escape(r.get("after", ""))}</td>'
            f'</tr>'
        )
    return (
        '<table style="width:100%; border-collapse:collapse; margin:0; font-size:15px; line-height:1.65;">'
        f'<tbody>{"".join(tr_html)}</tbody></table>\n<p><br></p>'
    )


def render_img(url, alt_text, width=640):
    return (
        f'<p style="text-align:center; margin:0;">'
        f'<img src="{url}" alt="{html_lib.escape(alt_text)}" style="max-width:100%; width:{width}px; height:auto; border-radius:12px; border:1px solid #ece4da;">'
        "</p>\n<p><br></p>"
    )


def build_post_html(date_str, slug, post_data, combo, thumb_path, body_imgs, out_html_path):
    """
    body_imgs: list of tuples (slot_key, label, local_path, remote_url)
    """
    theme = combo["theme"]
    fmt = combo["format"]
    d_thumb = to_data_uri(thumb_path)
    titles = post_data.get("titles", ["오늘의 관계·대화 원고"])
    main_title = titles[0]

    img_map = {k: (lp, ru) for k, _, lp, ru in body_imgs}
    blocks = []

    for para in post_data.get("intro_paragraphs", []):
        blocks.append(render_para(para, theme))

    why = post_data.get("why_section")
    if isinstance(why, dict) and why.get("heading"):
        blocks.append(render_h3(why["heading"], theme))
        for para in why.get("paragraphs", []):
            blocks.append(render_para(para, theme))

    if fmt == "before_after_table" and post_data.get("comparison_rows"):
        blocks.append(render_comparison_table(post_data["comparison_rows"], theme))

    main_points = post_data.get("main_points", [])
    for idx, pt in enumerate(main_points):
        if pt.get("heading"):
            blocks.append(render_h3(pt["heading"], theme))
        if pt.get("callout_quote"):
            blocks.append(render_callout(pt.get("callout_label", ""), pt["callout_quote"], theme))
        if idx == 0 and "scene1" in img_map:
            blocks.append(render_img(img_map["scene1"][1], f"{main_title} 본문 이미지 1"))
        elif idx == 1 and "scene2" in img_map and len(main_points) <= 2:
            blocks.append(render_img(img_map["scene2"][1], f"{main_title} 본문 이미지 2"))
        elif idx == 2 and "scene2" in img_map:
            blocks.append(render_img(img_map["scene2"][1], f"{main_title} 본문 이미지 2"))
        for para in pt.get("paragraphs", []):
            blocks.append(render_para(para, theme))

    bonus = post_data.get("bonus_section")
    if isinstance(bonus, dict) and bonus.get("heading"):
        blocks.append(render_h3(bonus["heading"], theme))
        for para in bonus.get("paragraphs", []):
            blocks.append(render_para(para, theme))

    if "card" in img_map:
        blocks.append(render_img(img_map["card"][1], f"{main_title} 핵심 카드"))

    closing = post_data.get("closing_section")
    if isinstance(closing, dict):
        if closing.get("heading"):
            blocks.append(render_h3(closing["heading"], theme))
        for para in closing.get("paragraphs", []):
            blocks.append(render_para(para, theme))

    tags = " ".join(post_data.get("hashtags", []))
    blocks.append(f'<p style="font-size:14px; color:{theme["muted"]}; line-height:1.8; margin:0;">{html_lib.escape(tags)}</p>')

    body_html = "\n".join(blocks)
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
    <strong>📝 밍팁 노트 · 관계/대화 ({date_str})</strong><br>
    <span style="font-size:12px; color:#d6ccc2;">포맷: <b>{fmt}</b> · 썸네일: <b>{combo["thumb_style"]}</b> · 테마: <b>{theme["name"]}</b> ({theme["body_size"]}px)</span>
  </div>
  <div class="btn-group">
    {"".join(dl_buttons)}
  </div>
</div>

<div class="paper">
  <div class="meta-box">
    <div style="margin-bottom:10px; padding-bottom:10px; border-bottom:1px solid {theme["box_border"]};">
      <strong>📂 발행 카테고리 :</strong>
      <span style="background:{theme["accent"]}; color:#fff; padding:4px 10px; border-radius:6px; font-weight:bold; font-size:13px; margin-left:6px;">관계·대화</span>
      <span style="font-size:13px; color:{theme["muted"]}; margin-left:8px;">(주제 설정: <b>일상·생각</b>)</span>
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
    body.extend(
        f'Content-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n'.encode("utf-8")
    )
    body.extend(f"Content-Type: {mime}\r\n\r\n".encode("utf-8"))
    body.extend(file_bytes)
    body.extend(b"\r\n")
    body.extend(f"--{boundary}--\r\n".encode("utf-8"))

    url = f"https://api.telegram.org/bot{bot_token}/{method}"
    req = urllib.request.Request(
        url,
        data=bytes(body),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    if not res.get("ok"):
        raise RuntimeError(f"Telegram {method} failed: {res}")
    return res


def send_post_set_to_telegram(bot_token, chat_id, idx, total, post_data, combo, thumb_path, html_path):
    titles = post_data.get("titles", [])
    title_block = "\n".join(f"{i}. {t}" for i, t in enumerate(titles[:3], 1))
    caption = (
        f"📝 [밍팁 관계·대화 원고 {idx}/{total}]\n"
        f"🎨 스타일: {combo['format']} / {combo['thumb_style']}\n"
        f"📂 카테고리: 관계·대화 (주제: 일상·생각)\n\n"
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
    topics, selected = pick_topics(api_key, count)
    rot = load_rotation()

    pending_sends = []
    for idx, topic_item in enumerate(selected, 1):
        combo = pick_varied_combo(rot)
        fmt = combo["format"]
        print(
            f"\n=== [{idx}/{len(selected)}] {topic_item['topic']} | fmt={fmt} | thumb={combo['thumb_style']} | theme={combo['theme']['name']} ===",
            flush=True,
        )
        post_data = generate_post_content(api_key, topic_item, fmt)

        post_dir_rel = f"generated/{date_str}/{topic_item['id']}"
        post_dir_abs = os.path.join(REPO_ROOT, "generated", date_str, topic_item["id"])
        os.makedirs(post_dir_abs, exist_ok=True)

        p1 = os.path.join(post_dir_abs, "01.jpg")
        build_thumbnail_image(combo, post_data.get("thumb_lines", []), p1)

        # Vary body image count & card type by format so posts never look templated
        body_imgs = []
        s1 = combo["scene_1"]
        s2 = combo["scene_2"]
        body_imgs.append(("scene1", "이미지1", s1, raw_url(f"library/scenes/{os.path.basename(s1)}")))

        if fmt in ("deep_column", "essay_letter"):
            body_imgs.append(("scene2", "이미지2", s2, raw_url(f"library/scenes/{os.path.basename(s2)}")))

        if fmt == "deep_column":
            p_card = os.path.join(post_dir_abs, "card.png")
            build_summary_card_image(post_data.get("summary_card", {}), combo["theme"], p_card)
            body_imgs.append(("card", "요약카드", p_card, raw_url(f"{post_dir_rel}/card.png")))
        elif fmt in ("short_punchy", "before_after_table"):
            p_card = os.path.join(post_dir_abs, "quote.png")
            quote = post_data.get("highlight_quote") or (post_data.get("titles", [""])[0])
            build_quote_card_image(quote, combo, p_card)
            body_imgs.append(("card", "글귀카드", p_card, raw_url(f"{post_dir_rel}/quote.png")))

        slug = f"{date_str}_{slugify(topic_item['topic'])}"
        html_path = os.path.join(post_dir_abs, f"{slug}.html")
        build_post_html(date_str, slug, post_data, combo, p1, body_imgs, html_path)

        topic_item["used"] = True
        topic_item["used_date"] = date_str
        pending_sends.append((idx, post_data, combo, p1, html_path))

    save_topics(topics)
    save_rotation(rot)

    if push_git:
        git_commit_and_push(date_str)

    if not dry_run:
        for idx, post_data, combo, p1, html_path in pending_sends:
            print(f"  -> Sending [{idx}/{len(pending_sends)}] to Telegram...", flush=True)
            send_post_set_to_telegram(bot_token, chat_id, idx, len(pending_sends), post_data, combo, p1, html_path)
            time.sleep(1.5)
    print("\nALL DONE!", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=2)
    parser.add_argument("--no-push", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    run(count=args.count, push_git=not args.no_push, dry_run=args.dry_run)
