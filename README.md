# 软件工程实验 7 · 团队协作仓库

> 课程：软件工程实验  
> 实验：实验 7 版本控制与团队协作  
> 团队规模：2–3 人  
> GitHub 仓库：https://github.com/cly655/se-team-2026  
> 说明：本仓库用于完成实验 7 的团队协作流程。每位成员使用自己的题目，放在 `members/` 下各自独立的目录中，互不覆盖、不要求合并成同一个系统。

## 一、成员与题目

| 成员 | 学号 | 题目 | 仓库目录 | 负责分支 |
| --- | --- | --- | --- | --- |
| 陈乐怡 | 2024102099 | 校园反诈情景模拟与训练系统 | `members/陈乐怡-校园反诈训练系统/` | `feature/chenleyi-campus-antifraud` |
| 队友 B | 待填写 | 待填写 | `members/队友B-题目待填写/` | `feature/teammate-b-xxx` |
| 队友 C | 待填写 | 待填写 | `members/队友C-题目待填写/` | `feature/teammate-c-xxx` |

> 队友加入后，请把上表的姓名、学号、题目、目录和分支名改成真实信息；目录也可以从“待填写”改成“姓名-题目”。

## 二、目录结构

```text
软件工程实验7-团队库/
├── README.md                       # 团队信息、题目清单、协作流程
├── .gitignore                      # 忽略运行数据、缓存与大文件
├── docs/
│   ├── 团队协作规范.md              # 分支、提交、审查、冲突处理规范
│   └── 实验7操作记录.md             # 实际操作记录与命令，可用于实验报告
└── members/
    ├── 陈乐怡-校园反诈训练系统/      # 陈乐怡的个人项目
    ├── 队友B-题目待填写/             # 队友 B 的个人项目（待放）
    └── 队友C-题目待填写/             # 队友 C 的个人项目（待放）
```

## 三、分支策略

| 分支 | 用途 | 规则 |
| --- | --- | --- |
| `master` | 最终发布分支 | 始终保持可展示、可提交；只接受 `dev` 合并 |
| `dev` | 集成分支 | 各成员的功能分支先合并到这里，集成检查后合并到 `master` |
| `feature/<成员>-<模块或题目>` | 功能开发分支 | 每位成员在自己的 feature 分支开发，完成后通过 PR/MR 合并到 `dev` |

命名示例：

- `feature/chenleyi-campus-antifraud`
- `feature/teammate-b-xxx`
- `feature/teammate-c-xxx`
- 修复类分支：`fix/<成员>-<问题>`

## 四、成员加入后的操作

1. **克隆仓库**：`git clone <团队库地址>`，然后进入目录。
2. **设置自己的身份**：`git config user.name "姓名"`、`git config user.email "邮箱"`（建议与托管平台账号一致，确保提交记录显示本人）。
3. **切到集成分支并同步**：`git checkout dev`、`git pull origin dev`。
4. **创建自己的 feature 分支**：`git checkout -b feature/姓名-题目`。
5. **放入自己的项目**：把项目复制到 `members/姓名-题目/` 下，不要带 `.git`、`__pycache__`、数据库、虚拟环境和大视频。
6. **提交并推送**：`git add members/姓名-题目`、`git commit -m "feat: 添加XXX题目"`、`git push -u origin feature/姓名-题目`。
7. **发起 PR/MR 到 `dev`**：说明改了什么，让另一位队友 review 后合并。
8. **参与冲突演示**：按 `docs/实验7操作记录.md` 中的冲突演示步骤，在 `README.md` 的同一处进行修改并解决一次冲突。

## 五、实验 7 要求对应

| 实验要求 | 本仓库中的体现 |
| --- | --- |
| 分组（2–3 人/组），创建团队仓库，设置 master/dev/feature 分支 | 本仓库 + `master`、`dev` 与各成员 `feature/*` 分支 |
| 每人基于 feature 分支开发不同模块，提交代码并推送 | 每位成员在 `members/姓名-题目/` 中提交自己的题目代码，使用自己的账号推送 |
| 完成分支合并（merge），解决简单代码冲突 | feature → dev → master 合并；在 `README.md` 制造并解决一次冲突 |
| 编写团队协作规范（提交频率、代码审查要求） | `docs/团队协作规范.md` |
| 完整分支历史与协作记录 | `git log --graph --all --decorate`、PR/MR 记录、`docs/实验7操作记录.md` |

## 六、注意

- 本仓库是实验 7 的团队协作仓库，不是要求大家合并成同一个项目；栏目录下的题目互不影响。
- 不要提交 `instance/` 里的数据库和上传文件、`__pycache__`、`.venv`、`.pytest_cache`、`htmlcov`、`*.mp4` 等运行产物或大文件。
- 队友修改共享文件（`README.md`、`docs/`）前先同步 `dev`，避免覆盖他人内容。

## 七、团队协作声明

团队协作声明：本仓库用于软件工程实验 7 团队协作练习，各成员题目放在 members/ 下独立目录，通过 feature 分支开发，经代码审查后合并到 dev 和 master。

