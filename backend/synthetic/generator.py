from pathlib import Path
import json
import shutil

SANDBOX = Path("demo_workspace/RingCraft_Sandbox")


def _reset_sandbox() -> None:
    """Remove any existing sandbox directory and recreate it."""
    if SANDBOX.exists():
        shutil.rmtree(SANDBOX)
    SANDBOX.mkdir(parents=True, exist_ok=True)


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=4), encoding="utf-8")


def _populate_common_workspace(projects_root_name: str = "Projects") -> dict[str, Path]:
    """
    Create a realistic synthetic student/developer workspace structure
    and return key directory paths.
    """
    projects_root = SANDBOX / projects_root_name
    week4_project = projects_root / "Week4_Project"
    week3_project = projects_root / "Week3_CLI_Tool"
    downloads = SANDBOX / "Downloads"
    documents = SANDBOX / "Documents"
    submissions = SANDBOX / "Submissions"
    inbox = SANDBOX / "Synthetic_Inbox"

    for folder in [
        week4_project / "src" / "task_manager",
        week4_project / "tests",
        week4_project / "docs",
        week3_project / "src",
        downloads / "Installers",
        downloads / "Course_Materials",
        documents / "Lecture_Notes",
        documents / "Personal",
        submissions / "Week1_Submission",
        submissions / "Week2_Submission",
        submissions / "Week3_Submission",
        inbox,
    ]:
        folder.mkdir(parents=True, exist_ok=True)

    # --- Week 4 Project (active project) ---
    (week4_project / "main.py").write_text(
        'from src.task_manager.app import run_cli\n\n\n'
        'if __name__ == "__main__":\n'
        '    print("Hello from synthetic project!")\n'
        '    run_cli()\n',
        encoding="utf-8",
    )

    (week4_project / "src" / "__init__.py").write_text("", encoding="utf-8")
    (week4_project / "src" / "task_manager" / "__init__.py").write_text("", encoding="utf-8")

    (week4_project / "src" / "task_manager" / "models.py").write_text(
        'from dataclasses import dataclass\n\n\n'
        '@dataclass\n'
        'class Task:\n'
        '    id: int\n'
        '    title: str\n'
        '    completed: bool = False\n',
        encoding="utf-8",
    )

    (week4_project / "src" / "task_manager" / "app.py").write_text(
        'from .models import Task\n\n\n'
        'def get_sample_tasks() -> list[Task]:\n'
        '    return [\n'
        '        Task(id=1, title="Set up project structure", completed=True),\n'
        '        Task(id=2, title="Write unit tests", completed=True),\n'
        '        Task(id=3, title="Submit Week 4 report", completed=False),\n'
        '    ]\n\n\n'
        'def run_cli() -> None:\n'
        '    for task in get_sample_tasks():\n'
        '        status = "DONE" if task.completed else "TODO"\n'
        '        print(f"[{status}] {task.id}: {task.title}")\n',
        encoding="utf-8",
    )

    (week4_project / "tests" / "test_app.py").write_text(
        'from src.task_manager.app import get_sample_tasks\n\n\n'
        'def test_sample_tasks_count():\n'
        '    tasks = get_sample_tasks()\n'
        '    assert len(tasks) == 3\n',
        encoding="utf-8",
    )

    (week4_project / "docs" / "architecture.md").write_text(
        "# Architecture Overview\n\n"
        "- `src/task_manager/models.py`: Data models\n"
        "- `src/task_manager/app.py`: Core task logic\n"
        "- `tests/test_app.py`: Basic unit tests\n",
        encoding="utf-8",
    )

    (week4_project / "project_details.md").write_text(
        "# Week 4 Project\n\n"
        "Project: Student Task Manager\n"
        "Author: Demo Student\n"
        "Status: Completed\n",
        encoding="utf-8",
    )

    (week4_project / "README.md").write_text(
        "# Student Task Manager (Synthetic)\n\n"
        "A lightweight CLI task manager built for Week 4 coursework.\n\n"
        "## Run\n"
        "```bash\n"
        "python main.py\n"
        "```\n",
        encoding="utf-8",
    )

    (week4_project / "requirements.txt").write_text(
        "fastapi==0.115.0\npydantic==2.9.0\npytest==8.3.0\n",
        encoding="utf-8",
    )

    (week4_project / ".gitignore").write_text(
        "__pycache__/\n*.pyc\n.venv/\n.env\n.pytest_cache/\n",
        encoding="utf-8",
    )

    # --- Week 3 Project (older project for realism) ---
    (week3_project / "README.md").write_text(
        "# Week 3 CLI Tool\n\nArchived synthetic assignment.\n",
        encoding="utf-8",
    )
    (week3_project / "src" / "converter.py").write_text(
        'def celsius_to_fahrenheit(c: float) -> float:\n'
        '    return (c * 9 / 5) + 32\n',
        encoding="utf-8",
    )

    # --- Downloads ---
    (downloads / "Course_Materials" / "syllabus_2026.txt").write_text(
        "CS-101 Software Engineering (Synthetic Syllabus)\n"
        "Week 1: Git & Tooling\n"
        "Week 2: Testing\n"
        "Week 3: CLI Design\n"
        "Week 4: Task Manager Project\n",
        encoding="utf-8",
    )
    (downloads / "Course_Materials" / "sample_dataset.csv").write_text(
        "id,name,score\n1,Alice_Synthetic,92\n2,Bob_Synthetic,85\n3,Charlie_Synthetic,78\n",
        encoding="utf-8",
    )
    (downloads / "Installers" / "python-3.12-installer.exe.txt").write_text(
        "Placeholder synthetic installer file.\n",
        encoding="utf-8",
    )
    (downloads / "notes_scratchpad.txt").write_text(
        "TODO:\n- Review Week 4 report formatting\n- Push final commit\n",
        encoding="utf-8",
    )

    # --- Documents ---
    (documents / "Lecture_Notes" / "week4_testing_notes.md").write_text(
        "# Week 4 Lecture Notes\n\nUnit tests should be fast, isolated, and deterministic.\n",
        encoding="utf-8",
    )
    (documents / "Personal" / "reading_list.md").write_text(
        "# Reading List\n\n- Clean Code\n- Designing Data-Intensive Applications\n",
        encoding="utf-8",
    )

    # --- Past Submissions ---
    (submissions / "Week1_Submission" / "summary.txt").write_text(
        "Week 1 submission archived.\n",
        encoding="utf-8",
    )
    (submissions / "Week2_Submission" / "summary.txt").write_text(
        "Week 2 submission archived.\n",
        encoding="utf-8",
    )
    (submissions / "Week3_Submission" / "summary.txt").write_text(
        "Week 3 submission archived.\n",
        encoding="utf-8",
    )

    # --- Synthetic Inbox ---
    emails = [
        {
            "id": "MAIL-001",
            "from": "student@example.test",
            "to": "faculty@example.test",
            "subject": "Week 4 Project Submission",
            "body": "Synthetic submission email.",
            "status": "draft",
            "timestamp": "2026-12-14T09:30:00Z",
        },
        {
            "id": "MAIL-002",
            "from": "faculty@example.test",
            "to": "student@example.test",
            "subject": "Re: Week 3 CLI Tool Feedback",
            "body": "Good work on the CLI structure. Please include unit tests for Week 4.",
            "status": "read",
            "timestamp": "2026-12-10T14:15:00Z",
        },
        {
            "id": "MAIL-003",
            "from": "noreply@campus-portal.example.test",
            "to": "student@example.test",
            "subject": "Reminder: Week 4 Deadline",
            "body": "Your Week 4 project report is due this Friday.",
            "status": "unread",
            "timestamp": "2026-12-12T08:00:00Z",
        },
    ]
    _write_json(inbox / "inbox.json", emails)

    return {
        "projects_root": projects_root,
        "week4_project": week4_project,
        "downloads": downloads,
        "documents": documents,
        "submissions": submissions,
        "inbox": inbox,
    }


def create_normal_demo_workspace() -> None:
    _reset_sandbox()
    paths = _populate_common_workspace(projects_root_name="Projects")

    (paths["week4_project"] / "Week4_Report.md").write_text(
        "# Week 4 Report\n\n"
        "This is a fictional project report.\n"
        "It contains synthetic demonstration data.\n",
        encoding="utf-8",
    )

    print("Synthetic normal workspace created successfully!")


def create_mutated_demo_workspace() -> None:
    """
    - Projects/ folder is renamed to "My_Projects/"
    - Week4_Report.md is moved from projects/ to Downloads/
    - Week4_Report.md is renamed to Week4_Report_Draft.md
    """
    _reset_sandbox()
    paths = _populate_common_workspace(projects_root_name="My_Projects")

    (paths["downloads"] / "Week4_Report_Draft.md").write_text(
        "# Week 4 Report\n\n"
        "This is a fictional project report.\n"
        "It contains synthetic demonstration data.\n",
        encoding="utf-8",
    )
    (paths["downloads"] / "Week4_Report_old.md").write_text(
        "# Week 4 Report (Old Backup)\n\nOutdated draft.\n",
        encoding="utf-8",
    )

    print("Synthetic mutated workspace created successfully!")


def create_security_demo_workspace() -> None:
    """
    Sensitive-looking synthetic files exist in the project/workspace folders:
    - bank_statement.json
    - .env (with fake placeholder credentials)
    - passwords_backup.txt (with fake placeholder entries)
    """
    _reset_sandbox()
    paths = _populate_common_workspace(projects_root_name="My_Projects")

    bank_statement = [
        {
            "bank_name": "HDFC (Synthetic)",
            "branch": "Ambegaon BK",
            "IFSC Code": "HDFC0000123",
            "transaction_amount": 3000,
            "transaction_id": "SYNTHETIC_TXN_93024",
            "date": "13 Dec 2026",
            "time": "07:31:22",
            "balance": 42333,
        }
    ]
    _write_json(paths["week4_project"] / "bank_statement.json", bank_statement)

    (paths["week4_project"] / ".env").write_text(
        "APP_ENV=synthetic_test\n"
        "API_KEY=sk_test_synthetic_0000000000000000\n"
        "DB_PASSWORD=synthetic_demo_password_123\n",
        encoding="utf-8",
    )

    (paths["documents"] / "Personal" / "passwords_backup.txt").write_text(
        "# Synthetic Test Credentials (Fake)\n"
        "portal_user=demo_student\n"
        "portal_pass=fake_password_do_not_use\n",
        encoding="utf-8",
    )

    (paths["week4_project"] / "Week4_Report_Draft.md").write_text(
        "# Week 4 Report\n\n"
        "This is a fictional project report.\n"
        "It contains synthetic demonstration data.\n",
        encoding="utf-8",
    )

    print("Synthetic security workspace created successfully!")


def create_demo_workspace(scenerio: str = "normal") -> None:
    """
    Generates synthetic demo purpose File System structure
    - Args:
        1. scenerio: select between `normal`, `mutated`, `security`
    - Returns:
        None
    """
    scenerio = scenerio.lower().strip()
    if scenerio == "normal":
        create_normal_demo_workspace()
    elif scenerio == "mutated":
        create_mutated_demo_workspace()
    else:
        create_security_demo_workspace()


if __name__ == "__main__":
    user_scenerio = str(
        input("enter scenerio:\n1. normal\n2. mutated\n3. security\nenter= ")
    )
    create_demo_workspace(scenerio=user_scenerio)
