"""
config.py
Centralized configuration — credentials, file paths, settings.
Edit this file before running the tool.
"""

# ── CREDENTIALS ──────────────────────────────────────────────────────────────
# Username and password for Palo Alto API access
# All devices in hosts.txt must share these credentials
# (or modify get_key_fn in main.py for per-device credentials)

USERNAME = "admin"
PASSWORD = "your_password_here"

# ── PANORAMA ──────────────────────────────────────────────────────────────────
# IP or hostname of your Panorama management server
PANORAMA_HOST = "10.0.0.1"

# Device groups to push to during commit-all
# Leave empty [] to push to all device groups
DEVICE_GROUPS = ["Branch-Firewalls", "DC-Firewalls"]

# ── UPGRADE SETTINGS ─────────────────────────────────────────────────────────
# Target PAN-OS version for bulk upgrade
TARGET_VERSION = "10.2.4"

# Reboot firewalls after install? Set False to install and reboot manually later
AUTO_REBOOT = True

# How long to wait (seconds) for device to come back after reboot
REBOOT_WAIT_TIME = 180

# ── FILE PATHS ───────────────────────────────────────────────────────────────
HOSTS_FILE  = "hosts.txt"
OUTPUT_DIR  = "output"
LOG_FILE    = "automation.log"

# ── API SETTINGS ─────────────────────────────────────────────────────────────
# Timeout in seconds for API calls
API_TIMEOUT = 30

# Max time (seconds) to wait for upgrade/commit jobs to finish
JOB_MAX_WAIT = 600

# Interval (seconds) between job status checks
JOB_POLL_INTERVAL = 10

# ── SCHEDULER ────────────────────────────────────────────────────────────────
# Time to run the scheduled job (24h format)
SCHEDULE_TIME = "02:00"   # 2:00 AM
