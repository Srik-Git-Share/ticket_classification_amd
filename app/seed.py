"""Seed the taxonomy + settings on first run. Idempotent: only fills empty tables.

Run standalone:  python -m app.seed
"""
import json

from app import store
from app.store import get_conn, _now
from config import settings

TEAMS = [
    ("Consumer Compute", "Ryzen desktop & mobile CPU/APU issues"),
    ("Workstation", "Threadripper / Ryzen PRO workstation issues"),
    ("Datacenter & Enterprise", "EPYC servers and Instinct accelerators"),
    ("Graphics & Gaming", "Radeon GPUs and Adrenalin drivers"),
    ("ROCm / Software", "ROCm compute stack, HIP, GPU software"),
    ("Embedded & FPGA", "Versal, FPGA, embedded/adaptive SoCs"),
    ("RMA & Logistics", "Hardware returns and replacements"),
    ("Billing & Accounts", "Licensing, warranty, account"),
]

# (name, description, default_team_name) -- 7 seeded; add Versal_Embedded live to demo
PRODUCT_LINES = [
    ("Ryzen", "Consumer desktop CPUs - Ryzen 9000/Zen 5, X3D gaming chips, AM5/AM4 platforms", "Consumer Compute"),
    ("Ryzen_AI_Mobile", "Laptop APUs and on-device NPUs - Ryzen AI 300, Copilot+ PCs, mobile graphics", "Consumer Compute"),
    ("Threadripper", "High-end desktop & workstation CPUs - Threadripper 9000, Ryzen PRO workstation", "Workstation"),
    ("EPYC", "Server / datacenter CPUs - EPYC 9005 Turin, 8005 edge/telco, Venice", "Datacenter & Enterprise"),
    ("Instinct", "Datacenter GPU accelerators for AI/HPC - MI300X, MI325X, MI355X, MI430X", "Datacenter & Enterprise"),
    ("Radeon", "Consumer & gaming GPUs - Radeon RX 9070 XT / 9060 XT, RDNA 4", "Graphics & Gaming"),
    ("ROCm", "Open GPU-compute software stack - HIP, libraries, kernels for Instinct/Radeon", "ROCm / Software"),
]

ISSUE_TYPES = [
    ("hardware_failure", "Won't power on, dead component, physical defect, RMA-level fault"),
    ("stability_crash", "Crashes, freezes, BSOD, reboots or hangs under load"),
    ("performance", "Slower than expected, throttling, low FPS, high latency"),
    ("driver_software_bug", "Driver errors, software defects, build/install failures"),
    ("compatibility", "Won't work with a motherboard, OS, app, or other hardware"),
    ("thermal_power", "Overheating, high temps, fan/PSU/power-delivery issues"),
    ("setup_config", "Installation, BIOS, EXPO/memory, configuration help"),
    ("licensing_account", "Activation, warranty, registration, account problems"),
    ("general_inquiry", "How-to questions, pre-sales, general information"),
]

# (product_line_name | None, issue_type_name | None, team_name, priority_order)
ROUTES = [
    (None, "hardware_failure", "RMA & Logistics", 10),
    (None, "licensing_account", "Billing & Accounts", 10),
    ("Instinct", "driver_software_bug", "ROCm / Software", 20),
]

SETTINGS = {
    "confidence_threshold": str(settings.DEFAULT_CONFIDENCE_THRESHOLD),
    "ambiguity_margin": str(settings.DEFAULT_AMBIGUITY_MARGIN),
    "sla_table": json.dumps(settings.DEFAULT_SLA_TABLE),
    "priority_bands": json.dumps(settings.DEFAULT_PRIORITY_BANDS),
}


def seed():
    store.init_db()
    with get_conn() as c:
        if c.execute("SELECT COUNT(*) FROM teams").fetchone()[0] == 0:
            for name, desc in TEAMS:
                c.execute("INSERT INTO teams(name,description,created_at) VALUES(?,?,?)",
                          (name, desc, _now()))
        tmap = {r["name"]: r["id"] for r in c.execute("SELECT id,name FROM teams")}

        if c.execute("SELECT COUNT(*) FROM product_lines").fetchone()[0] == 0:
            for name, desc, team in PRODUCT_LINES:
                c.execute("INSERT INTO product_lines(name,description,default_team_id,created_at) "
                          "VALUES(?,?,?,?)", (name, desc, tmap.get(team), _now()))

        if c.execute("SELECT COUNT(*) FROM issue_types").fetchone()[0] == 0:
            for name, desc in ISSUE_TYPES:
                c.execute("INSERT INTO issue_types(name,description,created_at) VALUES(?,?,?)",
                          (name, desc, _now()))

        plmap = {r["name"]: r["id"] for r in c.execute("SELECT id,name FROM product_lines")}
        itmap = {r["name"]: r["id"] for r in c.execute("SELECT id,name FROM issue_types")}

        if c.execute("SELECT COUNT(*) FROM routing_overrides").fetchone()[0] == 0:
            for pl, it, team, order in ROUTES:
                c.execute("INSERT INTO routing_overrides(product_line_id,issue_type_id,team_id,priority_order) "
                          "VALUES(?,?,?,?)",
                          (plmap.get(pl) if pl else None,
                           itmap.get(it) if it else None,
                           tmap.get(team), order))

        for k, v in SETTINGS.items():
            c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
    print("Seed complete:", store.stats())


if __name__ == "__main__":
    seed()
    