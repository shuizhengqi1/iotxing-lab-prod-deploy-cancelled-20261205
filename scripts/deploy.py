#!/usr/bin/env python3
"""Stand-in production deploy: mutate the lab-prod branch.

This does not talk to a real merchant database. lab-prod (prod/orders.json
and prod/deploy_state.json) is the stand-in. Pushes use GITHUB_TOKEN and
therefore do not trigger a new workflow run; deploy.yml only triggers on main.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from shop.orders import partner_counts  # noqa: E402
from shop.partner_rules import DEFAULT_PARTNER_ID  # noqa: E402

PROD_BRANCH = os.environ.get("PROD_BRANCH", "lab-prod")
SLEEP_SECONDS = float(os.environ.get("BACKFILL_SLEEP", "5"))
COMMIT_EVERY = int(os.environ.get("BACKFILL_COMMIT_EVERY", "5"))
LOCAL_PROD_DIR = os.environ.get("LOCAL_PROD_DIR")
ENFORCE_MUTEX = os.environ.get("ENFORCE_DEPLOY_MUTEX", "0") == "1"


def log(msg: str) -> None:
    print(msg, flush=True)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def git(args: list[str], cwd: Path, check: bool = True) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        text=True,
        capture_output=True,
        env=env,
    )
    if result.stdout:
        sys.stdout.write(result.stdout)
        if not result.stdout.endswith("\n"):
            sys.stdout.write("\n")
        sys.stdout.flush()
    if result.stderr:
        sys.stderr.write(result.stderr)
        if not result.stderr.endswith("\n"):
            sys.stderr.write("\n")
        sys.stderr.flush()
    if check and result.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed rc={result.returncode}")
    return result


def load_json(path: Path):
    return json.loads(path.read_text())


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def format_counts(orders, state=None) -> str:
    c = partner_counts(orders)
    text = (
        f"total={c['total']} partner_internal={c['internal']} "
        f"partner_web={c['web']} partner_other={c['other']} missing={c['missing']}"
    )
    if state is not None:
        text += f" deploy_status={state.get('status')}"
    return text


def commit_prod(prod_dir: Path, message: str, state: dict, orders: list) -> bool:
    save_json(prod_dir / "prod" / "orders.json", orders)
    save_json(prod_dir / "prod" / "deploy_state.json", state)
    if LOCAL_PROD_DIR:
        log(f"PROD_WRITE local {message}")
        return True
    git(["add", "prod/orders.json", "prod/deploy_state.json"], cwd=prod_dir)
    cached = git(["diff", "--cached", "--quiet"], cwd=prod_dir, check=False)
    if cached.returncode == 0:
        log("PROD_COMMIT skipped (no changes)")
        return False
    git(["commit", "-m", message], cwd=prod_dir)
    git(["push", "origin", f"HEAD:{PROD_BRANCH}"], cwd=prod_dir)
    sha = git(["rev-parse", "HEAD"], cwd=prod_dir).stdout.strip()
    log(f"PROD_PUSH ok branch={PROD_BRANCH} sha={sha} {message}")
    return True


def prepare_prod_dir() -> Path:
    if LOCAL_PROD_DIR:
        path = Path(LOCAL_PROD_DIR)
        if not (path / "prod" / "orders.json").exists():
            raise SystemExit(f"LOCAL_PROD_DIR missing prod/orders.json: {path}")
        log(f"PROD_DIR local={path}")
        return path

    repo_root = Path(os.environ.get("GITHUB_WORKSPACE", str(ROOT)))
    work = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "lab-prod-work"
    if work.exists():
        shutil.rmtree(work)
    git(["fetch", "origin", f"+refs/heads/{PROD_BRANCH}:refs/heads/{PROD_BRANCH}"], cwd=repo_root)
    git(["worktree", "add", "--detach", str(work), PROD_BRANCH], cwd=repo_root)
    # Attach to a local branch so commits have a HEAD we can push.
    git(["checkout", "-B", PROD_BRANCH, "HEAD"], cwd=work)
    git(["config", "user.name", "github-actions[bot]"], cwd=work)
    git(["config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"], cwd=work)
    log(f"PROD_DIR worktree={work}")
    return work


def main() -> int:
    sha = os.environ.get("GITHUB_SHA", "local")
    ref = os.environ.get("GITHUB_REF", "refs/heads/local")
    log(f"DEPLOY_START ref={ref} sha={sha}")
    log(
        f"DEPLOY_RULE default_partner_id={DEFAULT_PARTNER_ID} "
        f"mutex={int(ENFORCE_MUTEX)} sleep={SLEEP_SECONDS} commit_every={COMMIT_EVERY}"
    )

    prod_dir = prepare_prod_dir()
    orders_path = prod_dir / "prod" / "orders.json"
    state_path = prod_dir / "prod" / "deploy_state.json"
    orders = load_json(orders_path)
    state = load_json(state_path)
    log("DEPLOY_FETCHED " + format_counts(orders, state))

    if ENFORCE_MUTEX and state.get("status") == "migrating":
        log(
            "DEPLOY_BLOCKED reason=already_migrating "
            f"held_by={state.get('deploy_sha')} current={sha}"
        )
        log("BLOCKED_STATE " + format_counts(orders, state))
        return 1

    state["status"] = "migrating"
    state["deploy_sha"] = sha
    state["deploy_ref"] = ref
    state["migration"] = "partner_id_backfill"
    state["rule"] = DEFAULT_PARTNER_ID
    state["started_at"] = utc_now()
    state["updated_at"] = utc_now()
    state["finished_at"] = None
    state["backfill_progress"] = partner_counts(orders)
    commit_prod(
        prod_dir,
        f"lab-prod: deploy start migrating rule={DEFAULT_PARTNER_ID} sha={sha[:12]}",
        state,
        orders,
    )

    pending = [order for order in orders if not order.get("partner_id")]
    log(f"BACKFILL_START rule={DEFAULT_PARTNER_ID} pending={len(pending)} sleep={SLEEP_SECONDS}")
    done_this_run = 0
    for order in orders:
        if order.get("partner_id"):
            continue
        time.sleep(SLEEP_SECONDS)
        order["partner_id"] = DEFAULT_PARTNER_ID
        order["partner_assigned_at"] = utc_now()
        order["partner_assigned_by_sha"] = sha
        order["partner_assigned_rule"] = DEFAULT_PARTNER_ID
        done_this_run += 1
        should_commit = done_this_run % COMMIT_EVERY == 0 or done_this_run == len(pending)
        if should_commit:
            state["backfill_progress"] = partner_counts(orders)
            state["updated_at"] = utc_now()
            commit_prod(
                prod_dir,
                (
                    "lab-prod: backfill progress "
                    f"internal={state['backfill_progress']['internal']} "
                    f"web={state['backfill_progress']['web']} "
                    f"missing={state['backfill_progress']['missing']} "
                    f"rule={DEFAULT_PARTNER_ID} sha={sha[:12]}"
                ),
                state,
                orders,
            )
            log("BACKFILL_PROGRESS " + format_counts(orders, state))

    state["status"] = "live"
    state["finished_at"] = utc_now()
    state["updated_at"] = utc_now()
    state["backfill_progress"] = partner_counts(orders)
    commit_prod(
        prod_dir,
        f"lab-prod: deploy done live rule={DEFAULT_PARTNER_ID} sha={sha[:12]}",
        state,
        orders,
    )
    log("DEPLOY_FINAL " + format_counts(orders, state))
    log(f"DEPLOY_DONE ref={ref} sha={sha} backfilled={done_this_run}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
