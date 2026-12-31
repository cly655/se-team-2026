"""情景挑战路由：普通模式 / 困难模式（自适应对手）双模式。"""
import json
import random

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

from challenge_data import CHALLENGES, get_challenge
from db import get_db
from routes.utils import login_required
from services.challenge_service import (
    ChallengeError,
    build_challenge_result,
    choose_option,
    current_turn,
    decorate_turns,
    get_run,
    get_turn_rows,
    resolve_ai_message,
    resolve_message,
    start_challenge,
    state_rows,
    load_state,
    submit_text,
)

bp = Blueprint("challenge", __name__, url_prefix="/challenge")


def _pick_random_key() -> str:
    """随机抽取一个情景挑战剧本。"""
    return random.choice(CHALLENGES)["key"]


def _mode_stats(db, user_id: int) -> dict:
    """统计用户普通 / 困难模式的完成局数与最高分。"""
    stats = {
        "normal": {"attempts": 0, "best_score": None},
        "hard": {"attempts": 0, "best_score": None},
    }
    rows = db.execute(
        "SELECT state_json, score FROM challenge_runs "
        "WHERE user_id = ? AND status = 'finished'",
        (user_id,),
    ).fetchall()
    for row in rows:
        adaptive = False
        try:
            data = json.loads(row["state_json"] or "{}")
            adaptive = bool(isinstance(data, dict) and data.get("adaptive"))
        except (TypeError, ValueError):
            adaptive = False
        bucket = stats["hard" if adaptive else "normal"]
        bucket["attempts"] += 1
        if bucket["best_score"] is None or row["score"] > bucket["best_score"]:
            bucket["best_score"] = row["score"]
    return stats


def _launch(mode: str):
    """随机匹配剧本并以指定模式开局：normal 普通模式 / hard 困难模式（自适应对手）。"""
    key = _pick_random_key()
    try:
        run_id = start_challenge(
            get_db(), session["user_id"], key, adaptive=(mode == "hard")
        )
    except ChallengeError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("challenge.index"))
    return redirect(url_for("challenge.play", run_id=run_id))


@bp.route("/")
@login_required
def index():
    """情景挑战入口：选择普通模式或困难模式，剧本仍然随机匹配。"""
    db = get_db()
    return render_template(
        "challenge/index.html",
        mode_stats=_mode_stats(db, session["user_id"]),
    )


@bp.route("/start/<mode>")
@login_required
def start_mode(mode):
    """按模式随机匹配开局：normal 普通模式 / hard 困难模式。"""
    if mode not in ("normal", "hard"):
        abort(404)
    return _launch(mode)


@bp.route("/adaptive")
@login_required
def adaptive():
    """兼容入口：等价于困难模式（自适应对手 2.0）。"""
    return _launch("hard")


@bp.route("/run/<int:run_id>")
@login_required
def play(run_id):
    db = get_db()
    run = get_run(db, run_id, session["user_id"])
    if run is None:
        abort(404)
    if run["status"] == "finished":
        return redirect(url_for("challenge.result", run_id=run_id))

    challenge = get_challenge(run["challenge_key"])
    if challenge is None:
        abort(404)
    turn = current_turn(challenge, run)
    if turn is None:
        flash("挑战进度异常，请重新开始", "danger")
        return redirect(url_for("challenge.index"))

    state = load_state(run)
    total = len(challenge["turns"])
    stage = int(run["stage"])
    ai_message, adaptive_panel = resolve_ai_message(challenge, turn, state, stage)
    return render_template(
        "challenge/play.html",
        run=run,
        challenge=challenge,
        turn=turn,
        ai_message=ai_message,
        adaptive_panel=adaptive_panel,
        is_adaptive=bool(state.get("adaptive")),
        turns=decorate_turns(get_turn_rows(db, run_id)),
        state_rows=state_rows(state),
        stage_no=stage + 1,
        total_turns=total,
        progress=min(96, int((stage / total) * 100)),
        avatar=challenge.get("avatar", "friend.svg"),
    )


@bp.route("/run/<int:run_id>/act", methods=("POST",))
@login_required
def act(run_id):
    db = get_db()
    mode = request.form.get("mode", "choice")
    try:
        if mode == "text":
            result = submit_text(db, run_id, session["user_id"], request.form.get("reply", ""))
        else:
            choice_id = request.form.get("choice_id", "")
            if not choice_id:
                raise ChallengeError("请先选择一个回复，或者自己写一句")
            result = choose_option(db, run_id, session["user_id"], choice_id)
    except ChallengeError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("challenge.play", run_id=run_id))

    if result["finished"]:
        return redirect(url_for("challenge.result", run_id=run_id))
    return redirect(url_for("challenge.play", run_id=run_id))


@bp.route("/run/<int:run_id>/result")
@login_required
def result(run_id):
    db = get_db()
    run = get_run(db, run_id, session["user_id"])
    if run is None:
        abort(404)
    if run["status"] != "finished":
        return redirect(url_for("challenge.play", run_id=run_id))
    try:
        data = build_challenge_result(db, run_id, session["user_id"])
    except ChallengeError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("challenge.index"))
    return render_template("challenge/result.html", **data)
