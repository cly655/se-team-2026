"""为演示截图准备训练、测验、收藏、评价等数据。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from db import get_db
from services.engagement_service import add_review, toggle_favorite
from services.quiz_service import save_attempt
from services.scenario_service import (
    get_node,
    get_record,
    start_training,
    submit_option,
)


def complete(db, user_id, scenario_id):
    record_id = start_training(db, user_id, scenario_id)
    for _ in range(10):
        record = get_record(db, record_id, user_id)
        if record["status"] == "finished":
            return record_id
        node = get_node(db, record["scenario_id"], record["current_node"])
        option = db.execute(
            "SELECT id FROM scene_options WHERE node_id = ? AND score = 20 LIMIT 1",
            (node["id"],),
        ).fetchone()
        submit_option(db, record_id, option["id"], user_id)
    return record_id


app = create_app()
with app.app_context():
    db = get_db()
    for scenario_id in (1, 2, 3):
        complete(db, 4, scenario_id)
    complete(db, 3, 1)

    risky_record = start_training(db, 4, 4)
    risky_option = db.execute(
        "SELECT o.id FROM scene_options o JOIN scene_nodes n ON n.id = o.node_id "
        "WHERE n.scenario_id = 4 AND n.node_key = 'start' AND o.score = 0 LIMIT 1"
    ).fetchone()
    submit_option(db, risky_record, risky_option["id"], 4)

    toggle_favorite(db, 4, 1)
    add_review(db, 1, 4, 5, "剧情很真实，尤其是小额返利那一步很容易让人放松警惕。")
    save_attempt(db, 4, 5, 5, 100)
    save_attempt(db, 4, 5, 4, 80)
    print("demo data ready")
