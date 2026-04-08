"""
schedule_job.py
Schedule any operation to run automatically at a configured time.
Uses the 'schedule' library for simplicity.

Usage:
    python schedule_job.py upgrade     # schedule upgrade at config.SCHEDULE_TIME
    python schedule_job.py commit      # schedule commit+push
    python schedule_job.py status      # schedule status check
    python schedule_job.py upgrade now # run immediately (for testing)
"""

import sys
import logging
import schedule
import time
from datetime import datetime

import config
from modules.api_helper import get_api_key
from modules.status  import check_all_status
from modules.upgrade import bulk_upgrade
from modules.commit  import run_panorama_commit_push
from modules.report  import generate_report

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(config.LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


def get_key_fn(host):
    return get_api_key(host, config.USERNAME, config.PASSWORD)


def load_hosts():
    import os
    hosts = []
    if not os.path.exists(config.HOSTS_FILE):
        logger.error(f"Hosts file not found: {config.HOSTS_FILE}")
        return hosts
    with open(config.HOSTS_FILE, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split(",")]
            hosts.append({
                "ip":    parts[0],
                "label": parts[1] if len(parts) > 1 else parts[0],
                "model": parts[2] if len(parts) > 2 else "N/A"
            })
    return hosts


def job_upgrade():
    logger.info("="*50)
    logger.info(f"SCHEDULED UPGRADE STARTED at {datetime.now()}")
    logger.info("="*50)
    hosts = load_hosts()
    if not hosts:
        logger.error("No hosts found, aborting")
        return
    results = bulk_upgrade(hosts, config.TARGET_VERSION, get_key_fn, config.AUTO_REBOOT)
    report  = generate_report("Software Upgrade", results)
    logger.info(f"Scheduled upgrade complete. Report: {report}")


def job_commit_push():
    logger.info("="*50)
    logger.info(f"SCHEDULED COMMIT+PUSH STARTED at {datetime.now()}")
    logger.info("="*50)
    api_key = get_key_fn(config.PANORAMA_HOST)
    if not api_key:
        logger.error("Cannot connect to Panorama, aborting")
        return
    desc = f"Scheduled commit-push {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    results = run_panorama_commit_push(
        config.PANORAMA_HOST,
        api_key,
        device_groups=config.DEVICE_GROUPS if config.DEVICE_GROUPS else None,
        description=desc
    )
    report = generate_report("Commit & Push", results)
    logger.info(f"Scheduled commit+push complete. Report: {report}")


def job_status():
    logger.info("="*50)
    logger.info(f"SCHEDULED STATUS CHECK STARTED at {datetime.now()}")
    logger.info("="*50)
    hosts   = load_hosts()
    results = check_all_status(hosts, get_key_fn)
    report  = generate_report("Status Check", results)
    logger.info(f"Scheduled status check complete. Report: {report}")


JOBS = {
    "upgrade": job_upgrade,
    "commit":  job_commit_push,
    "status":  job_status,
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in JOBS:
        print("Usage: python schedule_job.py [upgrade|commit|status] [now]")
        print("\nExamples:")
        print("  python schedule_job.py upgrade        # schedule at config.SCHEDULE_TIME")
        print("  python schedule_job.py commit         # schedule commit+push")
        print("  python schedule_job.py upgrade now    # run immediately (test)")
        sys.exit(1)

    operation = sys.argv[1]
    run_now   = len(sys.argv) > 2 and sys.argv[2] == "now"
    job_fn    = JOBS[operation]

    if run_now:
        print(f"Running {operation} immediately...")
        job_fn()
        return

    run_time = config.SCHEDULE_TIME
    print(f"Scheduling '{operation}' daily at {run_time}")
    print(f"Logs will be written to: {config.LOG_FILE}")
    print("Press Ctrl+C to stop.\n")

    schedule.every().day.at(run_time).do(job_fn)

    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    main()
