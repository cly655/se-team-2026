# 单元测试缺陷记录

> 本文档记录实验8（单元测试）过程中发现并修复的缺陷。对应的回归测试位于 `tests/` 目录。

## BUG-01 首页模板变量名不一致导致 UndefinedError

- **严重程度**：高（首页 500）
- **发现阶段**：首次启动系统，手工冒烟测试
- **现象**：学生登录成功后跳转首页，页面返回 500，Flask 调试页显示 `jinja2.exceptions.UndefinedError: 'personal' is undefined`。
- **根因**：`routes/main.py` 的 `index()` 向模板传入的变量名是 `stats`，而 `templates/main/index.html` 读取的是 `personal`。Jinja2 在渲染 `{{ personal.avg }}` 时找不到变量。
- **修复**：统一变量名为 `personal`，路由改为 `personal=personal_stats(...)`。
- **回归**：集成测试 `test_complete_training_and_view_result`、`test_register_then_login` 覆盖登录后首页渲染；手工登录验证首页正常。
- **状态**：已关闭。

```python
# 修复前
return render_template("main/index.html", stats=personal_stats(db, session["user_id"]), ...)

# 修复后
return render_template("main/index.html", personal=personal_stats(db, session["user_id"]), ...)
```

## BUG-02 教师统计页可通过 class 参数越权查看其他班级

- **严重程度**：中（隐私）
- **发现阶段**：集成测试用例设计时的权限边界分析
- **现象**：教师访问 `/stats?class=其他班级` 可以看到其他班级数据。
- **根因**：`routes/main.py` 直接使用 `request.args.get("class")` 作为统计范围，未校验教师所属班级。
- **修复**：教师角色强制使用账号的 `class_name`；管理员保留切换能力。
- **回归**：集成测试 `test_teacher_can_view_class_stats`。
- **状态**：已关闭。

## BUG-03 登录 next 参数存在开放重定向风险

- **严重程度**：中（安全）
- **发现阶段**：安全自查
- **现象**：构造 `/auth/login?next=https://evil.example.com` 并登录后，可能跳转到外部站点。
- **根因**：登录成功后直接 `redirect(request.args.get("next"))`，未校验目标地址。
- **修复**：新增 `_safe_next()`，仅允许以单个 `/` 开头的站内路径，其余跳转首页。
- **回归**：手工验证外部 URL 被忽略；集成测试覆盖正常登录跳转。
- **状态**：已关闭。

## BUG-04 测试用例误把合法密码判为弱密码

- **严重程度**：低（测试缺陷，非产品缺陷）
- **发现阶段**：执行 pytest
- **现象**：`test_weak_password[12345678a]` 失败，提示 `DID NOT RAISE AuthError`。
- **根因**：`12345678a` 长度 9 且同时包含数字和字母，按业务规则是合法密码，测试用例将其列入弱密码集合。
- **修复**：从弱密码参数集中移除 `12345678a`，保留 `1234567`、`abcdefgh`、`A1`、`!@#$%^&*` 等真正不合规的样例。
- **回归**：80 项测试全部通过。
- **状态**：已关闭。
