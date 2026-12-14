# -*- coding: utf-8 -*-
"""
안티그래비티가 직접 작성·검수한 고퀄리티 원고(JSON)와 신규 일러스트 이미지를
GitHub 대기열(`queue/<post_id>/`)에 적재하는 헬퍼 스크립트.
GitHub Actions는 매일 08:30 KST에 이 대기열에서 2편씩 꺼내 텔레그램으로 자동 배달합니다.

사용 예:
  python src/enqueue_post.py --spec path/to/post_spec.json --thumb path/to/thumb_raw.jpg [--body-img path/to/body.jpg]
"""
import argparse
import datetime
import json
import os
import shutil
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(__file__))
import cloud_essay_sender as ces  # noqa: E402


def enqueue(spec_path, thumb_raw_path, body_img_paths=None):
    with open(spec_path, "r", encoding="utf-8") as f:
        spec = json.load(f)

    date_str = ces.kst_today_str()
    rot = ces.load_rotation()
    post_id = spec.get("id") or f"{date_str}-{datetime.datetime.now().strftime('%H%M%S')}"
    topic_item = {
        "id": post_id,
        "pillar": spec.get("pillar", "3050 라이프"),
        "category": spec.get("category", "관계·대화"),
        "archetype": spec.get("archetype", "story_essay"),
        "topic": spec.get("topic", spec["titles"][0]),
    }

    combo = ces.pick_varied_combo(rot, topic_item)
    if spec.get("thumb_style"):
        combo["thumb_style"] = spec["thumb_style"]
    if combo["thumb_style"] == "clean_poster_bold" and thumb_raw_path:
        combo["thumb_style"] = "bold_yellow_hook"

    q_rel = f"queue/{post_id}"
    q_abs = os.path.join(ces.QUEUE_DIR, post_id)
    os.makedirs(q_abs, exist_ok=True)

    # 1) Build thumbnail from bespoke Antigravity illustration
    p1 = os.path.join(q_abs, "01_thumb.jpg")
    if thumb_raw_path and os.path.isfile(thumb_raw_path):
        os.makedirs(ces.CUSTOM_THUMBS_DIR, exist_ok=True)
        tmp_custom = os.path.join(ces.CUSTOM_THUMBS_DIR, f"{post_id}.jpg")
        Image.open(thumb_raw_path).convert("RGB").resize((900, 900), Image.LANCZOS).save(tmp_custom, quality=92)
        ces.build_thumbnail_image(combo, spec.get("thumb_lines", []), "", set(), p1, topic_id=post_id)
        os.remove(tmp_custom)
    else:
        combo["thumb_style"] = "clean_poster_bold"
        ces.build_thumbnail_image(combo, spec.get("thumb_lines", []), "", set(), p1)

    # 2) Body images: bespoke body illustration(s) + curated topic photos + infographic + takeaway card
    used_photos = ces.load_used_photos()
    body_imgs = []
    img_seq = 2
    for bpath in (body_img_paths or []):
        if os.path.isfile(bpath):
            im = Image.open(bpath).convert("RGB")
            w = 900
            h = int(im.height * w / im.width)
            out_b = os.path.join(q_abs, f"{img_seq:02d}_scene.jpg")
            im.resize((w, h), Image.LANCZOS).save(out_b, quality=88, optimize=True)
            body_imgs.append((f"scene{img_seq}", f"일러스트{img_seq-1}", out_b, ces.raw_url(f"{q_rel}/{img_seq:02d}_scene.jpg")))
            img_seq += 1

    b_queries = spec.get("body_photo_queries") or []
    if isinstance(b_queries, str):
        b_queries = [b_queries]
    for q_idx, bq in enumerate(b_queries, 1):
        ph = ces.fetch_unique_topic_photo(bq, used_photos, landscape=True)
        if ph is not None:
            out_p = os.path.join(q_abs, f"{img_seq:02d}_photo{q_idx}.jpg")
            ph.save(out_p, quality=88, optimize=True)
            body_imgs.append((f"photo{q_idx}", f"실사{q_idx}", out_p, ces.raw_url(f"{q_rel}/{img_seq:02d}_photo{q_idx}.jpg")))
            img_seq += 1

    if spec.get("visual_card"):
        pv = os.path.join(q_abs, "visual.png")
        if ces.build_visual_infographic_image(spec["visual_card"], combo, pv):
            # Place infographic card in the middle of body_imgs if multiple photos exist
            insert_at = min(1, len(body_imgs))
            body_imgs.insert(insert_at, ("visual", "정리표", pv, ces.raw_url(f"{q_rel}/visual.png")))

    if spec.get("highlight_quote"):
        pq = os.path.join(q_abs, "takeaway.png")
        ces.build_takeaway_card_image(spec["highlight_quote"], combo, pq)
        body_imgs.append(("takeaway", "한줄카드", pq, ces.raw_url(f"{q_rel}/takeaway.png")))

    ces.save_used_photos(used_photos)

    slug = f"{date_str}_{ces.slugify(spec['titles'][0])}"
    html_name = f"{slug}.html"
    html_path = os.path.join(q_abs, html_name)
    ces.build_post_html(date_str, slug, topic_item, spec, combo, p1, body_imgs, html_path)

    meta = {
        "id": post_id,
        "pillar": topic_item["pillar"],
        "category": topic_item["category"],
        "topic": topic_item["topic"],
        "titles": [ces.strip_tags(t) for t in spec.get("titles", [])],
        "thumb_file": "01_thumb.jpg",
        "html_file": html_name,
        "created_by": "antigravity",
        "created_date": date_str,
        "sent": False,
    }
    with open(os.path.join(q_abs, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    ces.save_rotation(rot)
    print(f"[ENQUEUED] {q_abs} ({html_name})")
    return q_abs


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--thumb", default="")
    ap.add_argument("--body-img", action="append", default=[])
    args = ap.parse_args()
    enqueue(args.spec, args.thumb, args.body_img)
