"""Чистые расчёты; время — целые минуты от начала горизонта, энергия — кВт·ч."""
from copy import deepcopy
from math import isfinite

RESOURCES = ("cpu", "ram_gb", "disk_gb")


def number(obj, key, *, positive=False, integer=False):
    value = obj.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ValueError(f"{key}: требуется конечное число")
    if value < 0 or (positive and value == 0) or (integer and int(value) != value):
        raise ValueError(f"{key}: недопустимое значение {value}")
    return value


def records(data, key):
    items = data.get(key)
    if not isinstance(items, list):
        raise ValueError(f"{key}: требуется список")
    ids = set()
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"]:
            raise ValueError(f"{key}: требуется непустой строковый id")
        if item["id"] in ids:
            raise ValueError(f"{key}: повторный id {item['id']}")
        ids.add(item["id"])
    return items


def validate(data):
    if not isinstance(data, dict):
        raise ValueError("Вход должен быть JSON-объектом")
    horizon = number(data, "horizon_minutes", positive=True, integer=True)
    for node in records(data, "nodes"):
        for r in RESOURCES:
            number(node, r, positive=True, integer=r == "cpu")
        idle = number(node, "idle_w")
        if number(node, "peak_w") < idle:
            raise ValueError("Пиковая мощность меньше мощности простоя")
        if not isinstance(node.get("enabled"), bool):
            raise ValueError("enabled должен быть логическим")
    for job in records(data, "jobs"):
        for r in RESOURCES:
            number(job, r, positive=True, integer=r == "cpu")
        duration = number(job, "duration_minutes", positive=True, integer=True)
        release = number(job, "release_minutes", integer=True)
        deadline = number(job, "deadline_minutes", positive=True, integer=True)
        priority = number(job, "priority", positive=True, integer=True)
        if priority > 3 or release >= deadline or deadline > horizon:
            raise ValueError(f"Некорректные сроки или приоритет: {job['id']}")
        # Задача длиннее допустимого окна корректна как заявка, но не размещается.
    for device in records(data, "devices"):
        number(device, "count", positive=True, integer=True)
        number(device, "power_w")
        if number(device, "hours") > horizon / 60:
            raise ValueError("Время работы устройства выходит за горизонт")
    return data


def usage_at(allocations, minute):
    return {r: sum(a[r] for a in allocations if a["start"] <= minute < a["end"])
            for r in RESOURCES}


def feasible(node, job, start, allocations):
    end = start + job["duration_minutes"]
    if end > job["deadline_minutes"]:
        return False
    # Полуоткрытые интервалы: окончание одной работы допускает начало следующей.
    points = {start} | {a["start"] for a in allocations if start < a["start"] < end}
    return all(all(usage_at(allocations, t)[r] + job[r] <= node[r]
                   for r in RESOURCES) for t in points)


def calculate(data):
    validate(data)
    data = deepcopy(data)
    horizon = data["horizon_minutes"]
    nodes = sorted(data["nodes"], key=lambda x: x["id"])
    schedule = {n["id"]: [] for n in nodes}
    recommendations = []
    for job in sorted(data["jobs"], key=lambda j: (j["priority"], j["deadline_minutes"], j["id"])):
        options = []
        for node in nodes:
            if not node["enabled"] or any(job[r] > node[r] for r in RESOURCES):
                continue
            existing = schedule[node["id"]]
            starts = sorted({job["release_minutes"]} |
                            {a["end"] for a in existing if a["end"] >= job["release_minutes"]})
            for start in starts:
                if feasible(node, job, start, existing):
                    extra_kwh = ((node["peak_w"] - node["idle_w"]) * job["cpu"] /
                                 node["cpu"] * job["duration_minutes"] / 60 / 1000)
                    options.append((start, extra_kwh, node["id"]))
                    break
        row = {"job_id": job["id"], "priority": job["priority"], "requires_approval": True}
        if not options:
            row.update(status="no_capacity", node_id=None, start=None, end=None,
                       reason="Нет узла и интервала, удовлетворяющих CPU, RAM, диску и сроку")
        else:
            start, extra_kwh, node_id = min(options)
            allocation = {r: job[r] for r in RESOURCES}
            allocation.update(job_id=job["id"], start=start, end=start + job["duration_minutes"])
            schedule[node_id].append(allocation)
            row.update(status="proposed", node_id=node_id, start=allocation["start"], end=allocation["end"],
                       incremental_energy_kwh=round(extra_kwh, 6),
                       reason="Самое раннее допустимое начало; затем минимум добавочной энергии; затем id узла")
        recommendations.append(row)
    energy = []
    for node in nodes:
        if not node["enabled"]:
            continue
        allocations = schedule[node["id"]]
        cpu_minutes = sum(a["cpu"] * (a["end"] - a["start"]) for a in allocations)
        base = node["idle_w"] * horizon / 60 / 1000
        dynamic = (node["peak_w"] - node["idle_w"]) * cpu_minutes / node["cpu"] / 60 / 1000
        energy.append({"id": node["id"], "kind": "compute", "peak_group_w": node["peak_w"],
                       "energy_kwh": round(base + dynamic, 6), "peak_energy_kwh": node["peak_w"] * horizon / 60 / 1000})
    for device in data["devices"]:
        power = device["count"] * device["power_w"]
        energy.append({"id": device["id"], "kind": "auxiliary", "peak_group_w": power,
                       "energy_kwh": power * device["hours"] / 1000,
                       "peak_energy_kwh": power * device["hours"] / 1000})
    return {"horizon_minutes": horizon, "recommendations": recommendations,
            "allocations": schedule, "energy": energy,
            "summary": {"jobs": len(recommendations),
                        "proposed": sum(r["status"] == "proposed" for r in recommendations),
                        "deferred": sum(r["status"] == "no_capacity" for r in recommendations),
                        "peak_group_w": sum(e["peak_group_w"] for e in energy),
                        "peak_energy_kwh": round(sum(e["peak_energy_kwh"] for e in energy), 6),
                        "model_energy_kwh": round(sum(e["energy_kwh"] for e in energy), 6)},
            "assumptions": ["Учебные мощности; измерения оборудования не выполнялись",
                            "Все включённые серверы работают весь горизонт",
                            "Мощность сервера линейно зависит от занятой доли CPU",
                            "RAM и диск проверяются как ограничения, их мощность отдельно не моделируется",
                            "Жадный алгоритм не гарантирует глобальный оптимум; требуется утверждение"]}
