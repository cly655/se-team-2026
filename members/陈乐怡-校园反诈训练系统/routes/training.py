"""情景训练路由。"""
from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from db import get_db
from routes.utils import login_required
from services.engagement_service import get_review, is_favorite
from services.scenario_service import (
    TrainingError,
    build_training_result,
    get_node,
    get_options,
    get_record,
    start_training,
    submit_option,
)

bp = Blueprint("training", __name__)


def _avatar_for_speaker(speaker: str) -> str:
    """根据说话人匹配小人物头像，用于沉浸式对话界面。"""
    if "反诈" in speaker or "系统" in speaker:
        return "xiaohui.svg"
    if "辅导员" in speaker or "老师" in speaker:
        return "teacher.svg"
    if "保卫" in speaker:
        return "security.svg"
    if "检察" in speaker or "公安" in speaker or "民警" in speaker:
        return "police.svg"
    if "银保监" in speaker or "清算" in speaker:
        return "police.svg"
    if "客服" in speaker or "理赔" in speaker or "群消息" in speaker:
        return "kefu.svg"
    if "同学" in speaker or "室友" in speaker:
        return "friend.svg"
    return "friend.svg"


@bp.route("/training/start/<int:scenario_id>", methods=("POST",))
@login_required
def start(scenario_id):
    try:
        record_id = start_training(get_db(), session["user_id"], scenario_id)
    except TrainingError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("main.scenarios"))
    return redirect(url_for("training.play", record_id=record_id))


@bp.route("/training/<int:record_id>")
@login_required
def play(record_id):
    db = get_db()
    record = get_record(db, record_id, session["user_id"])
    if record is None:
        abort(404)
    if record["status"] == "finished":
        return redirect(url_for("training.result", record_id=record_id))

    node = get_node(db, record["scenario_id"], record["current_node"])
    if node is None:
        abort(500)
    last_answer = db.execute(
        "SELECT a.*, o.option_text FROM training_answers a "
        "JOIN scene_options o ON o.id = a.option_id "
        "WHERE a.record_id = ? ORDER BY a.id DESC LIMIT 1",
        (record_id,),
    ).fetchone()
    decisions = record["decisions"]
    risk_level = min(100, record["risky_count"] * 28 + decisions * 6)
    progress = min(92, 18 + decisions * 16)
    return render_template(
        "training/play.html",
        record=record,
        node=node,
        options=get_options(db, node["id"]),
        last_answer=last_answer,
        speaker_avatar=_avatar_for_speaker(node["speaker"]),
        risk_level=risk_level,
        safe_percent=100 - risk_level,
        progress=progress,
    )


@bp.route("/training/<int:record_id>/choose", methods=("POST",))
@login_required
def choose(record_id):
    try:
        option_id = int(request.form.get("option_id", "0"))
    except ValueError:
        flash("选项参数不合法", "danger")
        return redirect(url_for("training.play", record_id=record_id))

    try:
        result = submit_option(get_db(), record_id, option_id, session["user_id"])
    except TrainingError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("training.play", record_id=record_id))

    if result["finished"]:
        return redirect(url_for("training.result", record_id=record_id))
    return redirect(url_for("training.play", record_id=record_id))


@bp.route("/training/<int:record_id>/result")
@login_required
def result(record_id):
    db = get_db()
    try:
        data = build_training_result(db, record_id, session["user_id"])
    except TrainingError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("main.index"))
    return render_template(
        "training/result.html",
        my_review=get_review(db, data["record"]["scenario_id"], session["user_id"]),
        is_favorite=is_favorite(
            db, session["user_id"], data["record"]["scenario_id"]
        ),
        **data,
    )
