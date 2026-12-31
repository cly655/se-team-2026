"""认证相关路由：注册、登录、退出。"""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from db import get_db
from services.auth_service import AuthError, authenticate, register

bp = Blueprint("auth", __name__, url_prefix="/auth")


def _safe_next(target: str | None) -> str:
    """仅允许站内跳转，避免开放重定向。"""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("main.index")


@bp.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        user = authenticate(get_db(), username, password)
        if user is None:
            flash("用户名或密码错误", "danger")
        else:
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["real_name"] = user["real_name"]
            session["role"] = user["role"]
            flash(f"欢迎回来，{user['real_name']}", "success")
            return redirect(_safe_next(request.args.get("next")))
    return render_template("auth/login.html")


@bp.route("/register", methods=("GET", "POST"))
def register_view():
    if request.method == "POST":
        form = {
            "username": request.form.get("username", ""),
            "real_name": request.form.get("real_name", ""),
        }
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        if password != confirm:
            flash("两次输入的密码不一致", "danger")
        else:
            try:
                register(
                    get_db(),
                    form["username"],
                    password,
                    form["real_name"],
                )
            except AuthError as exc:
                flash(str(exc), "danger")
            else:
                flash("注册成功，请登录并前往个人中心完善信息、申请入班", "success")
                return redirect(url_for("auth.login"))
    return render_template("auth/register.html")


@bp.route("/logout")
def logout():
    session.clear()
    flash("你已安全退出", "success")
    return redirect(url_for("auth.login"))
