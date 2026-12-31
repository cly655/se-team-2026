"""个人资料与班级管理：教师创建班级并生成班级码，学生凭班级码直接加入或搜索班级提交申请。"""
from __future__ import annotations

import re
import secrets

PHONE_PATTERN = re.compile(r"^1[3-9]\d{9}$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
STUDENT_NO_PATTERN = re.compile(r"^[A-Za-z0-9_-]{4,20}$")
VALID_STATUS_FILTERS = ("pending", "approved", "rejected", "all")

CLASS_NAME_MIN = 2
CLASS_NAME_MAX = 30
CLASS_DESC_MAX = 60
CLASS_CODE_LENGTH = 6
CLASS_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class ClassError(Exception):
    """资料、班级管理或入班申请相关的业务异常。"""


def update_profile(
    db,
    user_id: int,
    real_name: str,
    student_no: str = "",
    major: str = "",
    phone: str = "",
    email: str = "",
) -> dict:
    """保存个人详细信息，返回更新后的用户字典。"""
    real_name = (real_name or "").strip()
    student_no = (student_no or "").strip()
    major = (major or "").strip()
    phone = (phone or "").strip()
    email = (email or "").strip()

    if not real_name:
        raise ClassError("真实姓名不能为空")
    if len(real_name) > 20:
        raise ClassError("真实姓名不能超过 20 个字")
    if student_no and not STUDENT_NO_PATTERN.match(student_no):
        raise ClassError("学号 / 工号需为 4-20 位字母、数字、- 或 _")
    if len(major) > 40:
        raise ClassError("专业 / 院系不能超过 40 个字")
    if phone and not PHONE_PATTERN.match(phone):
        raise ClassError("手机号格式不正确，请填写 11 位手机号")
    if email and (len(email) > 60 or not EMAIL_PATTERN.match(email)):
        raise ClassError("邮箱格式不正确")

    exists = db.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
    if exists is None:
        raise ClassError("用户不存在")
    db.execute(
        "UPDATE users SET real_name = ?, student_no = ?, major = ?, phone = ?, email = ? "
        "WHERE id = ?",
        (real_name, student_no, major, phone, email, user_id),
    )
    db.commit()
    row = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row)


def generate_class_code() -> str:
    """生成随机 6 位班级码（去除易混淆字符）。"""
    return "".join(secrets.choice(CLASS_CODE_ALPHABET) for _ in range(CLASS_CODE_LENGTH))


def _unique_class_code(db) -> str:
    for _ in range(50):
        code = generate_class_code()
        exists = db.execute("SELECT 1 FROM classes WHERE code = ?", (code,)).fetchone()
        if exists is None:
            return code
    raise ClassError("班级码生成失败，请稍后重试")


def create_class(db, teacher_id: int, name: str, description: str = "") -> int:
    """教师创建班级并生成唯一班级码，返回班级 ID。"""
    teacher = db.execute("SELECT id, role FROM users WHERE id = ?", (teacher_id,)).fetchone()
    if teacher is None:
        raise ClassError("用户不存在")
    if teacher["role"] != "teacher":
        raise ClassError("只有教师账号可以创建班级")
    name = (name or "").strip()
    description = (description or "").strip()
    if not name:
        raise ClassError("班级名称不能为空")
    if len(name) < CLASS_NAME_MIN or len(name) > CLASS_NAME_MAX:
        raise ClassError(f"班级名称需为 {CLASS_NAME_MIN}-{CLASS_NAME_MAX} 个字")
    if len(description) > CLASS_DESC_MAX:
        raise ClassError(f"班级说明不能超过 {CLASS_DESC_MAX} 个字")
    duplicate = db.execute(
        "SELECT id FROM classes WHERE lower(name) = lower(?)", (name,)
    ).fetchone()
    if duplicate:
        raise ClassError("已有同名班级，请更换班级名称")
    code = _unique_class_code(db)
    cur = db.execute(
        "INSERT INTO classes (name, code, teacher_id, description) VALUES (?, ?, ?, ?)",
        (name, code, teacher_id, description),
    )
    db.commit()
    return cur.lastrowid


def get_class(db, class_id: int):
    return db.execute("SELECT * FROM classes WHERE id = ?", (class_id,)).fetchone()


def regenerate_class_code(db, class_id: int, teacher_id: int) -> str:
    """重新生成班级码（旧班级码立即失效），返回新班级码。"""
    row = get_class(db, class_id)
    if row is None:
        raise ClassError("班级不存在")
    if row["teacher_id"] != teacher_id:
        raise ClassError("只能管理自己创建的班级")
    code = _unique_class_code(db)
    db.execute("UPDATE classes SET code = ? WHERE id = ?", (code, class_id))
    db.commit()
    return code


def delete_class(db, class_id: int, teacher_id: int) -> str:
    """删除班级：清除学生班级归属与相关申请记录，返回被删除的班级名称。"""
    row = get_class(db, class_id)
    if row is None:
        raise ClassError("班级不存在")
    if row["teacher_id"] != teacher_id:
        raise ClassError("只能管理自己创建的班级")
    name = row["name"]
    db.execute(
        "UPDATE users SET class_name = NULL WHERE role = 'student' AND class_name = ?",
        (name,),
    )
    db.execute("DELETE FROM class_applications WHERE class_name = ?", (name,))
    db.execute("DELETE FROM classes WHERE id = ?", (class_id,))
    db.commit()
    return name


def teacher_class_names(db, teacher_id: int) -> list[str]:
    """教师创建的班级名称列表。"""
    rows = db.execute(
        "SELECT name FROM classes WHERE teacher_id = ? ORDER BY id", (teacher_id,)
    ).fetchall()
    return [row["name"] for row in rows]


def all_class_names(db) -> list[str]:
    """全部班级名称：来自教师创建的班级以及学生当前班级。"""
    rows = db.execute(
        "SELECT name AS class_name FROM classes "
        "UNION SELECT DISTINCT class_name FROM users "
        "WHERE class_name IS NOT NULL AND class_name != '' "
        "ORDER BY class_name"
    ).fetchall()
    return [row["class_name"] for row in rows]


def list_class_options(db) -> list[str]:
    """可申请班级：全部来自教师创建的班级。"""
    rows = db.execute("SELECT name FROM classes ORDER BY id").fetchall()
    return [row["name"] for row in rows]


def get_teacher_classes(db, teacher_id: int | None = None) -> list[dict]:
    """班级列表（含教师姓名、成员数与待审核数、学生名单）；teacher_id 为 None 时返回全部班级。"""
    where, params = "", []
    if teacher_id is not None:
        where = "WHERE c.teacher_id = ? "
        params = [teacher_id]
    rows = db.execute(
        "SELECT c.*, t.real_name AS teacher_name, t.username AS teacher_username, "
        "(SELECT COUNT(*) FROM users s WHERE s.role = 'student' AND s.class_name = c.name) AS member_count, "
        "(SELECT COUNT(*) FROM class_applications a WHERE a.class_name = c.name AND a.status = 'pending') AS pending_count "
        "FROM classes c JOIN users t ON t.id = c.teacher_id "
        + where
        + "ORDER BY c.id",
        params,
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["members"] = [
            dict(member)
            for member in db.execute(
                "SELECT id, username, real_name, student_no, major, phone, email FROM users "
                "WHERE role = 'student' AND class_name = ? ORDER BY id",
                (row["name"],),
            ).fetchall()
        ]
        result.append(item)
    return result


def search_classes(db, keyword: str = "") -> list[dict]:
    """搜索班级：支持按班级名称、班级码或教师姓名模糊匹配。"""
    keyword = (keyword or "").strip()
    sql = (
        "SELECT c.id, c.name, c.code, c.description, c.teacher_id, c.created_at, "
        "t.real_name AS teacher_name, "
        "(SELECT COUNT(*) FROM users s WHERE s.role = 'student' AND s.class_name = c.name) AS member_count "
        "FROM classes c JOIN users t ON t.id = c.teacher_id "
    )
    params = []
    if keyword:
        like = f"%{keyword}%"
        sql += "WHERE c.name LIKE ? OR c.code LIKE ? OR t.real_name LIKE ? "
        params = [like, like, like]
    sql += "ORDER BY c.id"
    return [dict(row) for row in db.execute(sql, params).fetchall()]


def apply_class(db, user_id: int, class_name: str, reason: str = "") -> int:
    """学生提交入班申请，返回申请 ID。"""
    class_name = (class_name or "").strip()
    reason = (reason or "").strip()
    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None:
        raise ClassError("用户不存在")
    if user["role"] != "student":
        raise ClassError("只有学生账号可以申请加入班级")
    options = list_class_options(db)
    if not class_name:
        raise ClassError("请选择要申请的班级")
    if class_name not in options:
        raise ClassError("该班级暂未开放申请，请从列表中选择班级")
    if (user["class_name"] or "") == class_name:
        raise ClassError(f"你已经在「{class_name}」，无需重复申请")
    pending = db.execute(
        "SELECT id FROM class_applications WHERE user_id = ? AND status = 'pending'",
        (user_id,),
    ).fetchone()
    if pending:
        raise ClassError("你已有一条待审核的入班申请，请等待老师处理或先撤回")
    if len(reason) > 100:
        raise ClassError("申请说明不能超过 100 个字")
    cur = db.execute(
        "INSERT INTO class_applications (user_id, class_name, reason) VALUES (?, ?, ?)",
        (user_id, class_name, reason),
    )
    db.commit()
    return cur.lastrowid


def join_class_by_code(db, user_id: int, code: str) -> dict:
    """学生凭班级码直接加入班级；若原在其他班级会自动转入新班级。"""
    code = (code or "").strip().upper()
    if not code:
        raise ClassError("请输入班级码")
    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None:
        raise ClassError("用户不存在")
    if user["role"] != "student":
        raise ClassError("只有学生账号可以使用班级码加入班级")
    row = db.execute(
        "SELECT c.*, t.real_name AS teacher_name FROM classes c "
        "JOIN users t ON t.id = c.teacher_id WHERE c.code = ?",
        (code,),
    ).fetchone()
    if row is None:
        raise ClassError("班级码不存在，请核对后重试")
    class_name = row["name"]
    old_class = user["class_name"] or ""
    if old_class == class_name:
        raise ClassError(f"你已经加入「{class_name}」，无需重复加入")

    db.execute(
        "UPDATE class_applications SET status = 'rejected', reviewed_by = ?, review_note = ?, "
        "reviewed_at = datetime('now', 'localtime') "
        "WHERE user_id = ? AND status = 'pending' AND class_name != ?",
        (row["teacher_id"], "已通过班级码加入其他班级", user_id, class_name),
    )
    pending_same = db.execute(
        "SELECT id FROM class_applications WHERE user_id = ? AND status = 'pending' AND class_name = ?",
        (user_id, class_name),
    ).fetchone()
    if pending_same:
        db.execute(
            "UPDATE class_applications SET status = 'approved', reviewed_by = ?, review_note = ?, "
            "reviewed_at = datetime('now', 'localtime') WHERE id = ?",
            (row["teacher_id"], "通过班级码加入", pending_same["id"]),
        )
    else:
        db.execute(
            "INSERT INTO class_applications "
            "(user_id, class_name, reason, status, reviewed_by, review_note, reviewed_at) "
            "VALUES (?, ?, ?, 'approved', ?, ?, datetime('now', 'localtime'))",
            (user_id, class_name, "通过班级码加入", row["teacher_id"], "通过班级码加入"),
        )
    db.execute("UPDATE users SET class_name = ? WHERE id = ?", (class_name, user_id))
    db.commit()
    return {
        "class_id": row["id"],
        "class_name": class_name,
        "teacher_name": row["teacher_name"],
        "switched_from": old_class or None,
    }


def withdraw_application(db, user_id: int, application_id: int) -> None:
    """撤回自己的待审核申请。"""
    row = db.execute(
        "SELECT * FROM class_applications WHERE id = ? AND user_id = ?",
        (application_id, user_id),
    ).fetchone()
    if row is None:
        raise ClassError("申请记录不存在")
    if row["status"] != "pending":
        raise ClassError("只能撤回待审核的申请")
    db.execute("DELETE FROM class_applications WHERE id = ?", (application_id,))
    db.commit()


def list_my_applications(db, user_id: int, limit: int = 10):
    return db.execute(
        "SELECT a.*, r.real_name AS reviewer_name "
        "FROM class_applications a LEFT JOIN users r ON r.id = a.reviewed_by "
        "WHERE a.user_id = ? ORDER BY a.id DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()


def pending_count(db, user_id: int, role: str) -> int:
    """统计当前教师 / 管理员待审批的入班申请数。"""
    if role == "admin":
        row = db.execute(
            "SELECT COUNT(*) AS c FROM class_applications WHERE status = 'pending'"
        ).fetchone()
        return row["c"]
    if role == "teacher":
        row = db.execute(
            "SELECT COUNT(*) AS c FROM class_applications "
            "WHERE status = 'pending' AND class_name IN "
            "(SELECT name FROM classes WHERE teacher_id = ?)",
            (user_id,),
        ).fetchone()
        return row["c"]
    return 0


def list_applications_for_review(db, reviewer_id: int, role: str, status_filter: str = "pending"):
    """教师查看自己创建的班级的申请，管理员查看全部申请；支持按状态筛选。"""
    if status_filter not in VALID_STATUS_FILTERS:
        status_filter = "pending"
    where, params = [], []
    if role == "teacher":
        where.append("a.class_name IN (SELECT name FROM classes WHERE teacher_id = ?)")
        params.append(reviewer_id)
    if status_filter != "all":
        where.append("a.status = ?")
        params.append(status_filter)
    sql = (
        "SELECT a.*, u.real_name AS student_name, u.username, u.student_no, u.major, "
        "u.class_name AS current_class, u.phone, u.email, r.real_name AS reviewer_name "
        "FROM class_applications a JOIN users u ON u.id = a.user_id "
        "LEFT JOIN users r ON r.id = a.reviewed_by"
    )
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY CASE a.status WHEN 'pending' THEN 0 ELSE 1 END, a.id DESC"
    return db.execute(sql, params).fetchall()


def review_application(
    db,
    application_id: int,
    reviewer_id: int,
    reviewer_role: str,
    decision: str,
    note: str = "",
) -> str:
    """审批入班申请：approve 通过 / reject 拒绝，返回最终状态。"""
    if decision not in ("approve", "reject"):
        raise ClassError("审批操作不合法")
    if reviewer_role not in ("teacher", "admin"):
        raise ClassError("无权审批入班申请")
    application = db.execute(
        "SELECT * FROM class_applications WHERE id = ?", (application_id,)
    ).fetchone()
    if application is None:
        raise ClassError("申请不存在")
    if application["status"] != "pending":
        raise ClassError("该申请已处理，无法重复审批")
    if reviewer_role == "teacher":
        owned = db.execute(
            "SELECT 1 FROM classes WHERE teacher_id = ? AND name = ?",
            (reviewer_id, application["class_name"]),
        ).fetchone()
        if not owned:
            raise ClassError("只能审批自己所带班级的申请")

    status = "approved" if decision == "approve" else "rejected"
    note = (note or "").strip()[:100]
    if status == "approved":
        db.execute(
            "UPDATE users SET class_name = ? WHERE id = ?",
            (application["class_name"], application["user_id"]),
        )
        db.execute(
            "UPDATE class_applications SET status = 'rejected', reviewed_by = ?, "
            "review_note = ?, reviewed_at = datetime('now', 'localtime') "
            "WHERE user_id = ? AND status = 'pending' AND id != ?",
            (reviewer_id, "已有其他入班申请通过", application["user_id"], application_id),
        )
    db.execute(
        "UPDATE class_applications SET status = ?, reviewed_by = ?, review_note = ?, "
        "reviewed_at = datetime('now', 'localtime') WHERE id = ?",
        (status, reviewer_id, note, application_id),
    )
    db.commit()
    return status
