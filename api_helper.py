"""
api_helper.py
Common functions for making Palo Alto REST API calls.
All modules use this so we don't repeat the same code everywhere.
"""

import requests
import urllib3
import xml.etree.ElementTree as ET
import logging
import time

# Disable SSL warnings (firewalls use self-signed certs)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logger = logging.getLogger(__name__)


def get_api_key(host, username, password):
    """
    Generate API key from username/password.
    This key is used for all subsequent API calls.
    """
    url = f"https://{host}/api/"
    params = {
        "type": "keygen",
        "user": username,
        "password": password
    }
    try:
        response = requests.get(url, params=params, verify=False, timeout=10)
        root = ET.fromstring(response.text)
        if root.attrib.get("status") == "success":
            key = root.find(".//key").text
            logger.info(f"[{host}] API key generated successfully")
            return key
        else:
            logger.error(f"[{host}] Failed to get API key: {response.text}")
            return None
    except Exception as e:
        logger.error(f"[{host}] API key error: {e}")
        return None


def api_call(host, api_key, params, timeout=30):
    """
    Make a generic API call to a Palo Alto device.
    Returns the parsed XML root element or None on failure.
    """
    url = f"https://{host}/api/"
    params["key"] = api_key
    try:
        response = requests.get(url, params=params, verify=False, timeout=timeout)
        root = ET.fromstring(response.text)
        return root
    except requests.exceptions.Timeout:
        logger.error(f"[{host}] API call timed out")
        return None
    except requests.exceptions.ConnectionError:
        logger.error(f"[{host}] Cannot connect to {host} — check IP and network")
        return None
    except ET.ParseError:
        logger.error(f"[{host}] Invalid XML response")
        return None
    except Exception as e:
        logger.error(f"[{host}] Unexpected error: {e}")
        return None


def get_job_status(host, api_key, job_id, wait=True, interval=10, max_wait=300):
    """
    Check the status of a job (upgrade, commit, etc).
    If wait=True, keeps polling until job finishes or max_wait seconds pass.
    Returns job result: "OK", "FAIL", or "TIMEOUT"
    """
    logger.info(f"[{host}] Checking job {job_id} status...")
    elapsed = 0

    while True:
        root = api_call(host, api_key, {
            "type": "op",
            "cmd": f"<show><jobs><id>{job_id}</id></jobs></show>"
        })

        if root is None:
            return "FAIL"

        status = root.findtext(".//status")
        progress = root.findtext(".//progress") or "0"
        result = root.findtext(".//result")

        logger.info(f"[{host}] Job {job_id}: status={status}, progress={progress}%")

        if status == "FIN":
            if result == "OK":
                logger.info(f"[{host}] Job {job_id} completed successfully")
                return "OK"
            else:
                logger.error(f"[{host}] Job {job_id} failed: {result}")
                return "FAIL"

        if not wait:
            return status

        if elapsed >= max_wait:
            logger.warning(f"[{host}] Job {job_id} timed out after {max_wait}s")
            return "TIMEOUT"

        time.sleep(interval)
        elapsed += interval


def check_device_reachable(host, api_key):
    """Quick check if device is reachable and API is responding."""
    root = api_call(host, api_key, {
        "type": "op",
        "cmd": "<show><system><info></info></system></show>"
    })
    return root is not None and root.attrib.get("status") == "success"
