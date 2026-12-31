"""反诈知识测验路由。"""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from db import get_db
from routes.utils import login_required
from services.quiz_service import (
    get_questions_by_ids,
    get_quiz_questions,
    grade_quiz,
    quiz_stats,
    save_attempt,
)

bp = Blueprint("quiz", __name__)


@bp.route("/quiz", methods=("GET", "POST"))
@login_required
def quiz():
    db = get_db()
    user_id = session["user_id"]

    if request.method == "POST":
        question_ids = [
            item for item in request.form.getlist("question_id") if item.isdigit()
        ]
        questions = get_questions_by_ids(db, question_ids)
        if not questions:
            flash("测验题目已失效，请重新开始", "danger")
            return redirect(url_for("quiz.quiz"))

        answers = {}
        for question in questions:
            field = f"q_{question['id']}"
            if question["question_type"] == "multi":
                values = request.form.getlist(field)
                answers[str(question["id"])] = "".join(
                    sorted({value.upper() for value in values if value.upper() in "ABCD"})
                )
            else:
                answers[str(question["id"])] = request.form.get(field, "")
        result = grade_quiz(questions, answers)
        save_attempt(db, user_id, result["total"], result["correct"], result["score"])
        return render_template(
            "main/quiz_result.html",
            result=result,
            stats=quiz_stats(db, user_id),
        )

    questions = get_quiz_questions(db)
    if not questions:
        flash("题库尚未配置，请联系管理员", "danger")
    section_specs = (
        ("single", "一、单选题", "每题只有一个正确答案"),
        ("multi", "二、多选题", "全部选对才得分，少选、错选均不得分"),
        ("blank", "三、填空题", "按关键词给分，写出关键要点"),
        ("free", "四、自由回答", "情景题，由 AI 语义评分"),
    )
    sections = []
    for qtype, title, note in section_specs:
        items = [item for item in questions if item["question_type"] == qtype]
        if items:
            sections.append({"type": qtype, "title": title, "note": note, "items": items})
    return render_template(
        "main/quiz.html",
        questions=questions,
        sections=sections,
        stats=quiz_stats(db, user_id),
    )
