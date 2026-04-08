"""
main.py
Entry point for Palo Alto Firewall Automation Suite.
Run: python main.py
"""

import logging
import os
import sys
from datetime import datetime

import config
from modules.api_helper import get_api_key
from modules.status  import check_all_status
from modules.upgrade import bulk_upgrade
from modules.commit  import run_panorama_commit_push, direct_commit_firewall
from modules.report  import generate_report

# ── LOGGING SETUP ─────────────────────────────────────────────────────────────
os.makedirs(config.OUTPUT_DIR, exist_ok=True)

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


# ── LOAD HOSTS ────────────────────────────────────────────────────────────────
def load_hosts(filepath):
    """Read hosts from input file. Format: IP, Label, Model (optional)"""
    if not os.path.exists(filepath):
        logger.error(f"Hosts file not found: {filepath}")
        sys.exit(1)

    hosts = []
    with open(filepath, "r") as f:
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

    logger.info(f"Loaded {len(hosts)} device(s) from {filepath}")
    return hosts


# ── API KEY HELPER ────────────────────────────────────────────────────────────
def get_key_fn(host):
    """Get API key for a host using configured credentials."""
    return get_api_key(host, config.USERNAME, config.PASSWORD)


# ── OPERATIONS ───────────────────────────────────────────────────────────────
def run_status_check(hosts):
    print("\nRunning status check on all devices...")
    results = check_all_status(hosts, get_key_fn)
    report  = generate_report("Status Check", results)
    print(f"\nStatus check complete. Report: {report}")
    return results


def run_upgrade(hosts):
    print(f"\nTarget version: {config.TARGET_VERSION}")
    print(f"Auto reboot:    {config.AUTO_REBOOT}")
    confirm = input("\nProceed with upgrade on all devices? (yes/no): ").strip().lower()
    if confirm != "yes":
        print("Upgrade cancelled.")
        return

    results = bulk_upgrade(hosts, config.TARGET_VERSION, get_key_fn, config.AUTO_REBOOT)
    report  = generate_report("Software Upgrade", results)
    print(f"\nUpgrade complete. Report: {report}")
    return results


def run_commit_push():
    print(f"\nPanorama host:  {config.PANORAMA_HOST}")
    print(f"Device groups:  {config.DEVICE_GROUPS or 'All'}")
    confirm = input("\nProceed with Panorama commit + push? (yes/no): ").strip().lower()
    if confirm != "yes":
        print("Commit cancelled.")
        return

    api_key = get_key_fn(config.PANORAMA_HOST)
    if not api_key:
        logger.error("Cannot connect to Panorama. Check IP and credentials.")
        return

    desc = f"Auto commit-push {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    results = run_panorama_commit_push(
        config.PANORAMA_HOST,
        api_key,
        device_groups=config.DEVICE_GROUPS if config.DEVICE_GROUPS else None,
        description=desc
    )

    report = generate_report("Commit & Push", results)
    print(f"\nCommit & push complete. Report: {report}")
    return results


def run_direct_commit(hosts):
    print("\nRunning direct commit on all firewalls (not via Panorama)...")
    results = []
    for fw in hosts:
        host = fw["ip"]
        key  = get_key_fn(host)
        if not key:
            results.append({"host": host, "label": fw["label"], "status": "UNREACHABLE"})
            continue
        res = direct_commit_firewall(host, key)
        res["label"] = fw["label"]
        results.append(res)
        print(f"  {fw['label']} ({host}): {res['status']}")
    print("\nDirect commit complete.")
    return results


# ── MENU ──────────────────────────────────────────────────────────────────────
def print_banner():
    print("\n" + "="*55)
    print("   Palo Alto Firewall Automation Suite")
    print("="*55)
    print(f"   Hosts file : {config.HOSTS_FILE}")
    print(f"   Panorama   : {config.PANORAMA_HOST}")
    print(f"   Log file   : {config.LOG_FILE}")
    print("="*55)


def print_menu():
    print("\n  Select operation:")
    print("  [1]  Check device status (version, HA, Panorama sync)")
    print("  [2]  Bulk software upgrade via Panorama")
    print("  [3]  Panorama commit + push to device groups")
    print("  [4]  Direct commit on all firewalls")
    print("  [5]  Exit")
    print()


def main():
    print_banner()
    hosts = load_hosts(config.HOSTS_FILE)

    if not hosts:
        print("No devices found in hosts file. Exiting.")
        sys.exit(1)

    print(f"\n  Devices loaded: {len(hosts)}")
    for fw in hosts:
        print(f"    - {fw['label']} ({fw['ip']}) [{fw['model']}]")

    while True:
        print_menu()
        choice = input("  Enter choice (1-5): ").strip()

        if choice == "1":
            run_status_check(hosts)

        elif choice == "2":
            run_upgrade(hosts)

        elif choice == "3":
            run_commit_push()

        elif choice == "4":
            run_direct_commit(hosts)

        elif choice == "5":
            print("\nExiting. Goodbye!\n")
            break

        else:
            print("  Invalid choice. Enter 1-5.")


if __name__ == "__main__":
    main()
