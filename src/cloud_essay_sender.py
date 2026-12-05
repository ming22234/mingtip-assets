# -*- coding: utf-8 -*-
"""
GitHub Actions 24시간 클라우드 실행용 '밍팁 노트 관계·대화' 자동 원고 생성 & 텔레그램 발송기.
PC가 꺼져 있어도 매일 KST 08:30에 2편을 생성하고,
각 편마다 [썸네일 이미지 + 스마트에디터 복붙 HTML] 세트로 텔레그램에 발송합니다.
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
import sys
import time
import urllib.request
import uuid

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TOPICS_PATH = os.path.join(REPO_ROOT, "data", "essay_topics.json")
STATE_PATH = os.path.join(REPO_ROOT, "data", "asset_rotation.json")
LIB_THUMBS_DIR = os.path.join(REPO_ROOT, "library", "thumbs")
LIB_SCENES_DIR = os.path.join(REPO_ROOT, "library", "scenes")
GEN_DIR = os.path.join(REPO_ROOT, "generated")
REPO_SLUG = "ming22234/mingtip-assets"
BRANCH = "main"

TEXT_MODELS = [
    "gemini-3-flash-preview",
    "gemini-3.1-flash-lite-preview",
    "gemini-3.1-pro-preview",
]


def find_fonts():
    candidates = [
        ("/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf", "/usr/share/fonts/truetype/nanum/NanumGothic.ttf"),
        ("/usr/share/fonts/truetype/nanum/NanumBarunGothicBold.ttf", "/usr/share/fonts/truetype/nanum/NanumBarunGothic.ttf"),
        (r"C:\Windows\Fonts\NanumGothicBold.ttf", r"C:\Windows\Fonts\NanumGothic.ttf"),
        (r"C:\Windows\Fonts\malgunbd.ttf", r"C:\Windows\Fonts\malgun.ttf"),
    ]
    for bold, reg in candidates:
        if os.path.isfile(bold) and os.path.isfile(reg):
            return bold, reg
    raise RuntimeError("Korean TTF fonts not found (install fonts-nanum)")


FONT_BOLD, FONT_REG = find_fonts()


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


def gemini_generate_json(api_key, prompt, temperature=0.8):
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
            return json.load(f)
    return {"thumb_idx": 0, "scene_idx": 0}


def save_rotation(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def pick_library_assets(rot):
    thumbs = sorted(glob.glob(os.path.join(LIB_THUMBS_DIR, "*.jpg")))
    scenes = sorted(glob.glob(os.path.join(LIB_SCENES_DIR, "*.jpg")))
    if not thumbs or len(scenes) < 2:
        raise RuntimeError("Illustration library is missing files")

    t_path = thumbs[rot["thumb_idx"] % len(thumbs)]
    s1_path = scenes[rot["scene_idx"] % len(scenes)]
    s2_path = scenes[(rot["scene_idx"] + 1) % len(scenes)]

    rot["thumb_idx"] = (rot["thumb_idx"] + 1) % len(thumbs)
    rot["scene_idx"] = (rot["scene_idx"] + 2) % len(scenes)
    return t_path, s1_path, s2_path


def generate_post_content(api_key, topic_item):
    prompt = f"""
당신은 네이버 블로그 '밍팁 노트'의 운영자(밍팁)입니다.
30~50대 여성 독자들이 네이버 모바일 홈피드에서 보고 깊이 공감하고 저장하게 만드는 '관계·대화·삶의 태도' 에세이형 블로그 원고를 작성하세요.

[오늘의 주제]
- 분야: {topic_item['pillar']}
- 주제: {topic_item['topic']}
- 전개 방향: {topic_item['angle']}

[필수 말투 및 구성 규칙]
1. 실제 네이버 인기 관계·에세이 블로거의 따뜻하고 자연스러운 구어체(`~해요`, `~죠`, `~거든요`, `~더라고요`)로 작성하세요. AI 번역투나 딱딱한 보고서/교과서 문체는 절대 금지입니다.
2. 전체 본문 분량은 공백 포함 약 **3,400~4,100자**로 충실하고 몰입감 있게 작성하세요.
3. 문단은 모바일 가독성을 위해 **1~3문장(2~4줄)** 단위로 짧게 끊어서 문자열 배열(`paragraphs`)로 구성하세요.
4. 도입부(`intro_paragraphs`, 7~9문단): `안녕하세요, 밍팁입니다 :)`로 가볍게 인사한 뒤, 30~50대 여성이 모임·직장·가족 자리에서 실제로 겪고 집에 와서 곱씹어본 적 있는 생생한 일상 장면과 내 경험담으로 시작하세요.
5. 심리/원인 파트(`why_section`, 6~8문단): 왜 이런 일이 반복되는지 공감 가는 현실 심리를 풀어주세요.
6. 핵심 실전 파트(`main_points`, 정확히 3개):
   - 각 포인트마다 `heading`(예: `1. 농담인 척 깎아내릴 때`), `callout_label`(예: `분위기를 바꾸는 한마디` 또는 `기억해 둘 기준`), `callout_quote`(실제로 바로 써먹을 수 있는 핵심 대사 또는 문장), `paragraphs`(8~10문단: 실제 상황 대사 예시 → 흔히 하는 실수 → 구체적인 대처/말투/표정/호흡 요령 → 상대방의 현실 반응)를 풍부하게 작성하세요.
7. 보너스 태도/습관 파트(`bonus_section`, 4~5문단): 말보다 먼저 챙길 작은 태도/습관 2가지를 `첫째,`, `둘째,`로 정리하세요.
8. 마무리 파트(`closing_section`, 4~5문단): 따뜻한 위로와 "오늘 딱 한 가지만 마음속에 저장해 두세요" 식의 자연스러운 응원으로 끝내세요.
9. **절대 금지**:
   - "여러분은 어떻게 생각하시나요? 댓글로 알려주세요", "공감과 이웃추가 부탁드립니다", "앞으로도 좋은 글로 찾아뵙겠습니다" 같은 상투적 댓글/공감/이웃추가 유도 문구는 **절대 쓰지 마세요.**
   - 본문 텍스트 안에 마크다운 기호(`**`, `###`, `- `)를 쓰지 마세요. 강조가 필요한 단어만 `<strong>단어</strong>` 태그를 가끔(문단당 0~1회) 사용하세요.
10. 썸네일 문구(`thumb_lines`, 정확히 3줄):
   - 1줄: 강렬한 따옴표 후킹(공백 포함 13자 이내, 예: `“더는 변명하지 마세요”`)
   - 2줄: 핵심 상황(공백 포함 18자 이내, 예: `은근히 무시하는 사람 입 다물게 하는`)
   - 3줄: 결과/숫자(공백 포함 16자 이내, 예: `분위기 바꾸는 한마디 3가지`)
11. 요약 카드 데이터(`summary_card`):
   - `badge`: 10자 이내 (예: `관계 · 대화 요약`)
   - `title_line1`: 15자 이내
   - `title_line2`: 15자 이내
   - `items`: 정확히 3개 (`num`: `"01"`..`"03"`, `label`: 14자 이내, `quote`: 28자 이내, `tip`: 26자 이내)
   - `attitude_title`: 18자 이내
   - `attitude_1`: 28자 이내 (`① ...`)
   - `attitude_2`: 28자 이내 (`② ...`)

반드시 아래 JSON 스키마로만 응답하세요:
{{
  "titles": ["추천 제목 1 (가장 후킹력 높은 홈피드형)", "추천 제목 2", "추천 제목 3"],
  "thumb_lines": ["1줄", "2줄", "3줄"],
  "intro_paragraphs": [
    {{"lines": ["문장1", "문장2"], "muted": false}}
  ],
  "why_section": {{
    "heading": "왜 ~할까?",
    "paragraphs": [{{"lines": ["문장1", "문장2"], "muted": false}}]
  }},
  "main_points": [
    {{
      "heading": "1. ...",
      "callout_label": "분위기를 바꾸는 한마디",
      "callout_quote": "“...”",
      "paragraphs": [{{"lines": ["문장1", "문장2"], "muted": false}}]
    }}
  ],
  "bonus_section": {{
    "heading": "보너스 팁 : ...",
    "paragraphs": [{{"lines": ["문장1", "문장2"], "muted": false}}]
  }},
  "closing_section": {{
    "heading": "마무리 소제목",
    "paragraphs": [{{"lines": ["문장1", "문장2"], "muted": false}}]
  }},
  "hashtags": ["#태그1", "#태그2", "#태그3", "#태그4", "#태그5", "#태그6", "#태그7", "#태그8", "#태그9", "#태그10"],
  "summary_card": {{
    "badge": "관계 · 대화 요약",
    "title_line1": "제목 1줄",
    "title_line2": "제목 2줄",
    "items": [
      {{"num": "01", "label": "상황1", "quote": "핵심 문장1", "tip": "실천 팁1"}},
      {{"num": "02", "label": "상황2", "quote": "핵심 문장2", "tip": "실천 팁2"}},
      {{"num": "03", "label": "상황3", "quote": "핵심 문장3", "tip": "실천 팁3"}}
    ],
    "attitude_title": "말보다 먼저 챙길 2가지 태도",
    "attitude_1": "① ...",
    "attitude_2": "② ..."
  }}
}}
"""
    return gemini_generate_json(api_key, prompt, temperature=0.8)


def fit_font(draw, text, font_path, start_size, max_width, min_size=20):
    size = start_size
    while size >= min_size:
        font = ImageFont.truetype(font_path, size)
        bbox = draw.textbbox((0, 0), text, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            return font
        size -= 2
    return ImageFont.truetype(font_path, min_size)


def build_thumbnail_image(bg_path, thumb_lines, out_path):
    im = Image.open(bg_path).convert("RGB").resize((900, 900), Image.LANCZOS)
    overlay = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    for y in range(300):
        alpha = int(215 * max(0.0, 1.0 - (y / 300.0) ** 1.6))
        odraw.line([(0, y), (900, y)], fill=(250, 244, 235, alpha))
    im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(im)

    lines = (thumb_lines + ["", "", ""])[:3]
    f1 = fit_font(draw, lines[0], FONT_BOLD, 48, 820, 32)
    f2 = fit_font(draw, lines[1], FONT_BOLD, 44, 820, 30)
    f3 = fit_font(draw, lines[2], FONT_BOLD, 48, 820, 32)

    draw.text((450, 82), lines[0], font=f1, fill="#8C5332", anchor="mm")
    draw.text((450, 152), lines[1], font=f2, fill="#2A211B", anchor="mm")
    draw.text((450, 222), lines[2], font=f3, fill="#2A211B", anchor="mm")

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    im.save(out_path, quality=90, optimize=True)
    return out_path


def build_summary_card_image(card, out_path):
    W, H = 900, 1040
    bg = Image.new("RGB", (W, H), "#FAF6F0")
    draw = ImageDraw.Draw(bg)

    f_tag = ImageFont.truetype(FONT_BOLD, 22)
    f_num = ImageFont.truetype(FONT_BOLD, 22)
    f_sec = ImageFont.truetype(FONT_BOLD, 23)
    f_foot = ImageFont.truetype(FONT_REG, 19)

    draw.rounded_rectangle([28, 28, W - 28, H - 28], radius=24, fill="#FFFFFF", outline="#E7DDD0", width=2)

    badge = card.get("badge", "관계 · 대화 요약")
    draw.rounded_rectangle([64, 62, 286, 104], radius=21, fill="#EFE6DA")
    draw.text((175, 83), badge, font=f_tag, fill="#8C5332", anchor="mm")

    t1 = card.get("title_line1", "")
    t2 = card.get("title_line2", "")
    ft1 = fit_font(draw, t1, FONT_BOLD, 38, 770, 26)
    ft2 = fit_font(draw, t2, FONT_BOLD, 38, 770, 26)
    draw.text((64, 130), t1, font=ft1, fill="#2C241E")
    draw.text((64, 182), t2, font=ft2, fill="#8C5332")
    draw.line([(64, 246), (W - 64, 246)], fill="#EAE0D5", width=2)

    items = card.get("items", [])[:3]
    y = 274
    for idx, item in enumerate(items, 1):
        num = item.get("num", f"0{idx}")
        label = item.get("label", "")
        quote = item.get("quote", "")
        tip = item.get("tip", "")
        draw.rounded_rectangle([64, y, W - 64, y + 156], radius=16, fill="#FAF6F0", outline="#E8DEC9", width=1)
        draw.rounded_rectangle([88, y + 22, 136, y + 54], radius=8, fill="#8C5332")
        draw.text((112, y + 38), num, font=f_num, fill="#FFFFFF", anchor="mm")
        flabel = fit_font(draw, label, FONT_BOLD, 23, 660, 18)
        fquote = fit_font(draw, quote, FONT_BOLD, 27, 720, 20)
        ftip = fit_font(draw, "›  " + tip, FONT_REG, 21, 720, 17)
        draw.text((152, y + 26), label, font=flabel, fill="#6B5B4E")
        draw.text((88, y + 72), quote, font=fquote, fill="#231C17")
        draw.text((88, y + 114), "›  " + tip, font=ftip, fill="#7A6A5C")
        y += 176

    draw.rounded_rectangle([64, y + 10, W - 64, y + 168], radius=16, fill="#2C241E")
    att_title = card.get("attitude_title", "함께 챙길 2가지 태도")
    att1 = card.get("attitude_1", "")
    att2 = card.get("attitude_2", "")
    draw.text((92, y + 36), att_title, font=f_sec, fill="#E6C9A8")
    fa1 = fit_font(draw, att1, FONT_REG, 21, 720, 17)
    fa2 = fit_font(draw, att2, FONT_REG, 21, 720, 17)
    draw.text((92, y + 82), att1, font=fa1, fill="#F5EFE6")
    draw.text((92, y + 118), att2, font=fa2, fill="#F5EFE6")

    draw.text((W // 2, H - 52), "밍팁 노트  |  일상을 단단하게 채우는 관계의 지혜", font=f_foot, fill="#9C8C7E", anchor="mm")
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


def render_para(p_obj):
    lines = p_obj.get("lines", []) if isinstance(p_obj, dict) else [str(p_obj)]
    muted = p_obj.get("muted", False) if isinstance(p_obj, dict) else False
    color = "#6b5b4e" if muted else "#2c241e"
    body = "<br>".join(sanitize_inline(line) for line in lines if line.strip())
    return f'<p style="font-size:16px; line-height:1.9; color:{color}; margin:0;">{body}</p>\n<p><br></p>'


def render_h3(title):
    return (
        '<p><br></p>\n'
        f'<h3 style="font-size:20px; font-weight:bold; color:#2c241e; border-left:5px solid #8c5332; padding-left:12px; margin:0; line-height:1.5;">{html_lib.escape(title)}</h3>\n'
        '<p><br></p>'
    )


def render_callout(label, quote):
    label_html = f'<span style="font-size:13px; color:#8c5332; font-weight:bold;">{html_lib.escape(label)}</span><br>' if label else ""
    return (
        '<table style="width:100%; border-collapse:collapse; margin:0;">'
        '<tbody><tr>'
        '<td style="background:#faf6f0; border:1px solid #e7ddd0; border-left:4px solid #8c5332; padding:16px 20px; line-height:1.7;">'
        f'{label_html}<strong style="font-size:18px; color:#2c241e;">{html_lib.escape(quote)}</strong>'
        '</td></tr></tbody></table>\n'
        '<p><br></p>'
    )


def render_img(url, alt_text, width=640):
    return (
        f'<p style="text-align:center; margin:0;">'
        f'<img src="{url}" alt="{html_lib.escape(alt_text)}" style="max-width:100%; width:{width}px; height:auto; border-radius:14px; border:1px solid #ece4da;">'
        '</p>\n<p><br></p>'
    )


def build_post_html(date_str, slug, post_data, local_imgs, remote_urls, out_html_path):
    p1, p2, p3, p4 = local_imgs
    _, u2, u3, u4 = remote_urls
    d1, d2, d3, d4 = to_data_uri(p1), to_data_uri(p2), to_data_uri(p3), to_data_uri(p4)

    titles = post_data.get("titles", ["오늘의 관계·대화 원고"])
    main_title = titles[0]

    blocks = []
    for para in post_data.get("intro_paragraphs", []):
        blocks.append(render_para(para))

    why = post_data.get("why_section", {})
    if why.get("heading"):
        blocks.append(render_h3(why["heading"]))
    for para in why.get("paragraphs", []):
        blocks.append(render_para(para))

    for idx, pt in enumerate(post_data.get("main_points", [])):
        if pt.get("heading"):
            blocks.append(render_h3(pt["heading"]))
        if pt.get("callout_quote"):
            blocks.append(render_callout(pt.get("callout_label", ""), pt["callout_quote"]))
        if idx == 0:
            blocks.append(render_img(u2, f"{main_title} 본문 삽화 1"))
        elif idx == 2:
            blocks.append(render_img(u3, f"{main_title} 본문 삽화 2"))
        for para in pt.get("paragraphs", []):
            blocks.append(render_para(para))

    bonus = post_data.get("bonus_section", {})
    if bonus.get("heading"):
        blocks.append(render_h3(bonus["heading"]))
    for para in bonus.get("paragraphs", []):
        blocks.append(render_para(para))
    blocks.append(render_img(u4, f"{main_title} 핵심 요약 카드"))

    closing = post_data.get("closing_section", {})
    if closing.get("heading"):
        blocks.append(render_h3(closing["heading"]))
    for para in closing.get("paragraphs", []):
        blocks.append(render_para(para))

    tags = " ".join(post_data.get("hashtags", []))
    blocks.append(f'<p style="font-size:14px; color:#78716c; line-height:1.8; margin:0;">{html_lib.escape(tags)}</p>')

    body_html = "\n".join(blocks)
    titles_li = "\n".join(f"      <li><b>{html_lib.escape(t)}</b></li>" for t in titles[:3])

    html_doc = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html_lib.escape(main_title)}</title>
<style>
  body {{
    margin: 0;
    padding: 0;
    background: #f5f1eb;
    font-family: 'Pretendard', 'NanumGothic', 'Malgun Gothic', -apple-system, sans-serif;
    color: #2c241e;
  }}
  .toolbar {{
    position: sticky;
    top: 0;
    z-index: 100;
    background: #231c17;
    color: #ffffff;
    padding: 14px 24px;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    box-shadow: 0 4px 12px rgba(0,0,0,0.18);
  }}
  .toolbar .btn-group {{
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .btn {{
    border: none;
    border-radius: 8px;
    padding: 9px 14px;
    font-size: 13px;
    font-weight: 700;
    cursor: pointer;
    text-decoration: none;
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }}
  .btn-copy {{ background: #22c55e; color: #052e16; }}
  .btn-dl {{ background: #b45309; color: #ffffff; }}
  .paper {{
    max-width: 760px;
    margin: 28px auto 60px;
    background: #ffffff;
    border-radius: 16px;
    padding: 36px 40px;
    box-shadow: 0 4px 24px rgba(44, 36, 30, 0.08);
  }}
  .meta-box {{
    background: #faf6f0;
    border: 1px solid #e7ddd0;
    border-radius: 12px;
    padding: 16px 20px;
    margin-bottom: 28px;
    font-size: 14px;
    line-height: 1.75;
  }}
  .thumb-preview {{
    text-align: center;
    margin: 0 0 26px 0;
    padding: 14px;
    background: #fcfaf7;
    border: 1px dashed #d6c7b5;
    border-radius: 12px;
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
    <strong>📝 밍팁 노트 · 관계/대화 원고 ({date_str})</strong><br>
    <span style="font-size:12px; color:#d6ccc2;">1) 본문 통째로 복사→Ctrl+V · 2) 썸네일 1장만 맨 위에 드래그 (대표사진 자동 지정)</span>
  </div>
  <div class="btn-group">
    <a class="btn btn-dl" href="{d1}" download="{slug}_01.jpg">💾 썸네일</a>
    <a class="btn btn-dl" href="{d2}" download="{slug}_02.jpg">💾 삽화1</a>
    <a class="btn btn-dl" href="{d3}" download="{slug}_03.jpg">💾 삽화2</a>
    <a class="btn btn-dl" href="{d4}" download="{slug}_04.png">💾 요약카드</a>
    <button class="btn btn-copy" onclick="copyBlogContent()">📋 본문 서식 통째로 복사</button>
  </div>
</div>

<div class="paper">
  <div class="meta-box">
    <div style="margin-bottom:10px; padding-bottom:10px; border-bottom:1px solid #e7ddd0;">
      <strong>📂 발행 카테고리 :</strong>
      <span style="background:#8c5332; color:#fff; padding:4px 10px; border-radius:6px; font-weight:bold; font-size:13px; margin-left:6px;">관계·대화</span>
      <span style="font-size:13px; color:#78716c; margin-left:8px;">(발행 시 주제 설정: <b>일상·생각</b>)</span>
    </div>
    <strong>💡 추천 제목 3선 (1번 추천)</strong>
    <ol style="margin:8px 0 0 0; padding-left:20px;">
{titles_li}
    </ol>
  </div>

  <div class="thumb-preview">
    <div style="font-size:12px; color:#8c5332; font-weight:bold; margin-bottom:10px;">📌 대표 썸네일 (복사 제외 영역 · 텔레그램 이미지 또는 상단 💾 썸네일을 맨 위에 드래그)</div>
    <img src="{d1}" alt="{html_lib.escape(main_title)} 대표 썸네일" style="max-width:340px; width:100%; height:auto; border-radius:12px; border:1px solid #e7ddd0;">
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
    alert('✅ 본문 + 본문 이미지 3장이 복사되었습니다! 스마트에디터에 Ctrl+V 하신 뒤, 썸네일 1장만 맨 위에 드래그해 대표사진으로 지정하세요.');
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


def send_post_set_to_telegram(bot_token, chat_id, idx, total, post_data, thumb_path, html_path):
    titles = post_data.get("titles", [])
    title_block = "\n".join(f"{i}. {t}" for i, t in enumerate(titles[:3], 1))
    caption = (
        f"📝 [밍팁 관계·대화 원고 {idx}/{total}]\n\n"
        f"📂 카테고리: 관계·대화 (주제: 일상·생각)\n\n"
        f"💡 추천 제목:\n{title_block}\n\n"
        f"✅ 발행 방법:\n"
        f"1) 아래 HTML 열기 → '본문 서식 통째로 복사' → Ctrl+V\n"
        f"2) 이 썸네일 1장만 맨 위에 드래그 (대표사진 지정)"
    )
    if len(caption) > 1000:
        caption = caption[:995] + "..."

    telegram_multipart(
        bot_token,
        "sendPhoto",
        {"chat_id": chat_id, "caption": caption},
        "photo",
        thumb_path,
    )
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
        print(f"\n=== [{idx}/{len(selected)}] Generating: {topic_item['topic']} ===", flush=True)
        post_data = generate_post_content(api_key, topic_item)

        t_bg, s1_path, s2_path = pick_library_assets(rot)
        post_dir_rel = f"generated/{date_str}/{topic_item['id']}"
        post_dir_abs = os.path.join(REPO_ROOT, "generated", date_str, topic_item["id"])
        os.makedirs(post_dir_abs, exist_ok=True)

        p1 = os.path.join(post_dir_abs, "01.jpg")
        p4 = os.path.join(post_dir_abs, "04.png")
        build_thumbnail_image(t_bg, post_data.get("thumb_lines", []), p1)
        build_summary_card_image(post_data.get("summary_card", {}), p4)

        u1 = raw_url(f"{post_dir_rel}/01.jpg")
        u2 = raw_url(f"library/scenes/{os.path.basename(s1_path)}")
        u3 = raw_url(f"library/scenes/{os.path.basename(s2_path)}")
        u4 = raw_url(f"{post_dir_rel}/04.png")

        slug = f"{date_str}_{slugify(topic_item['topic'])}"
        html_path = os.path.join(post_dir_abs, f"{slug}.html")
        build_post_html(date_str, slug, post_data, (p1, s1_path, s2_path, p4), (u1, u2, u3, u4), html_path)

        topic_item["used"] = True
        topic_item["used_date"] = date_str
        pending_sends.append((idx, post_data, p1, html_path))

    save_topics(topics)
    save_rotation(rot)

    # Push images & history BEFORE sending Telegram HTML so raw.githubusercontent.com URLs are live!
    if push_git:
        git_commit_and_push(date_str)

    if not dry_run:
        for idx, post_data, p1, html_path in pending_sends:
            print(f"  -> Sending [{idx}/{len(pending_sends)}] to Telegram...", flush=True)
            send_post_set_to_telegram(bot_token, chat_id, idx, len(pending_sends), post_data, p1, html_path)
            time.sleep(1.5)
    print("\nALL DONE!", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=2)
    parser.add_argument("--no-push", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    run(count=args.count, push_git=not args.no_push, dry_run=args.dry_run)
