"""学生端主要页面：首页、情景列表、知识库、统计。"""
from flask import (
    Blueprint,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from db import get_db
from routes.utils import login_required
from services.auth_service import get_user
from services.class_service import (
    ClassError,
    all_class_names,
    apply_class,
    join_class_by_code,
    list_my_applications,
    search_classes,
    teacher_class_names,
    update_profile,
    withdraw_application,
)
from services.engagement_service import (
    favorite_ids,
    get_review,
    is_favorite,
    list_announcements,
    list_reviews,
    rating_summary,
)
from services.knowledge_graph_service import build_knowledge_graph
from services.rag_assistant_service import answer_question as answer_rag_question
from services.scam_detection_service import detect_scam_text, load_model
from services.url_detection_service import detect_url
from services.scenario_service import (
    get_recommended_scenario,
    get_scenario,
    list_scenarios,
)
from services.stats_service import class_stats, list_knowledge, personal_stats

bp = Blueprint("main", __name__)


@bp.route("/")
@login_required
def index():
    db = get_db()
    return render_template(
        "main/index.html",
        personal=personal_stats(db, session["user_id"]),
        scenarios=list_scenarios(db)[:4],
        knowledge=list_knowledge(db)[:4],
        announcements=list_announcements(db, limit=1),
        recommended=get_recommended_scenario(db, session["user_id"]),
        favorites=favorite_ids(db, session["user_id"]),
    )


@bp.route("/profile", methods=("GET", "POST"))
@login_required
def profile():
    db = get_db()
    user_id = session["user_id"]
    if request.method == "POST":
        action = request.form.get("action", "profile")
        try:
            if action == "apply":
                apply_class(
                    db,
                    user_id,
                    request.form.get("class_name", ""),
                    request.form.get("reason", ""),
                )
                flash("入班申请已提交，请等待老师审核", "success")
            elif action == "join_code":
                joined = join_class_by_code(
                    db, user_id, request.form.get("class_code", "")
                )
                if joined["switched_from"]:
                    flash(
                        f"已从「{joined['switched_from']}」转入「{joined['class_name']}」",
                        "success",
                    )
                else:
                    flash(
                        f"已通过班级码加入「{joined['class_name']}」，班主任：{joined['teacher_name']}",
                        "success",
                    )
            elif action == "withdraw":
                application_id = request.form.get("application_id", type=int)
                if application_id is None:
                    raise ClassError("申请记录不存在")
                withdraw_application(db, user_id, application_id)
                flash("入班申请已撤回", "success")
            else:
                updated = update_profile(
                    db,
                    user_id,
                    request.form.get("real_name", ""),
                    request.form.get("student_no", ""),
                    request.form.get("major", ""),
                    request.form.get("phone", ""),
                    request.form.get("email", ""),
                )
                session["real_name"] = updated["real_name"]
                flash("个人信息已保存", "success")
        except ClassError as exc:
            flash(str(exc), "danger")
        return redirect(url_for("main.profile"))

    profile = get_user(db, user_id) or {}
    applications = list_my_applications(db, user_id)
    pending = next((item for item in applications if item["status"] == "pending"), None)
    keyword = request.args.get("q", "").strip()
    owned_classes = teacher_class_names(db, user_id) if profile.get("role") == "teacher" else []
    return render_template(
        "main/profile.html",
        profile=profile,
        classes=search_classes(db, keyword),
        keyword=keyword,
        owned_classes=owned_classes,
        applications=applications,
        pending=pending,
    )


@bp.route("/scenarios")
@login_required
def scenarios():
    db = get_db()
    keyword = request.args.get("q", "").strip()
    fraud_type = request.args.get("type", "").strip()
    difficulty = request.args.get("difficulty", "").strip()
    items = list_scenarios(
        db,
        keyword=keyword,
        fraud_type=fraud_type,
        difficulty=difficulty,
    )
    types = [
        row["fraud_type"]
        for row in db.execute(
            "SELECT DISTINCT fraud_type FROM scenarios WHERE status = 1 ORDER BY fraud_type"
        ).fetchall()
    ]
    return render_template(
        "main/scenarios.html",
        scenarios=items,
        types=types,
        keyword=keyword,
        current_type=fraud_type,
        current_difficulty=difficulty,
        favorites=favorite_ids(db, session["user_id"]),
    )


@bp.route("/scenarios/<int:scenario_id>")
@login_required
def scenario_detail(scenario_id):
    db = get_db()
    scenario = get_scenario(db, scenario_id)
    if scenario is None:
        abort(404)
    if scenario["status"] != 1 and session.get("role") != "admin":
        abort(404)
    can_review = db.execute(
        "SELECT 1 FROM training_records WHERE user_id = ? AND scenario_id = ? "
        "AND status = 'finished' LIMIT 1",
        (session["user_id"], scenario_id),
    ).fetchone() is not None
    return render_template(
        "main/scenario_detail.html",
        scenario=scenario,
        rating=rating_summary(db, scenario_id),
        reviews=list_reviews(db, scenario_id),
        is_favorite=is_favorite(db, session["user_id"], scenario_id),
        my_review=get_review(db, scenario_id, session["user_id"]),
        can_review=can_review,
    )


@bp.route("/knowledge")
@login_required
def knowledge():
    return render_template("main/knowledge.html", items=list_knowledge(get_db()))


@bp.route("/stats")
@login_required
def stats():
    db = get_db()
    user_id = session["user_id"]
    personal = personal_stats(db, user_id)
    class_data = None
    class_names = []
    if session.get("role") in ("teacher", "admin"):
        if session.get("role") == "teacher":
            class_names = teacher_class_names(db, user_id)
            requested = request.args.get("class", "").strip()
            class_name = requested if requested in class_names else (
                class_names[0] if class_names else ""
            )
        else:
            class_names = all_class_names(db)
            requested = request.args.get("class", "").strip()
            class_name = requested if requested in class_names else (
                class_names[0] if class_names else ""
            )
        if class_name:
            class_data = class_stats(db, class_name)
    return render_template(
        "main/stats.html",
        personal=personal,
        class_data=class_data,
        class_names=class_names,
    )


@bp.route("/scam-lab")
@login_required
def scam_lab():
    model = load_model()
    return render_template(
        "main/scam_lab.html",
        metrics=model.get("metrics", {}),
        trained_at=model.get("trained_at", ""),
    )


@bp.route("/api/scam/detect", methods=("POST",))
@login_required
def scam_detect():
    payload = request.get_json(silent=True) or {}
    text = payload.get("text") or request.form.get("text", "")
    try:
        result = detect_scam_text(get_db(), text)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(result)


@bp.route("/knowledge-graph")
@login_required
def knowledge_graph():
    return render_template(
        "main/knowledge_graph.html", graph=build_knowledge_graph(get_db())
    )


@bp.route("/url-lab")
@login_required
def url_lab():
    return render_template("main/url_lab.html")


@bp.route("/api/url/detect", methods=("POST",))
@login_required
def url_detect():
    payload = request.get_json(silent=True) or {}
    raw_url = payload.get("url") or request.form.get("url", "")
    try:
        result = detect_url(raw_url)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(result)


@bp.route("/api/assistant/ask", methods=("POST",))
@login_required
def assistant_ask():
    payload = request.get_json(silent=True) or {}
    question = payload.get("question") or request.form.get("question", "")
    history = payload.get("history") if isinstance(payload.get("history"), list) else []
    try:
        result = answer_rag_question(get_db(), question, history[-6:])
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(result)


@bp.route("/api/health")
def health():
    db = get_db()
    db.execute("SELECT 1").fetchone()
    count = db.execute("SELECT COUNT(*) FROM scenarios WHERE status = 1").fetchone()[0]
    return jsonify({"status": "ok", "database": "ok", "active_scenarios": count})
