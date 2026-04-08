# Palo Alto Firewall Automation Suite

A Python tool I built to automate bulk firewall management tasks on Palo Alto VM-100 and VM-200 firewalls via the REST API. At work I was doing these tasks manually — checking versions, pushing configs, running upgrades one by one. This tool lets you do all of it from a single script by just listing your firewall IPs in a text file.

---

## What it does

### 1. Status Check
Connects to every firewall in your list and pulls:
- Current PAN-OS version
- Device model and hostname
- HA state (active / passive / standalone)
- Panorama connection status
- Config sync state (in sync / out of sync)
- Uptime

Saves everything to an HTML report so you have a clean overview of your entire firewall estate.

### 2. Bulk Software Upgrade
Upgrades PAN-OS on multiple firewalls in one go:
- Checks current version — skips devices already on target
- Downloads the target version if not already on the device
- Installs the software
- Reboots and waits for the device to come back online
- Verifies the new version after reboot
- Saves a before/after report showing what changed on each device

You can also set `AUTO_REBOOT = False` in config to install without rebooting — useful when you want to upgrade during the day and reboot during a maintenance window.

### 3. Panorama Commit + Push (Mass Push)
The two-step push that was always the most repetitive part:
- Commits pending changes on Panorama itself
- Runs commit-all to push the config to device groups (or specific firewalls)
- Polls the job until it finishes
- Collects per-device push results (which firewalls got the config, which failed)

You can specify multiple device groups in `config.py` and it will push to each one.

### 4. Direct Commit on Firewalls
For standalone firewalls not managed by Panorama — commits directly on each device.

### 5. Scheduled Runs
Run any operation automatically at a set time using the scheduler script. I used to schedule upgrades at 2 AM so the reboots happened overnight without any manual work.

---

## Project structure

```
paloalto-firewall-automation/
├── main.py               # Run this — interactive menu
├── schedule_job.py       # Schedule any operation at a set time
├── config.py             # Your credentials and settings (don't commit this)
├── hosts.txt             # Input: list of firewall IPs
├── requirements.txt
├── modules/
│   ├── api_helper.py     # API key generation, generic API calls, job polling
│   ├── status.py         # Status check functions
│   ├── upgrade.py        # Download, install, reboot, verify
│   ├── commit.py         # Panorama commit, commit-all, direct commit
│   └── report.py         # HTML report generation
├── output/               # Reports are saved here (auto-created)
└── README.md
```

---

## Setup

**Install dependencies:**
```bash
pip install -r requirements.txt
```

**Edit `config.py` with your details:**
```python
USERNAME      = "admin"
PASSWORD      = "your_password"
PANORAMA_HOST = "10.0.0.1"
DEVICE_GROUPS = ["Branch-Firewalls", "DC-Firewalls"]
TARGET_VERSION = "10.2.4"
SCHEDULE_TIME  = "02:00"
```

**Edit `hosts.txt` with your firewall IPs:**
```
192.168.1.10, FW-BRANCH-01, VM-100
192.168.1.11, FW-BRANCH-02, VM-100
10.10.1.1,    FW-DC-01,     VM-200
```

**Run the tool:**
```bash
python main.py
```

You'll see a menu like this:
```
  Select operation:
  [1]  Check device status (version, HA, Panorama sync)
  [2]  Bulk software upgrade via Panorama
  [3]  Panorama commit + push to device groups
  [4]  Direct commit on all firewalls
  [5]  Exit
```

---

## Scheduling automated runs

**Schedule an upgrade at 2 AM daily:**
```bash
python schedule_job.py upgrade
```

**Schedule a commit+push:**
```bash
python schedule_job.py commit
```

**Test a job immediately without waiting:**
```bash
python schedule_job.py upgrade now
python schedule_job.py status now
```

To run it permanently in the background on Linux:
```bash
nohup python schedule_job.py upgrade &
```

On Windows, use Task Scheduler to run the script at your chosen time.

---

## Output reports

After every operation, an HTML report is saved in the `output/` folder. Open it in any browser.

The report shows:
- Summary cards (total / success / failed / skipped)
- Per-device table with all relevant details
- Color-coded status badges (green = success, red = failed, yellow = pending)

---

## How the API works (quick overview)

Palo Alto firewalls expose an XML-based REST API on port 443. Every call follows the same pattern:

1. **Get API key** — POST credentials to `/api/?type=keygen`, get back a key
2. **Make API call** — GET `/api/?type=op&cmd=...&key=...`
3. **Parse XML response** — check `status="success"` and extract data from the XML tree
4. **Poll job status** — long-running tasks (download, install, commit) return a job ID that you poll until it finishes

The `modules/api_helper.py` handles all of this so the other modules stay clean.

---

## Notes

- SSL verification is disabled because firewalls use self-signed certificates — this is normal in internal network environments
- All devices in `hosts.txt` use the credentials set in `config.py`. If different devices have different passwords, you can modify the `get_key_fn` function in `main.py`
- `config.py` is in `.gitignore` so your credentials are never pushed to GitHub. Copy `config.py` manually on each machine you use this on

---

## Tech used

Python 3, `requests`, `xml.etree.ElementTree`, `jinja2`, `schedule`, `logging`

Tested with VM-100 and VM-200 firewalls running PAN-OS 9.x and 10.x, managed via Panorama.

---

## Author

Nandini Jampana — nandinijampana528@gmail.com
