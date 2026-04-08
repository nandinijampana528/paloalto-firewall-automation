"""
status.py
Check firewall status: PAN-OS version, HA state, Panorama sync, connectivity.
"""

import logging
from modules.api_helper import api_call

logger = logging.getLogger(__name__)


def get_system_info(host, api_key):
    """
    Get basic system info: hostname, model, PAN-OS version, serial number.
    """
    root = api_call(host, api_key, {
        "type": "op",
        "cmd": "<show><system><info></info></system></show>"
    })

    if root is None or root.attrib.get("status") != "success":
        logger.error(f"[{host}] Failed to get system info")
        return None

    info = root.find(".//result/system")
    if info is None:
        return None

    return {
        "hostname":    info.findtext("hostname") or "N/A",
        "model":       info.findtext("model") or "N/A",
        "sw_version":  info.findtext("sw-version") or "N/A",
        "serial":      info.findtext("serial") or "N/A",
        "ip_address":  info.findtext("ip-address") or host,
        "uptime":      info.findtext("uptime") or "N/A",
    }


def get_ha_status(host, api_key):
    """
    Get HA (High Availability) state: active, passive, or standalone.
    """
    root = api_call(host, api_key, {
        "type": "op",
        "cmd": "<show><high-availability><state></state></high-availability></show>"
    })

    if root is None:
        return {"ha_enabled": False, "state": "unknown"}

    enabled = root.findtext(".//enabled") or "no"
    if enabled.lower() != "yes":
        return {"ha_enabled": False, "state": "standalone"}

    local_state = root.findtext(".//local-info/state") or "unknown"
    peer_state  = root.findtext(".//peer-info/state") or "unknown"
    sync_state  = root.findtext(".//local-info/running-sync") or "unknown"

    return {
        "ha_enabled":   True,
        "state":        local_state,
        "peer_state":   peer_state,
        "sync_state":   sync_state,
    }


def get_panorama_status(host, api_key):
    """
    Check if firewall is connected to Panorama and config is in sync.
    """
    root = api_call(host, api_key, {
        "type": "op",
        "cmd": "<show><panorama-status></panorama-status></show>"
    })

    if root is None:
        return {"connected": False, "sync": "unknown"}

    text = root.findtext(".//result") or ""

    connected = "connected" in text.lower()
    in_sync   = "in sync" in text.lower()

    return {
        "connected": connected,
        "sync":      "In Sync" if in_sync else "Out of Sync",
        "raw":       text.strip()
    }


def check_all_status(firewall_list, get_key_fn):
    """
    Run all status checks for every firewall in the list.
    Returns list of result dicts for report generation.
    """
    results = []

    for fw in firewall_list:
        host  = fw["ip"]
        label = fw["label"]
        logger.info(f"[{host}] Checking status for {label}...")

        api_key = get_key_fn(host)
        if not api_key:
            results.append({
                "label": label, "ip": host,
                "status": "UNREACHABLE",
                "hostname": "N/A", "model": "N/A",
                "sw_version": "N/A", "serial": "N/A", "uptime": "N/A",
                "ha_state": "N/A", "panorama_connected": False,
                "panorama_sync": "N/A"
            })
            continue

        sys_info = get_system_info(host, api_key) or {}
        ha       = get_ha_status(host, api_key)
        panorama = get_panorama_status(host, api_key)

        results.append({
            "label":               label,
            "ip":                  host,
            "status":              "OK",
            "hostname":            sys_info.get("hostname", "N/A"),
            "model":               sys_info.get("model", "N/A"),
            "sw_version":          sys_info.get("sw_version", "N/A"),
            "serial":              sys_info.get("serial", "N/A"),
            "uptime":              sys_info.get("uptime", "N/A"),
            "ha_state":            ha.get("state", "N/A"),
            "panorama_connected":  panorama.get("connected", False),
            "panorama_sync":       panorama.get("sync", "N/A"),
        })

        logger.info(f"[{host}] {label}: {sys_info.get('sw_version','?')} | HA={ha.get('state','?')} | Panorama={panorama.get('sync','?')}")

    return results
