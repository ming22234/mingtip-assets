# -*- coding: utf-8 -*-
"""미발행 대기열(sent=false) 원고들을 v3 고퀄리티 스타일로 일괄 리마스터링한다.
- 본문 16px 통일 + <br> 뭉침을 독립 <p>로 분리
- 가짜 <p> 소제목 -> 좌측 컬러 바 <h3> 승격
- AI 기호(❌, ✔, ☐ 등) 및 썰렁한 takeaway.png 제거
- 하단 #태그 제거 -> meta.json['tags'] 정식 저장
- 본문 표/핵심 기반으로 프로 에디토리얼 인포그래픽(visual.png) 일괄 재렌더링
"""
import glob
import json
import os
import re
import sys

from bs4 import BeautifulSoup, NavigableString, Tag

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
import cloud_essay_sender as ces  # noqa: E402

QUEUE_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "queue"))
AI_SYMBOLS_RE = re.compile(r"[❌✔☐✅🔥📌💡👉]")


def _extract_infographic_rows(body: Tag, topic: str):
    """본문 내 비교표(<table>) 또는 소제목에서 프로 인포그래픽용 3~4행을 추출한다."""
    rows = []
    tbl = body.find("table")
    if tbl:
        trs = tbl.find_all("tr")
        for tr in trs[1:5]:
            cells = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
            if len(cells) >= 3:
                left = cells[0][:28]
                c1 = re.sub(r"\s+", " ", cells[1]).strip()
                c2 = re.sub(r"\s+", " ", cells[2]).strip()
                right = f"{c1} | {c2}" if len(c1) + len(c2) < 48 else c2[:52]
                rows.append({"left": left, "right": right})
            elif len(cells) == 2:
                rows.append({"left": cells[0][:28], "right": re.sub(r"\s+", " ", cells[1]).strip()[:52]})
    if len(rows) < 3:
        rows = []
        for idx, h in enumerate(body.find_all(["h3", "h2"])[:4], 1):
            htxt = re.sub(r"^\d+\.\s*", "", h.get_text(" ", strip=True))
            # 바로 다음 비어있지 않은 문단의 첫 문장
            desc = ""
            sib = h.find_next_sibling()
            while sib is not None:
                if isinstance(sib, Tag) and sib.name == "p":
                    t = sib.get_text(" ", strip=True).replace("\u00a0", "").strip()
                    if t:
                        desc = t.split(".")[0][:52]
                        break
                sib = sib.find_next_sibling()
            rows.append({"left": htxt[:30], "right": desc or "핵심 기준 확인"})
    short_title = topic.split(",")[0].strip()[:26]
    return {"title": f"{short_title} 핵심 요약", "rows": rows[:4]}


def remaster_one(qdir: str, idx_skin: int) -> None:
    mpath = os.path.join(qdir, "meta.json")
    meta = json.loads(open(mpath, "r", encoding="utf-8").read())
    if meta.get("sent"):
        return

    pid = meta.get("id") or os.path.basename(qdir)
    hfile = meta.get("html_file")
    hpath = os.path.join(qdir, hfile)
    if not os.path.exists(hpath):
        print(f"[SKIP] HTML 없음: {pid}")
        return

    raw = open(hpath, "r", encoding="utf-8").read()
    soup = BeautifulSoup(raw, "html.parser")
    body = soup.find(id="blog-body")
    if not body:
        print(f"[SKIP] #blog-body 없음: {pid}")
        return

    theme = ces.BODY_THEMES[idx_skin % len(ces.BODY_THEMES)]
    accent = theme["accent"]

    # 1. 하단 #태그 추출 -> meta['tags'] 저장 후 본문에서 제거
    tags = meta.get("tags") or []
    for p in reversed(body.find_all("p")):
        t = p.get_text(" ", strip=True)
        found = re.findall(r"#([0-9A-Za-z가-힣_]+)", t)
        if len(found) >= 2 and len(found) == len(t.split()):
            if not tags:
                tags = found[:10]
            p.decompose()
            break

    # 2. 썰렁한 takeaway.png 제거
    for img in list(body.find_all("img")):
        src = (img.get("src") or "").lower()
        if "takeaway.png" in src:
            parent_p = img.find_parent("p")
            if parent_p:
                parent_p.decompose()
            else:
                img.decompose()

    # 3. <p> 정리: 가짜 소제목 -> <h3> 승격, AI 기호 제거, <br> 분할 및 16px 통일
    for p in list(body.find_all("p")):
        if p.find("img") is not None or p.find_parent("table") is not None:
            continue
        style = (p.get("style") or "").lower()
        txt = p.get_text(" ", strip=True).replace("\u00a0", "").strip()
        if not txt:
            p.clear()
            p["style"] = "margin:0; line-height:1.4;"
            p.string = "\u00a0"
            continue

        # 가짜 소제목(font-size:19px/20px + font-weight:bold) -> 실제 <h3>
        m_fs = re.search(r"font-size\s*:\s*([0-9.]+)px", style)
        fs_val = float(m_fs.group(1)) if m_fs else 16.0
        if fs_val >= 18.0 and ("bold" in style or "700" in style):
            clean_h = AI_SYMBOLS_RE.sub("", txt).strip()
            h3 = soup.new_tag("h3")
            h3["style"] = (
                f"font-size:20px; font-weight:700; color:#0f172a; "
                f"border-left:4px solid {accent}; padding-left:12px; line-height:1.45; margin:0 0 12px 0;"
            )
            h3.string = clean_h
            p.replace_with(h3)
            continue

        # 일반 본문 <p>: AI 기호 제거 + <br>을 독립 <p style="font-size:16px; ...">로 분할
        for snode in list(p.find_all(string=True)):
            cleaned = AI_SYMBOLS_RE.sub("", str(snode))
            if cleaned != str(snode):
                snode.replace_with(cleaned)

        if p.find("br") is not None:
            parts = [[]]
            for ch in list(p.children):
                if isinstance(ch, Tag) and ch.name == "br":
                    parts.append([])
                else:
                    parts[-1].append(ch)
            for part in parts:
                np = soup.new_tag("p")
                has_txt = False
                for item in part:
                    if isinstance(item, NavigableString):
                        if str(item).strip():
                            has_txt = True
                    else:
                        has_txt = True
                    np.append(item.extract() if hasattr(item, "extract") else item)
                if has_txt:
                    np["style"] = f"font-size:16px; line-height:1.95; color:{theme['text']}; margin:0 0 8px 0;"
                    p.insert_before(np)
            p.decompose()
        else:
            # 16px 보장 (강조 문단 색상 유지)
            is_bold = "bold" in style or "700" in style
            col = accent if (is_bold and fs_val >= 16.5) else theme["text"]
            weight = " font-weight:700;" if is_bold else ""
            p["style"] = f"font-size:16px; line-height:1.95; color:{col};{weight} margin:0 0 8px 0;"

    # 4. 표 내부 텍스트 AI 기호 제거
    for td in body.find_all(["td", "th"]):
        for snode in list(td.find_all(string=True)):
            cleaned = AI_SYMBOLS_RE.sub("", str(snode))
            if cleaned != str(snode):
                snode.replace_with(cleaned)

    # 5. 새 프로 에디토리얼 인포그래픽(visual.png) 재렌더링
    vcard = _extract_infographic_rows(body, meta.get("topic") or (meta.get("titles") or [""])[0])
    pv = os.path.join(qdir, "visual.png")
    if vcard["rows"]:
        combo = {"theme": theme, "card_skin": idx_skin % 3, "poster_palette": ces.POSTER_PALETTES[idx_skin % len(ces.POSTER_PALETTES)]}
        ces.build_visual_infographic_image(vcard, combo, pv)

    # 저장
    with open(hpath, "w", encoding="utf-8") as f:
        f.write(str(soup))

    if tags:
        meta["tags"] = [t.lstrip("#").strip() for t in tags if t.strip()][:10]
    meta["remastered_v3"] = True
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    h3_cnt = len(body.find_all("h3"))
    print(f"[REMASTERED] {pid} | h3={h3_cnt} | tags={len(meta.get('tags', []))} | visual_rows={len(vcard['rows'])}")


def main():
    qdirs = sorted(glob.glob(os.path.join(QUEUE_DIR, "2026-12-2*")))
    cnt = 0
    for qd in qdirs:
        mpath = os.path.join(qd, "meta.json")
        if not os.path.exists(mpath):
            continue
        meta = json.loads(open(mpath, "r", encoding="utf-8").read())
        if meta.get("sent"):
            continue
        remaster_one(qd, cnt)
        cnt += 1
    print(f"[DONE] 총 {cnt}편 v3 리마스터링 완료")


if __name__ == "__main__":
    main()
