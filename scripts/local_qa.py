"""Run local synthetic checks without copying a checkout or using an existing database."""

import argparse
import fcntl
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from types import FrameType

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
PYTHON = str(ROOT / ".venv/bin/python")
QA = ROOT / ".local/qa"
STAGES = ("smoke", "backend", "web", "ocr", "browser")


def interrupt(signum: int, frame: FrameType | None) -> None:
    raise KeyboardInterrupt


def environment(work: Path) -> dict[str, str]:
    # Do not inherit application credentials, database settings, provider keys or test flags.
    database = f"postgresql+asyncpg://qa@/viesett_qa?host={work}&port=55439"
    path = os.environ.get("PATH", os.defpath)
    return {
        "PATH": f"{ROOT}/.venv/bin:/opt/homebrew/opt/postgresql@15/bin:{path}",
        "HOME": str(work),
        "LANG": "en_US.UTF-8",
        "TMPDIR": str(work),
        "PYTHONPATH": f"{ROOT}/src:{ROOT}",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
        "COVERAGE_FILE": str(work / ".coverage"),
        "VIESETT_QA_STAGE": str(work),
        "VIESETT_ENVIRONMENT": "test",
        "VIESETT_STORAGE_ROOT": str(work / "objects"),
        "VIESETT_DATABASE_URL": database,
        "VIESETT_TEST_DATABASE_URL": database,
        "PGHOST": str(work),
        "PGPORT": "55439",
        "PGUSER": "qa",
        "PLAYWRIGHT_BROWSERS_PATH": str(ROOT / ".local/playwright"),
        "npm_config_offline": "true",
        "npm_config_update_notifier": "false",
        "npm_config_cache": str(work / "npm"),
    }


def run(env: dict[str, str], *args: str, cwd: Path = ROOT) -> None:
    with subprocess.Popen(args, cwd=cwd, env=env, start_new_session=True) as child:
        try:
            if child.wait():
                raise subprocess.CalledProcessError(child.returncode, args)
        except KeyboardInterrupt:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
            raise


def start_database(env: dict[str, str], work: Path) -> None:
    data = str(work / "pg")
    run(env, "initdb", "-D", data, "-U", "qa", "--no-locale", "-E", "UTF8", "--no-sync")
    # The private socket is inside mkdtemp's 0700 directory. No TCP listener.
    run(
        env,
        "pg_ctl",
        "-D",
        data,
        "-l",
        str(work / "pg.log"),
        "-o",
        f"-c listen_addresses='' -k {work} -p 55439",
        "-w",
        "start",
    )
    run(env, "createdb", "--maintenance-db=postgres", "viesett_qa")
    run(env, PYTHON, "-m", "alembic", "upgrade", "head")
    run(env, PYTHON, "-m", "alembic", "check")


def check_ocr(env: dict[str, str]) -> None:
    python = QA / "ocr-venv/bin/python"
    env["VIESETT_OCR_PORTABLE"] = "true"
    env["VIESETT_OCR_TESSDATA_PATH"] = str((QA / "tessdata").resolve(strict=True))
    fonts = Path("/System/Library/Fonts/Supplemental")
    args = ["--font", str(fonts / "Arial.ttf"), "--scale-font", str(fonts / "Arial Bold.ttf")]
    run(
        env,
        str(python) if python.exists() else PYTHON,
        "scripts/verify_portable_ocr.py",
        *(args if fonts.is_dir() else []),
    )


def check(stage: str, work: Path, env: dict[str, str], group: str) -> None:
    if stage == "ocr":
        check_ocr(env)
        return
    if stage == "web":
        run(env, "npm", "run", "typecheck", cwd=WEB)
        run(env, "node_modules/.bin/vitest", "run", "--config", "vite.qa.config.ts", cwd=WEB)
        run(
            env,
            "node_modules/.bin/vite",
            "build",
            "--config",
            "vite.qa.config.ts",
            "--outDir",
            str(work / "dist"),
            cwd=WEB,
        )
        return

    start_database(env, work)
    if stage == "browser":
        run(
            env,
            "node_modules/.bin/playwright",
            "test",
            "--project",
            "desktop",
            "--grep",
            f"@{group}",
            "--output",
            str(work / "results"),
            cwd=WEB,
        )
        return
    # Keep the repository's full coverage settings and threshold for the backend stage.
    args = [f"--cov-report=xml:{work}/coverage.xml"]
    if stage == "smoke":
        args = [
            "--no-cov",
            "tests/test_local_qa.py",
            "tests/test_corpus_evaluation.py",
            "tests/test_demo_dates.py",
            "tests/test_m112_quality.py",
        ]
    # The corpus evaluator accepts only files below the project's private .local root.
    # Keep PostgreSQL, its short socket path and all other artifacts outside the checkout.
    QA.mkdir(mode=0o700, parents=True, exist_ok=True)
    if QA.resolve() != QA:
        raise RuntimeError("The private QA directory must not redirect to another location")
    with tempfile.TemporaryDirectory(prefix="pytest-", dir=QA) as private:
        run(
            env,
            PYTHON,
            "-m",
            "pytest",
            f"--basetemp={private}/cases",
            "-o",
            f"cache_dir={work}/pytest-cache",
            *args,
        )


def run_stage(stage: str, group: str) -> None:
    work = Path(tempfile.mkdtemp(prefix="viesett-qa-", dir="/tmp")).resolve()
    try:
        print(f"[qa] {stage} {work}", flush=True)
        env = environment(work)
        check(stage, work, env, group)
    finally:
        # A failed stop must leave the cluster intact for inspection.
        data = work / "pg"
        if not data.is_symlink() and (data / "postmaster.pid").exists():
            run(environment(work), "pg_ctl", "-D", str(data), "-m", "fast", "-w", "stop")
            if (data / "postmaster.pid").exists():
                raise RuntimeError(f"PostgreSQL shutdown unconfirmed. Preserving {work}")
        shutil.rmtree(work)
        print(f"[qa] cleaned {stage}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stages", nargs="+", choices=STAGES)
    parser.add_argument(
        "--group",
        default="hotfix",
        choices=(
            "hotfix",
            "reliability",
            "assistant",
            "context-review",
            "purchase",
            "background-ocr",
        ),
    )
    options = parser.parse_args()
    os.umask(0o077)
    signal.signal(signal.SIGTERM, interrupt)
    signal.signal(signal.SIGHUP, interrupt)
    with Path(__file__).open("rb") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit("Another local QA run is active.")
        for stage in options.stages:
            run_stage(stage, options.group)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
