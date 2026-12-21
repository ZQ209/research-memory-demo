from pathlib import Path
from collections import defaultdict
import os
import sqlite3

from flask import Flask, redirect, render_template, request, url_for

from bm25 import build_index, clean_preview
from quick_import import parse_paper_entries, parse_quick_note


BASE_DIR = Path(__file__).resolve().parent
DATABASE = Path(os.environ.get("DATABASE_PATH", BASE_DIR / "experiments.db"))
STATUSES = ["进行中", "候选", "暂停", "停止"]
PUBLIC_DEMO = os.environ.get("PUBLIC_DEMO", "0") == "1"
FEEDBACK_URL = os.environ.get("FEEDBACK_URL", "").strip()

app = Flask(__name__)


@app.context_processor
def inject_runtime_flags():
    return {
        "public_demo": PUBLIC_DEMO,
        "feedback_url": FEEDBACK_URL,
    }


def get_db() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def replace_papers(
    connection: sqlite3.Connection,
    experiment_id: int,
    entries: list[tuple[str, str]],
) -> None:
    connection.execute(
        "DELETE FROM papers WHERE experiment_id = ?",
        (experiment_id,),
    )
    connection.executemany(
        """
        INSERT INTO papers (experiment_id, title, url)
        VALUES (?, ?, ?)
        """,
        [(experiment_id, title, url) for title, url in entries],
    )


def group_papers(rows) -> dict[int, list]:
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["experiment_id"]].append(row)
    return grouped


def init_db() -> None:
    connection = get_db()
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS experiments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT '候选',
            interest REAL NOT NULL DEFAULT 0,
            hours REAL NOT NULL DEFAULT 0,
            question TEXT NOT NULL DEFAULT '',
            evidence TEXT NOT NULL DEFAULT '',
            liked TEXT NOT NULL DEFAULT '',
            disliked TEXT NOT NULL DEFAULT '',
            productivity TEXT NOT NULL DEFAULT '',
            reference_notes TEXT NOT NULL DEFAULT '',
            next_action TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS papers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            experiment_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            url TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (experiment_id) REFERENCES experiments(id)
                ON DELETE CASCADE
        )
        """
    )

    existing_columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(experiments)").fetchall()
    }
    new_columns = {
        "question": "TEXT NOT NULL DEFAULT ''",
        "liked": "TEXT NOT NULL DEFAULT ''",
        "disliked": "TEXT NOT NULL DEFAULT ''",
        "productivity": "TEXT NOT NULL DEFAULT ''",
        "reference_notes": "TEXT NOT NULL DEFAULT ''",
    }
    for column, definition in new_columns.items():
        if column not in existing_columns:
            connection.execute(
                f"ALTER TABLE experiments ADD COLUMN {column} {definition}"
            )

    count = connection.execute("SELECT COUNT(*) FROM experiments").fetchone()[0]
    if count == 0:
        connection.executemany(
            """
            INSERT INTO experiments
                (
                    name, category, status, interest, hours, question,
                    evidence, liked, disliked, productivity, reference_notes,
                    next_action
                )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    "nanoGPT 字符级实验",
                    "深度学习 / 大模型",
                    "候选",
                    7.5,
                    3.0,
                    "我是否喜欢模型内部原理，并愿意继续深入？",
                    "完成 300 步与 800 步训练；4 层模型验证集 Loss 降至 2.1181。",
                    "有潜力；希望进一步理解原理；训练提升清晰可见。",
                    "目前还没有明显不喜欢的部分。",
                    "核心技术理解与长期能力积累，当前生产力不直接。",
                    "nanoGPT | https://github.com/karpathy/nanoGPT",
                    "继续理解训练流程与 Transformer 原理",
                ),
                (
                    "CartPole 倒立摆控制",
                    "控制 / 强化学习",
                    "暂停",
                    6.25,
                    1.5,
                    "我是否喜欢控制、仿真与强化学习？",
                    "随机策略平均 21.8 步；手写角度与角速度规则可稳定运行。",
                    "能看到控制结果。",
                    "手写规则阶段没有看到足够的长期潜力。",
                    "较弱，当前缺少直接使用场景。",
                    "Gymnasium CartPole-v1 documentation | https://gymnasium.farama.org/environments/classic_control/cart_pole/",
                    "",
                ),
                (
                    "Boids 群体模拟",
                    "复杂系统 / 仿真",
                    "暂停",
                    6.2,
                    1.0,
                    "少量局部规则能否产生复杂且协调的整体行为？",
                    "完成分离、对齐、聚集三条规则；更喜欢系统统筹，但未看到足够生产力价值。",
                    "系统规划、规则设计与统筹协调。",
                    "只有模拟效果，生产力价值不明显。",
                    "低，难以直接转化为效率或现实产出。",
                    "Reynolds (1987), Flocks, Herds, and Schools | 10.1145/37401.37406",
                    "",
                ),
            ],
        )
    else:
        updates = [
            (
                "我是否喜欢模型内部原理，并愿意继续深入？",
                "有潜力；希望进一步理解原理；训练提升清晰可见。",
                "目前还没有明显不喜欢的部分。",
                "核心技术理解与长期能力积累，当前生产力不直接。",
                "nanoGPT | https://github.com/karpathy/nanoGPT",
                "nanoGPT 字符级实验",
            ),
            (
                "我是否喜欢控制、仿真与强化学习？",
                "能看到控制结果。",
                "手写规则阶段没有看到足够的长期潜力。",
                "较弱，当前缺少直接使用场景。",
                "Gymnasium CartPole-v1 documentation | https://gymnasium.farama.org/environments/classic_control/cart_pole/",
                "CartPole 倒立摆控制",
            ),
            (
                "少量局部规则能否产生复杂且协调的整体行为？",
                "系统规划、规则设计与统筹协调。",
                "只有模拟效果，生产力价值不明显。",
                "低，难以直接转化为效率或现实产出。",
                "Reynolds (1987), Flocks, Herds, and Schools | 10.1145/37401.37406",
                "Boids 群体模拟",
            ),
        ]
        connection.executemany(
            """
            UPDATE experiments
            SET
                question = CASE WHEN question = '' THEN ? ELSE question END,
                liked = CASE WHEN liked = '' THEN ? ELSE liked END,
                disliked = CASE WHEN disliked = '' THEN ? ELSE disliked END,
                productivity = CASE WHEN productivity = '' THEN ? ELSE productivity END,
                reference_notes = CASE
                    WHEN reference_notes = '' THEN ? ELSE reference_notes
                END
            WHERE name = ?
            """,
            updates,
        )

    connection.execute(
        """
        UPDATE experiments
        SET reference_notes = ?
        WHERE name = ? AND reference_notes = ?
        """,
        (
            "Gymnasium CartPole-v1 documentation | https://gymnasium.farama.org/environments/classic_control/cart_pole/",
            "CartPole 倒立摆控制",
            "Gymnasium CartPole-v1 documentation",
        ),
    )
    connection.execute(
        """
        UPDATE experiments
        SET reference_notes = ?
        WHERE name = ? AND reference_notes = ?
        """,
        (
            "Reynolds (1987), Flocks, Herds, and Schools | 10.1145/37401.37406",
            "Boids 群体模拟",
            "Reynolds (1987), Flocks, Herds, and Schools",
        ),
    )

    for experiment in connection.execute(
        "SELECT id, reference_notes FROM experiments"
    ).fetchall():
        paper_count = connection.execute(
            "SELECT COUNT(*) FROM papers WHERE experiment_id = ?",
            (experiment["id"],),
        ).fetchone()[0]
        if paper_count == 0:
            replace_papers(
                connection,
                experiment["id"],
                parse_paper_entries(experiment["reference_notes"]),
            )

    connection.execute(
        """
        UPDATE papers
        SET title = 'nanoGPT'
        WHERE url = ? AND title = url
        """,
        ("https://github.com/karpathy/nanoGPT",),
    )

    connection.commit()
    connection.close()


@app.route("/")
def dashboard():
    connection = get_db()

    experiments = connection.execute(
        """
        SELECT *
        FROM experiments
        ORDER BY
            CASE status
                WHEN '进行中' THEN 1
                WHEN '候选' THEN 2
                WHEN '暂停' THEN 3
                ELSE 4
            END,
            interest DESC,
            updated_at DESC
        """
    ).fetchall()

    summary = connection.execute(
        """
        SELECT
            COUNT(*) AS total,
            COALESCE(AVG(interest), 0) AS average_interest,
            SUM(CASE WHEN status IN ('进行中', '候选') THEN 1 ELSE 0 END)
                AS active_count,
            SUM(CASE WHEN status IN ('进行中', '候选')
                      AND TRIM(next_action) <> '' THEN 1 ELSE 0 END)
                AS action_count
        FROM experiments
        """
    ).fetchone()
    paper_rows = connection.execute(
        """
        SELECT experiment_id, title, url
        FROM papers
        ORDER BY id
        """
    ).fetchall()
    papers_by_experiment = group_papers(paper_rows)

    connection.close()
    return render_template(
        "index.html",
        experiments=experiments,
        summary=summary,
        papers_by_experiment=papers_by_experiment,
    )


@app.route("/experiments/<int:experiment_id>")
def experiment_detail(experiment_id: int):
    connection = get_db()
    experiment = connection.execute(
        "SELECT * FROM experiments WHERE id = ?",
        (experiment_id,),
    ).fetchone()

    if experiment is None:
        connection.close()
        return "Experiment not found", 404

    papers = connection.execute(
        """
        SELECT title, url
        FROM papers
        WHERE experiment_id = ?
        ORDER BY id
        """,
        (experiment_id,),
    ).fetchall()
    connection.close()
    return render_template(
        "detail.html",
        experiment=experiment,
        papers=papers,
    )


@app.route("/search")
def search():
    query = request.args.get("q", "").strip()
    connection = get_db()
    experiments = connection.execute(
        """
        SELECT *
        FROM experiments
        ORDER BY updated_at DESC, id DESC
        """
    ).fetchall()
    paper_rows = connection.execute(
        """
        SELECT experiment_id, title, url
        FROM papers
        ORDER BY id
        """
    ).fetchall()
    connection.close()

    index = build_index(experiments, group_papers(paper_rows))
    results = []

    if query:
        for rank, (score, chunk) in enumerate(index.search(query), start=1):
            results.append(
                {
                    "rank": rank,
                    "score": score,
                    "record_id": chunk.record_id,
                    "title": chunk.title,
                    "category": chunk.category,
                    "section": chunk.section,
                    "preview": clean_preview(chunk.text),
                }
            )

    return render_template(
        "search.html",
        query=query,
        results=results,
        chunk_count=index.document_count,
        record_count=len(experiments),
    )


def get_form_data() -> dict:
    return {
        "name": request.form.get("name", "").strip(),
        "category": request.form.get("category", "").strip(),
        "status": request.form.get("status", "候选"),
        "interest": float(request.form.get("interest", 0) or 0),
        "hours": float(request.form.get("hours", 0) or 0),
        "question": request.form.get("question", "").strip(),
        "evidence": request.form.get("evidence", "").strip(),
        "liked": request.form.get("liked", "").strip(),
        "disliked": request.form.get("disliked", "").strip(),
        "productivity": request.form.get("productivity", "").strip(),
        "reference_notes": request.form.get(
            "papers_text",
            request.form.get("reference_notes", ""),
        ).strip(),
        "next_action": request.form.get("next_action", "").strip(),
    }


@app.route("/experiments/new", methods=["GET", "POST"])
def new_experiment():
    if PUBLIC_DEMO:
        return "公开演示版为只读模式。", 403

    if request.method == "POST":
        data = get_form_data()
        if data["name"]:
            connection = get_db()
            cursor = connection.execute(
                """
                INSERT INTO experiments
                    (
                        name, category, status, interest, hours, question,
                        evidence, liked, disliked, productivity, reference_notes,
                        next_action
                    )
                VALUES
                    (
                        :name, :category, :status, :interest, :hours, :question,
                        :evidence, :liked, :disliked, :productivity,
                        :reference_notes, :next_action
                    )
                """,
                data,
            )
            replace_papers(
                connection,
                cursor.lastrowid,
                parse_paper_entries(data["reference_notes"]),
            )
            connection.commit()
            connection.close()
            return redirect(url_for("dashboard"))

    return render_template(
        "form.html",
        experiment=None,
        statuses=STATUSES,
        heading="记录新实验",
        submit_label="保存实验",
        paper_links_text=request.form.get("papers_text", ""),
    )


@app.route("/experiments/<int:experiment_id>/edit", methods=["GET", "POST"])
def edit_experiment(experiment_id: int):
    if PUBLIC_DEMO:
        return "公开演示版为只读模式。", 403

    connection = get_db()
    experiment = connection.execute(
        "SELECT * FROM experiments WHERE id = ?",
        (experiment_id,),
    ).fetchone()

    if experiment is None:
        connection.close()
        return "Experiment not found", 404

    paper_rows = connection.execute(
        """
        SELECT title, url
        FROM papers
        WHERE experiment_id = ?
        ORDER BY id
        """,
        (experiment_id,),
    ).fetchall()
    paper_links_text = "\n".join(
        f"{paper['title']} | {paper['url']}" for paper in paper_rows
    )

    if request.method == "POST":
        data = get_form_data()
        if data["name"]:
            connection.execute(
                """
                UPDATE experiments
                SET
                    name = :name,
                    category = :category,
                    status = :status,
                    interest = :interest,
                    hours = :hours,
                    question = :question,
                    evidence = :evidence,
                    liked = :liked,
                    disliked = :disliked,
                    productivity = :productivity,
                    reference_notes = :reference_notes,
                    next_action = :next_action,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = :id
                """,
                {**data, "id": experiment_id},
            )
            replace_papers(
                connection,
                experiment_id,
                parse_paper_entries(data["reference_notes"]),
            )
            connection.commit()
            connection.close()
            return redirect(url_for("dashboard"))

    connection.close()
    return render_template(
        "form.html",
        experiment=experiment,
        statuses=STATUSES,
        heading="更新实验记录",
        submit_label="保存修改",
        paper_links_text=paper_links_text,
    )


@app.route("/experiments/quick-add", methods=["GET", "POST"])
def quick_add():
    if PUBLIC_DEMO:
        return "公开演示版为只读模式。", 403

    raw = request.form.get("raw_note", "")
    error = ""

    if request.method == "POST" and raw.strip():
        parsed = parse_quick_note(raw)
        connection = get_db()
        cursor = connection.execute(
            """
            INSERT INTO experiments
                (
                    name, category, status, interest, hours, question,
                    evidence, liked, disliked, productivity, reference_notes,
                    next_action
                )
            VALUES
                (
                    :name, :category, '候选', :interest, :hours, :question,
                    :evidence, :liked, :disliked, :productivity,
                    :reference_notes, :next_action
                )
            """,
            parsed,
        )
        replace_papers(
            connection,
            cursor.lastrowid,
            parse_paper_entries(parsed["reference_notes"]),
        )
        connection.commit()
        connection.close()
        return redirect(
            url_for("edit_experiment", experiment_id=cursor.lastrowid)
        )

    if request.method == "POST":
        error = "请先粘贴实验笔记或上传 Markdown/TXT 文件。"

    return render_template(
        "quick_add.html",
        raw=raw,
        error=error,
    )


if __name__ == "__main__":
    init_db()
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG", "0") == "1",
    )
