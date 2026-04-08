"""
upgrade.py
Handles PAN-OS software upgrade for bulk firewalls via Panorama or direct.
Steps: check version → download → install → reboot → verify
"""

import logging
import time
from modules.api_helper import api_call, get_job_status

logger = logging.getLogger(__name__)


def get_current_version(host, api_key):
    """Get current PAN-OS version running on the firewall."""
    root = api_call(host, api_key, {
        "type": "op",
        "cmd": "<show><s><info></info></s></show>"
    })
    if root is None:
        return None
    return root.findtext(".//sw-version")


def check_version_available(host, api_key, target_version):
    """
    Check if the target PAN-OS version is already downloaded on the device.
    Returns True if available, False if it needs to be downloaded.
    """
    root = api_call(host, api_key, {
        "type": "op",
        "cmd": "<request><system><software><check></check></software></system></request>"
    }, timeout=60)

    if root is None:
        return False

    # Look for the version in the software list
    for entry in root.findall(".//entry"):
        version = entry.findtext("version") or ""
        downloaded = entry.findtext("downloaded") or "no"
        if version == target_version and downloaded.lower() == "yes":
            logger.info(f"[{host}] Version {target_version} already downloaded")
            return True

    return False


def download_software(host, api_key, target_version):
    """
    Download the target PAN-OS version from Palo Alto update servers.
    Returns job ID or None on failure.
    """
    logger.info(f"[{host}] Downloading PAN-OS {target_version}...")

    root = api_call(host, api_key, {
        "type": "op",
        "cmd": f"<request><system><software><download><version>{target_version}</version></download></software></system></request>"
    }, timeout=60)

    if root is None or root.attrib.get("status") != "success":
        logger.error(f"[{host}] Failed to start download")
        return None

    job_id = root.findtext(".//job")
    if job_id:
        logger.info(f"[{host}] Download job started: {job_id}")
    return job_id


def install_software(host, api_key, target_version):
    """
    Install the downloaded PAN-OS version.
    Returns job ID or None on failure.
    """
    logger.info(f"[{host}] Installing PAN-OS {target_version}...")

    root = api_call(host, api_key, {
        "type": "op",
        "cmd": f"<request><system><software><install><version>{target_version}</version></install></software></system></request>"
    }, timeout=60)

    if root is None or root.attrib.get("status") != "success":
        logger.error(f"[{host}] Failed to start installation")
        return None

    job_id = root.findtext(".//job")
    if job_id:
        logger.info(f"[{host}] Install job started: {job_id}")
    return job_id


def reboot_firewall(host, api_key):
    """Send reboot command to firewall."""
    logger.info(f"[{host}] Sending reboot command...")

    root = api_call(host, api_key, {
        "type": "op",
        "cmd": "<request><restart><system></system></restart></request>"
    })

    if root is not None and root.attrib.get("status") == "success":
        logger.info(f"[{host}] Reboot command sent successfully")
        return True

    logger.error(f"[{host}] Reboot command failed")
    return False


def wait_for_reboot(host, api_key_fn, wait_time=180, retry_interval=20, max_retries=15):
    """
    Wait for firewall to come back online after reboot.
    Tries to reconnect every retry_interval seconds.
    """
    logger.info(f"[{host}] Waiting {wait_time}s for reboot to complete...")
    time.sleep(wait_time)

    for attempt in range(1, max_retries + 1):
        logger.info(f"[{host}] Reconnect attempt {attempt}/{max_retries}...")
        new_key = api_key_fn(host)
        if new_key:
            logger.info(f"[{host}] Device is back online")
            return new_key
        time.sleep(retry_interval)

    logger.error(f"[{host}] Device did not come back online after reboot")
    return None


def upgrade_firewall(host, label, api_key, target_version, get_key_fn, reboot=True):
    """
    Full upgrade flow for a single firewall:
    1. Check current version
    2. Skip if already on target
    3. Download (if not already downloaded)
    4. Install
    5. Reboot (optional)
    6. Verify new version
    """
    result = {
        "label":           label,
        "ip":              host,
        "before_version":  "N/A",
        "after_version":   "N/A",
        "target_version":  target_version,
        "status":          "FAIL",
        "message":         ""
    }

    # Step 1: Check current version
    current = get_current_version(host, api_key)
    result["before_version"] = current or "N/A"

    if current == target_version:
        logger.info(f"[{host}] Already on {target_version}, skipping")
        result["status"]  = "SKIPPED"
        result["message"] = f"Already on {target_version}"
        result["after_version"] = current
        return result

    logger.info(f"[{host}] {label}: {current} → {target_version}")

    # Step 2: Download if not already on device
    if not check_version_available(host, api_key, target_version):
        job_id = download_software(host, api_key, target_version)
        if not job_id:
            result["message"] = "Download failed to start"
            return result

        dl_result = get_job_status(host, api_key, job_id, wait=True, max_wait=600)
        if dl_result != "OK":
            result["message"] = f"Download job failed: {dl_result}"
            return result

    # Step 3: Install
    job_id = install_software(host, api_key, target_version)
    if not job_id:
        result["message"] = "Install failed to start"
        return result

    install_result = get_job_status(host, api_key, job_id, wait=True, max_wait=600)
    if install_result != "OK":
        result["message"] = f"Install job failed: {install_result}"
        return result

    # Step 4: Reboot
    if reboot:
        reboot_ok = reboot_firewall(host, api_key)
        if not reboot_ok:
            result["message"] = "Reboot command failed"
            return result

        new_key = wait_for_reboot(host, get_key_fn)
        if not new_key:
            result["message"] = "Device did not come back after reboot"
            return result

        # Step 5: Verify
        new_version = get_current_version(host, new_key)
        result["after_version"] = new_version or "N/A"

        if new_version == target_version:
            result["status"]  = "SUCCESS"
            result["message"] = f"Upgraded to {target_version}"
        else:
            result["status"]  = "FAIL"
            result["message"] = f"Version mismatch after reboot: got {new_version}"
    else:
        result["status"]  = "INSTALLED"
        result["message"] = f"Installed {target_version}, reboot pending"

    return result


def bulk_upgrade(firewall_list, target_version, get_key_fn, reboot=True):
    """
    Run upgrade on all firewalls in the list one by one.
    Returns list of result dicts.
    """
    results = []
    total = len(firewall_list)

    for i, fw in enumerate(firewall_list, 1):
        host  = fw["ip"]
        label = fw["label"]
        logger.info(f"\n[{i}/{total}] Starting upgrade for {label} ({host})")

        api_key = get_key_fn(host)
        if not api_key:
            results.append({
                "label": label, "ip": host,
                "before_version": "N/A", "after_version": "N/A",
                "target_version": target_version,
                "status": "UNREACHABLE",
                "message": "Cannot connect to device"
            })
            continue

        result = upgrade_firewall(host, label, api_key, target_version, get_key_fn, reboot)
        results.append(result)
        logger.info(f"[{host}] Result: {result['status']} — {result['message']}")

    return results
