"""校园反诈情景模拟与训练系统（CAFSTS）。

Flask 应用工厂：完成配置加载、数据库初始化、蓝图注册与全局错误处理。
"""
from __future__ import annotations

import os

from flask import Flask, render_template, session

import db
from config import Config


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    os.makedirs(os.path.dirname(os.path.abspath(app.config["DATABASE"])), exist_ok=True)
    db.init_app(app)
    with app.app_context():
        db.init_db(seed=app.config.get("SEED_DATA", True))

    from routes.admin import bp as admin_bp
    from routes.auth import bp as auth_bp
    from routes.challenge import bp as challenge_bp
    from routes.learning import bp as learning_bp
    from routes.main import bp as main_bp
    from routes.quiz import bp as quiz_bp
    from routes.training import bp as training_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(training_bp)
    app.register_blueprint(challenge_bp)
    app.register_blueprint(quiz_bp)
    app.register_blueprint(learning_bp)
    app.register_blueprint(admin_bp)

    @app.context_processor
    def inject_current_user():
        user = None
        pending_class_count = 0
        if "user_id" in session:
            user = {
                "id": session["user_id"],
                "username": session.get("username"),
                "real_name": session.get("real_name"),
                "role": session.get("role"),
            }
            if session.get("role") in ("teacher", "admin"):
                from services.class_service import pending_count

                pending_class_count = pending_count(
                    db.get_db(), session["user_id"], session["role"]
                )
        return {
            "current_user": user,
            "pending_class_count": pending_class_count,
        }

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("error.html", code=403, message="没有权限访问该页面"), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("error.html", code=404, message="页面或资源不存在"), 404

    @app.errorhandler(500)
    def server_error(_error):
        return render_template("error.html", code=500, message="服务器开小差了"), 500

    return app


if __name__ == "__main__":
    create_app().run(debug=True, host="127.0.0.1", port=5000)
