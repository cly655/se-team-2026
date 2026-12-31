"""学习互动路由：训练记录、错题本、收藏、评价、成就、排行、公告、证书、导出与 API。"""
from __future__ import annotations

import base64
import csv
import io
import os

from collections import Counter

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)

from db import get_db
from routes.utils import login_required
from services.auth_service import get_user
from services.class_service import all_class_names, teacher_class_names
from services.engagement_service import (
    add_review,
    favorite_ids,
    get_review,
    is_favorite,
    list_announcements,
    list_favorites,
    list_reviews,
    rating_summary,
    toggle_favorite,
)
from services.gamification_service import (
    achievements,
    certificate_status,
    leaderboard,
)
from services.intel_service import (
    IntelError,
    analyze_intel,
    list_my_reports,
    submit_report,
)
from services.learning_path_service import build_learning_path
from services.materials_service import (
    ALL_CATEGORIES,
    MATERIAL_GROUPS,
    MATERIAL_KINDS,
    MaterialError,
    build_material_pack,
    get_material,
    list_materials,
    list_my_materials,
    material_file_path,
    submit_material,
)
from services.scenario_service import (
    get_recommended_scenario,
    get_risk_answers,
    list_scenarios,
    list_user_records,
)
from services.stats_service import class_stats, list_knowledge, personal_stats

bp = Blueprint("learning", __name__)


def _safe_next(target: str | None, fallback: str) -> str:
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return fallback


def _class_name_for(db):
    profile = get_user(db, session["user_id"]) or {}
    return profile.get("class_name") or ""


@bp.route("/training/history")
@login_required
def history():
    records = list_user_records(get_db(), session["user_id"])
    return render_template("training/history.html", records=records)


@bp.route("/review")
@login_required
def review():
    answers = get_risk_answers(get_db(), session["user_id"])
    return render_template("main/review.html", answers=answers)


@bp.route("/favorites")
@login_required
def favorites():
    items = list_favorites(get_db(), session["user_id"])
    return render_template("main/favorites.html", items=items)


@bp.route("/favorites/<int:scenario_id>/toggle", methods=("POST",))
@login_required
def toggle_favorite_view(scenario_id):
    try:
        added = toggle_favorite(get_db(), session["user_id"], scenario_id)
    except ValueError as exc:
        flash(str(exc), "danger")
    else:
        flash("已加入收藏" if added else "已取消收藏", "success")
    fallback = url_for("main.scenario_detail", scenario_id=scenario_id)
    return redirect(_safe_next(request.form.get("next"), fallback))


@bp.route("/achievements")
@login_required
def achievements_view():
    data = achievements(get_db(), session["user_id"])
    return render_template("main/achievements.html", data=data)


@bp.route("/leaderboard")
@login_required
def leaderboard_view():
    db = get_db()
    role = session.get("role")
    requested = request.args.get("class", "").strip()
    if role == "admin":
        class_names = all_class_names(db)
        class_name = requested if requested in class_names else (
            class_names[0] if class_names else ""
        )
    elif role == "teacher":
        class_names = teacher_class_names(db, session["user_id"])
        class_name = requested if requested in class_names else (
            class_names[0] if class_names else ""
        )
    else:
        class_name = _class_name_for(db)
        class_names = all_class_names(db)
        if class_name and class_name not in class_names:
            class_names = [class_name] + class_names
    rows = leaderboard(db, class_name) if class_name else []
    return render_template(
        "main/leaderboard.html",
        rows=rows,
        class_name=class_name,
        class_names=class_names,
    )


@bp.route("/learning-path")
@login_required
def learning_path_view():
    db = get_db()
    return render_template(
        "main/learning_path.html",
        data=build_learning_path(db, session["user_id"]),
    )


@bp.route("/intel", methods=("GET", "POST"))
@login_required
def intel_center():
    db = get_db()
    if request.method == "POST":
        try:
            submit_report(db, session["user_id"], request.form.get("content", ""))
        except IntelError as exc:
            flash(str(exc), "danger")
        else:
            flash("情报已提交，管理员审核后会纳入新型话术预警", "success")
        return redirect(url_for("learning.intel_center"))
    return render_template(
        "main/intel.html",
        data=analyze_intel(db),
        my_reports=list_my_reports(db, session["user_id"]),
    )


@bp.route("/materials")
@login_required
def material_gallery():
    db = get_db()
    category = request.args.get("category", "").strip()
    kind = request.args.get("kind", "").strip()
    tag = request.args.get("tag", "").strip()
    keyword = request.args.get("q", "").strip()
    group_name = request.args.get("group", "").strip()
    if group_name not in MATERIAL_GROUPS:
        group_name = ""
    items = list_materials(db, "approved", category, kind, tag, keyword, group_name)
    all_items = list_materials(db, "approved")
    tag_counter = Counter(tag_name for item in all_items for tag_name in item["keywords"])
    group_counter = Counter(item.get("group_name") or "素材" for item in all_items)
    return render_template(
        "main/materials.html",
        items=items,
        my_items=list_my_materials(db, session["user_id"]),
        categories=[c for c in ALL_CATEGORIES if any(i["category"] == c for i in all_items)] or ALL_CATEGORIES,
        kinds=MATERIAL_KINDS,
        groups=MATERIAL_GROUPS,
        group_counts={name: group_counter.get(name, 0) for name in MATERIAL_GROUPS},
        popular_tags=[name for name, _count in tag_counter.most_common(12)],
        selected={"category": category, "kind": kind, "tag": tag, "q": keyword, "group": group_name},
        total_approved=len(all_items),
    )


@bp.route("/materials/submit", methods=("POST",))
@login_required
def material_submit():
    upload = request.files.get("file")
    filename = upload.filename if upload and upload.filename else ""
    data = upload.read() if filename else b""
    try:
        submit_material(
            get_db(),
            session["user_id"],
            request.form.get("title", ""),
            request.form.get("content", ""),
            request.form.get("tags", ""),
            request.form.get("category", ""),
            filename,
            data,
            upload_dir=current_app.config["UPLOAD_FOLDER"],
            group_name=request.form.get("group_name", ""),
        )
    except MaterialError as exc:
        flash(str(exc), "danger")
    else:
        flash("素材已提交，老师或管理员审核后会展示在素材工坊中", "success")
    return redirect(url_for("learning.material_gallery"))


@bp.route("/materials/<int:material_id>/file")
@login_required
def material_file(material_id):
    db = get_db()
    item = get_material(db, material_id)
    if item is None:
        abort(404)
    role = session.get("role")
    if item["status"] != "approved" and not (
        role in ("teacher", "admin") or item["uploader_id"] == session["user_id"]
    ):
        abort(403)
    path = material_file_path(item, current_app.config["UPLOAD_FOLDER"])
    if not path or not os.path.exists(path):
        abort(404)
    return send_file(
        path,
        mimetype=item.get("mime") or "application/octet-stream",
        as_attachment=False,
        download_name=item.get("original_name") or item.get("filename") or "material",
    )


@bp.route("/materials/<int:material_id>/download")
@login_required
def material_download(material_id):
    db = get_db()
    item = get_material(db, material_id)
    if item is None:
        abort(404)
    role = session.get("role")
    if item["status"] != "approved" and not (
        role in ("teacher", "admin") or item["uploader_id"] == session["user_id"]
    ):
        abort(403)
    path = material_file_path(item, current_app.config["UPLOAD_FOLDER"])
    if not path or not os.path.exists(path):
        abort(404)
    return send_file(
        path,
        mimetype=item.get("mime") or "application/octet-stream",
        as_attachment=True,
        download_name=item.get("original_name") or item.get("filename") or "material",
    )


@bp.route("/materials/pack")
@login_required
def material_pack():
    db = get_db()
    category = request.args.get("category", "").strip()
    tag = request.args.get("tag", "").strip()
    keyword = request.args.get("q", "").strip()
    group_name = request.args.get("group", "").strip()
    if group_name not in MATERIAL_GROUPS:
        group_name = ""
    try:
        payload, count = build_material_pack(
            db, current_app.config["UPLOAD_FOLDER"], category, tag, keyword, group_name
        )
    except MaterialError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("learning.material_gallery"))
    filename = f"antifraud-materials-{count}.zip"
    return Response(
        payload,
        mimetype="application/zip",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@bp.route("/materials/studio")
@login_required
def material_studio():
    db = get_db()
    approved = list_materials(db, "approved", kind="image")
    assets = [
        {
            "id": item["id"],
            "title": item["title"],
            "group_name": item.get("group_name") or "素材",
            "category": item["category"],
            "url": url_for("learning.material_file", material_id=item["id"]),
            "keywords": item["keywords"],
            "width": item.get("meta", {}).get("width"),
            "height": item.get("meta", {}).get("height"),
            "has_alpha": bool(item.get("meta", {}).get("has_alpha")),
        }
        for item in approved
    ]
    return render_template(
        "main/material_studio.html",
        studio_data={
            "stickers": [a for a in assets if a["group_name"] == "素材"],
            "posters": [a for a in assets if a["group_name"] == "海报"],
            "all": assets,
        },
    )


@bp.route("/materials/studio/save", methods=("POST",))
@login_required
def material_studio_save():
    payload = request.get_json(silent=True) or {}
    title = (payload.get("title") or "").strip() or "我的反诈设计作品"
    data_url = payload.get("data_url") or ""
    prefix = "data:image/png;base64,"
    if not isinstance(data_url, str) or not data_url.startswith(prefix):
        return jsonify({"error": "导出图片格式不正确，请重新导出"}), 400
    try:
        png_bytes = base64.b64decode(data_url[len(prefix):], validate=True)
    except (ValueError, TypeError):
        return jsonify({"error": "导出图片解码失败"}), 400
    try:
        material_id = submit_material(
            get_db(),
            session["user_id"],
            title,
            content="在素材创作工坊中设计生成的反诈作品",
            tags="创作, 海报, 全民反诈",
            category=payload.get("category", ""),
            filename="studio-design.png",
            file_bytes=png_bytes,
            upload_dir=current_app.config["UPLOAD_FOLDER"],
            group_name="海报",
        )
    except MaterialError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({
        "ok": True,
        "id": material_id,
        "message": "作品已保存为待审核素材，审核通过后会出现在素材库中",
    })


@bp.route("/announcements")
@login_required
def announcements():
    return render_template(
        "main/announcements.html", items=list_announcements(get_db())
    )


@bp.route("/certificate")
@login_required
def certificate():
    data = certificate_status(get_db(), session["user_id"])
    return render_template("main/certificate.html", data=data)


@bp.route("/stats/export")
@login_required
def export_stats():
    data = personal_stats(get_db(), session["user_id"])
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["情景", "诈骗类型", "得分", "等级", "决策次数", "高风险选择", "完成时间"]
    )
    for record in data["records"]:
        writer.writerow(
            [
                record["title"],
                record["fraud_type"],
                record["score"],
                record["level"],
                record["decisions"],
                record["risky_count"],
                record["finished_at"],
            ]
        )
    content = "\ufeff" + output.getvalue()
    return Response(
        content,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=training-records.csv"},
    )


@bp.route("/scenarios/<int:scenario_id>/review", methods=("POST",))
@login_required
def review_scenario(scenario_id):
    try:
        add_review(
            get_db(),
            scenario_id,
            session["user_id"],
            request.form.get("rating"),
            request.form.get("comment", ""),
        )
    except ValueError as exc:
        flash(str(exc), "danger")
    else:
        flash("评价已保存，感谢你的反馈", "success")
    return redirect(url_for("main.scenario_detail", scenario_id=scenario_id))


@bp.route("/api/scenarios")
def api_scenarios():
    rows = list_scenarios(get_db())
    return jsonify(
        [
            {
                "id": row["id"],
                "code": row["code"],
                "title": row["title"],
                "fraud_type": row["fraud_type"],
                "difficulty": row["difficulty"],
                "description": row["description"],
                "training_count": row["training_count"],
                "rating_avg": row["rating_avg"] or 0,
                "rating_count": row["rating_count"] or 0,
            }
            for row in rows
        ]
    )


@bp.route("/api/knowledge")
def api_knowledge():
    return jsonify(
        [
            {
                "id": item["id"],
                "title": item["title"],
                "category": item["category"],
                "content": item["content"],
            }
            for item in list_knowledge(get_db())
        ]
    )


@bp.route("/api/stats/summary")
@login_required
def api_stats_summary():
    data = personal_stats(get_db(), session["user_id"])
    return jsonify(
        {
            "total": data["total"],
            "avg": data["avg"],
            "best": data["best"],
            "risky_total": data["risky_total"],
            "levels": data["levels"],
            "types": data["types"],
        }
    )
