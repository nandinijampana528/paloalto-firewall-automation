"""
commit.py
Handles Panorama commit, commit-all (mass push to device groups),
and per-firewall commit operations.
"""

import logging
import time
from modules.api_helper import api_call, get_job_status

logger = logging.getLogger(__name__)


def commit_panorama(panorama_host, api_key, description="Auto commit by automation script"):
    """
    Commit pending changes on Panorama itself.
    This must be done before pushing to device groups.
    Returns job ID or None.
    """
    logger.info(f"[{panorama_host}] Committing Panorama config...")

    root = api_call(panorama_host, api_key, {
        "type": "commit",
        "cmd": f"<commit><description>{description}</description></commit>"
    }, timeout=60)

    if root is None:
        logger.error(f"[{panorama_host}] Commit request failed")
        return None

    status = root.attrib.get("status")
    if status != "success":
        msg = root.findtext(".//msg") or "unknown error"
        # "Nothing to commit" is not an error
        if "nothing to commit" in msg.lower():
            logger.info(f"[{panorama_host}] Nothing to commit on Panorama")
            return "NOTHING_TO_COMMIT"
        logger.error(f"[{panorama_host}] Commit failed: {msg}")
        return None

    job_id = root.findtext(".//job")
    logger.info(f"[{panorama_host}] Panorama commit job: {job_id}")
    return job_id


def commit_all_device_group(panorama_host, api_key, device_group, description="Auto push"):
    """
    Push (commit-all) config from Panorama to a specific device group.
    This is the 'mass push' that updates all firewalls in the group.
    Returns job ID or None.
    """
    logger.info(f"[{panorama_host}] Pushing to device group: {device_group}...")

    cmd = f"""
    <commit-all>
        <shared-policy>
            <device-group>
                <entry name="{device_group}"/>
            </device-group>
            <description>{description}</description>
        </shared-policy>
    </commit-all>
    """

    root = api_call(panorama_host, api_key, {
        "type": "commit",
        "action": "all",
        "cmd": cmd
    }, timeout=60)

    if root is None or root.attrib.get("status") != "success":
        msg = root.findtext(".//msg") if root else "no response"
        logger.error(f"[{panorama_host}] Commit-all failed: {msg}")
        return None

    job_id = root.findtext(".//job")
    logger.info(f"[{panorama_host}] Commit-all job started: {job_id}")
    return job_id


def commit_all_firewalls(panorama_host, api_key, firewall_serials, description="Auto push"):
    """
    Push config from Panorama to specific firewalls by serial number.
    More targeted than device group push.
    """
    logger.info(f"[{panorama_host}] Pushing to {len(firewall_serials)} specific firewalls...")

    serial_entries = "".join([f"<entry name='{s}'/>" for s in firewall_serials])

    cmd = f"""
    <commit-all>
        <shared-policy>
            <device>
                {serial_entries}
            </device>
            <description>{description}</description>
        </shared-policy>
    </commit-all>
    """

    root = api_call(panorama_host, api_key, {
        "type": "commit",
        "action": "all",
        "cmd": cmd
    }, timeout=60)

    if root is None or root.attrib.get("status") != "success":
        logger.error(f"[{panorama_host}] Targeted push failed")
        return None

    job_id = root.findtext(".//job")
    logger.info(f"[{panorama_host}] Targeted push job: {job_id}")
    return job_id


def get_commit_job_details(panorama_host, api_key, job_id):
    """
    Get detailed status of a commit-all job including per-device results.
    """
    root = api_call(panorama_host, api_key, {
        "type": "op",
        "cmd": f"<show><jobs><id>{job_id}</id></jobs></show>"
    })

    if root is None:
        return []

    devices = []
    for device in root.findall(".//devices/entry"):
        devices.append({
            "serial":   device.findtext("serial-no") or "N/A",
            "hostname": device.findtext("devicename") or "N/A",
            "status":   device.findtext("result") or "N/A",
            "details":  device.findtext("details") or ""
        })

    return devices


def run_panorama_commit_push(panorama_host, api_key, device_groups=None,
                              firewall_serials=None, description="Auto commit-push"):
    """
    Full commit + push flow:
    1. Commit on Panorama
    2. Wait for commit to finish
    3. Push to device groups OR specific firewalls
    4. Wait and collect per-device results

    Returns summary dict with job results.
    """
    results = {
        "panorama_host":    panorama_host,
        "commit_status":    "N/A",
        "push_status":      "N/A",
        "device_results":   [],
        "overall":          "FAIL"
    }

    # Step 1: Commit Panorama
    commit_job = commit_panorama(panorama_host, api_key, description)

    if commit_job == "NOTHING_TO_COMMIT":
        results["commit_status"] = "NOTHING_TO_COMMIT"
    elif commit_job is None:
        results["commit_status"] = "FAIL"
        return results
    else:
        commit_result = get_job_status(panorama_host, api_key, commit_job,
                                       wait=True, max_wait=300)
        results["commit_status"] = commit_result
        if commit_result != "OK":
            logger.error(f"[{panorama_host}] Panorama commit failed")
            return results

    logger.info(f"[{panorama_host}] Panorama commit done. Starting push...")

    # Step 2: Push to device groups
    if device_groups:
        all_push_results = []
        for dg in device_groups:
            push_job = commit_all_device_group(panorama_host, api_key, dg, description)
            if push_job is None:
                all_push_results.append({"device_group": dg, "status": "FAIL"})
                continue

            push_result = get_job_status(panorama_host, api_key, push_job,
                                         wait=True, max_wait=600)
            device_details = get_commit_job_details(panorama_host, api_key, push_job)

            all_push_results.append({
                "device_group":  dg,
                "job_id":        push_job,
                "status":        push_result,
                "devices":       device_details
            })
            results["device_results"].extend(device_details)

        results["push_status"] = "OK" if all(r["status"] == "OK" for r in all_push_results) else "PARTIAL"

    # Step 3: Push to specific firewalls by serial
    elif firewall_serials:
        push_job = commit_all_firewalls(panorama_host, api_key, firewall_serials, description)
        if push_job:
            push_result = get_job_status(panorama_host, api_key, push_job,
                                         wait=True, max_wait=600)
            results["push_status"] = push_result
            results["device_results"] = get_commit_job_details(panorama_host, api_key, push_job)
        else:
            results["push_status"] = "FAIL"

    results["overall"] = "SUCCESS" if results["push_status"] in ["OK", "NOTHING_TO_COMMIT"] else "FAIL"
    return results


def direct_commit_firewall(host, api_key, description="Auto commit"):
    """
    Commit directly on a standalone firewall (not via Panorama).
    """
    logger.info(f"[{host}] Committing directly on firewall...")

    root = api_call(host, api_key, {
        "type": "commit",
        "cmd": f"<commit><description>{description}</description></commit>"
    }, timeout=60)

    if root is None:
        return {"host": host, "status": "FAIL", "message": "No response"}

    status = root.attrib.get("status")
    msg = root.findtext(".//msg") or ""

    if "nothing to commit" in msg.lower():
        return {"host": host, "status": "NOTHING_TO_COMMIT", "message": msg}

    if status != "success":
        return {"host": host, "status": "FAIL", "message": msg}

    job_id = root.findtext(".//job")
    if job_id:
        result = get_job_status(host, api_key, job_id, wait=True, max_wait=300)
        return {"host": host, "status": result, "job_id": job_id, "message": ""}

    return {"host": host, "status": "OK", "message": "Committed"}
