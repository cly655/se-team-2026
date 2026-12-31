"""后台管理：情景上下架、用户查看、知识维护。"""
from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from db import get_db
from routes.utils import role_required
from services.auth_service import get_user, list_users
from services.class_service import (
    VALID_STATUS_FILTERS,
    ClassError,
    create_class,
    delete_class,
    get_teacher_classes,
    list_applications_for_review,
    regenerate_class_code,
    review_application,
    teacher_class_names,
)
from services.cockpit_service import build_cockpit
from services.intel_service import (
    IntelError,
    LABEL_OPTIONS,
    analyze_intel,
    list_pending_reports,
    model_version_rows,
    retrain_model_from_intel,
    review_report,
)
from services.materials_service import (
    MaterialError,
    list_materials,
    list_pending_materials,
    review_material,
)
from services.scam_detection_service import load_model
from services.engagement_service import (
    add_announcement,
    list_all_reviews,
    list_announcements,
    toggle_announcement,
)
from services.scenario_service import list_scenarios
from services.stats_service import (
    add_knowledge,
    list_knowledge,
    overview,
    toggle_scenario,
)

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/")
@role_required("admin")
def dashboard():
    return render_template("admin/dashboard.html", data=overview(get_db()))


@bp.route("/scenarios")
@role_required("admin")
def scenarios():
    return render_template(
        "admin/scenarios.html", scenarios=list_scenarios(get_db(), include_disabled=True)
    )


@bp.route("/scenarios/<int:scenario_id>/toggle", methods=("POST",))
@role_required("admin")
def toggle(scenario_id):
    try:
        status = toggle_scenario(get_db(), scenario_id)
    except ValueError as exc:
        flash(str(exc), "danger")
    else:
        flash("情景已上架" if status == 1 else "情景已下架", "success")
    return redirect(url_for("admin.scenarios"))


@bp.route("/classes", methods=("GET", "POST"))
@role_required("teacher", "admin")
def classes():
    db = get_db()
    user_id = session["user_id"]
    role = session.get("role")
    if request.method == "POST":
        action = request.form.get("action", "")
        try:
            if action == "create":
                create_class(
                    db,
                    user_id,
                    request.form.get("name", ""),
                    request.form.get("description", ""),
                )
                flash("班级已创建，请把班级码分享给学生", "success")
            elif action == "regenerate":
                class_id = request.form.get("class_id", type=int)
                if class_id is None:
                    raise ClassError("班级不存在")
                new_code = regenerate_class_code(db, class_id, user_id)
                flash(f"班级码已重新生成：{new_code}（旧班级码已失效）", "success")
            elif action == "delete":
                class_id = request.form.get("class_id", type=int)
                if class_id is None:
                    raise ClassError("班级不存在")
                name = delete_class(db, class_id, user_id)
                flash(f"班级「{name}」已删除，原班级学生会回到未加入状态", "success")
            else:
                flash("不支持的操作", "danger")
        except ClassError as exc:
            flash(str(exc), "danger")
        return redirect(url_for("admin.classes"))
    items = get_teacher_classes(db, user_id if role == "teacher" else None)
    return render_template("admin/classes.html", classes=items)


@bp.route("/cockpit")
@role_required("teacher", "admin")
def cockpit():
    db = get_db()
    role = session.get("role")
    owned_classes = []
    if role == "teacher":
        owned_classes = teacher_class_names(db, session["user_id"])
        requested = request.args.get("class", "").strip()
        class_name = requested if requested in owned_classes else (
            owned_classes[0] if owned_classes else ""
        )
    else:
        class_name = request.args.get("class", "").strip()
        if class_name not in (build_cockpit(db, "")["classes"]):
            class_name = ""
    data = build_cockpit(db, class_name)
    if role == "teacher":
        data["classes"] = owned_classes
    return render_template("admin/cockpit.html", data=data)


@bp.route("/intel", methods=("GET", "POST"))
@role_required("admin")
def intel_admin():
    db = get_db()
    if request.method == "POST":
        action = request.form.get("action", "")
        try:
            if action == "review":
                report_id = request.form.get("report_id", type=int)
                if report_id is None:
                    raise IntelError("情报记录不存在")
                status = review_report(
                    db,
                    report_id,
                    session["user_id"],
                    session.get("role", ""),
                    request.form.get("decision", ""),
                    request.form.get("label", ""),
                    request.form.get("note", ""),
                )
                flash("情报已通过审核" if status == "approved" else "情报已驳回", "success")
            elif action == "retrain":
                result = retrain_model_from_intel(db, note=request.form.get("note", ""))
                before_acc = result["before"].get("accuracy")
                after_acc = result["after"].get("accuracy")
                before_text = f"{round(before_acc * 100, 2)}% → " if isinstance(before_acc, (int, float)) else ""
                flash(
                    f"增量训练完成（v{result['version']}，加入 {result['intel_samples']} 条情报）："
                    f"验证集准确率 {before_text}{round(after_acc * 100, 2)}%",
                    "success",
                )
            else:
                flash("不支持的操作", "danger")
        except IntelError as exc:
            flash(str(exc), "danger")
        return redirect(url_for("admin.intel_admin"))
    metrics = {}
    try:
        model = load_model()
        metrics = model.get("metrics", {})
    except (OSError, ValueError):
        metrics = {}
    return render_template(
        "admin/intel.html",
        data=analyze_intel(db),
        pending=list_pending_reports(db),
        label_options=LABEL_OPTIONS,
        metrics=metrics,
        versions=model_version_rows(db),
    )


@bp.route("/materials", methods=("GET", "POST"))
@role_required("teacher", "admin")
def materials_admin():
    db = get_db()
    if request.method == "POST":
        material_id = request.form.get("material_id", type=int)
        try:
            if material_id is None:
                raise MaterialError("素材不存在")
            status = review_material(
                db,
                material_id,
                session["user_id"],
                session.get("role", ""),
                request.form.get("decision", ""),
                request.form.get("note", ""),
            )
        except MaterialError as exc:
            flash(str(exc), "danger")
        else:
            flash("素材已通过审核" if status == "approved" else "素材已驳回", "success")
        return redirect(url_for("admin.materials_admin"))
    return render_template(
        "admin/materials.html",
        pending=list_pending_materials(db),
        approved=list_materials(db, "approved"),
    )


@bp.route("/users")
@role_required("admin")
def users():
    return render_template("admin/users.html", users=list_users(get_db()))


@bp.route("/knowledge", methods=("GET", "POST"))
@role_required("admin")
def knowledge():
    db = get_db()
    if request.method == "POST":
        try:
            add_knowledge(
                db,
                request.form.get("title", ""),
                request.form.get("category", ""),
                request.form.get("content", ""),
            )
        except ValueError as exc:
            flash(str(exc), "danger")
        else:
            flash("知识条目已添加", "success")
            return redirect(url_for("admin.knowledge"))
    return render_template("admin/knowledge.html", items=list_knowledge(db))


@bp.route("/announcements", methods=("GET", "POST"))
@role_required("admin")
def announcements():
    db = get_db()
    if request.method == "POST":
        try:
            add_announcement(
                db,
                request.form.get("title", ""),
                request.form.get("content", ""),
            )
        except ValueError as exc:
            flash(str(exc), "danger")
        else:
            flash("公告已发布", "success")
            return redirect(url_for("admin.announcements"))
    return render_template(
        "admin/announcements.html", items=list_announcements(db, active_only=False)
    )


@bp.route("/announcements/<int:announcement_id>/toggle", methods=("POST",))
@role_required("admin")
def toggle_announcement_view(announcement_id):
    try:
        status = toggle_announcement(get_db(), announcement_id)
    except ValueError as exc:
        flash(str(exc), "danger")
    else:
        flash("公告已启用" if status == 1 else "公告已停用", "success")
    return redirect(url_for("admin.announcements"))


@bp.route("/reviews")
@role_required("admin")
def reviews():
    return render_template("admin/reviews.html", items=list_all_reviews(get_db()))


@bp.route("/class-applications", methods=("GET", "POST"))
@role_required("teacher", "admin")
def class_applications():
    db = get_db()
    user_id = session["user_id"]
    role = session.get("role")

    if request.method == "POST":
        application_id = request.form.get("application_id", type=int)
        status_filter = request.form.get("status_filter", "pending")
        if application_id is None:
            flash("申请记录不存在", "danger")
        else:
            try:
                status = review_application(
                    db,
                    application_id,
                    user_id,
                    role,
                    request.form.get("decision", ""),
                    request.form.get("note", ""),
                )
            except ClassError as exc:
                flash(str(exc), "danger")
            else:
                flash(
                    "已同意该生加入班级" if status == "approved" else "已拒绝该入班申请",
                    "success",
                )
        return redirect(url_for("admin.class_applications", status=status_filter))

    status_filter = request.args.get("status", "pending")
    if status_filter not in VALID_STATUS_FILTERS:
        status_filter = "pending"
    items = list_applications_for_review(db, user_id, role, status_filter)
    owned_classes = teacher_class_names(db, user_id) if role == "teacher" else []
    return render_template(
        "admin/class_applications.html",
        items=items,
        status_filter=status_filter,
        reviewer=get_user(db, user_id) or {},
        owned_classes=owned_classes,
    )
