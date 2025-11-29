# scoring.py
from datetime import datetime, timedelta, timezone
from dateutil import parser
import math

DEFAULT_WEIGHTS = {
    "urgency": 0.35,
    "importance": 0.35,
    "effort": 0.15,
    "dependency": 0.15
}

STRATEGIES = {
    "fastest": {"urgency":0.25,"importance":0.2,"effort":0.45,"dependency":0.1},
    "high_impact": {"urgency":0.2,"importance":0.6,"effort":0.05,"dependency":0.15},
    "deadline": {"urgency":0.7,"importance":0.15,"effort":0.05,"dependency":0.1},
    "smart_balance": DEFAULT_WEIGHTS
}

def parse_date(d):
    if not d:
        return None
    try:
        return parser.isoparse(d)
    except Exception:
        return None

def detect_circular_dependencies(tasks):
    # tasks: list of dicts each containing "id" and "dependencies"
    graph = {}
    for t in tasks:
        tid = t.get("id") or t.get("title")
        graph[tid] = t.get("dependencies", [])[:]
    visited = {}
    cycles = []

    def dfs(node, stack):
        if node in visited:
            return visited[node]
        visited[node] = False
        stack.add(node)
        for nbr in graph.get(node, []):
            if nbr in stack:
                cycles.append(list(stack) + [nbr])
            else:
                dfs(nbr, stack)
        stack.remove(node)
        visited[node] = True
        return True

    for n in graph:
        if n not in visited:
            dfs(n, set())
    return cycles

def normalize(v, vmin, vmax):
    if vmax == vmin:
        return 1.0
    return max(0.0, min(1.0, (v - vmin) / (vmax - vmin)))

def score_tasks(tasks, strategy="smart_balance", custom_weights=None, now=None):
    """
    tasks: list of dicts with keys:
      id (optional), title(required), due_date (ISO string or None), estimated_hours (number), importance (1-10), dependencies (list of ids)
    strategy: one of STRATEGIES keys or "custom"
    custom_weights: dict if strategy == "custom"
    now: datetime for testability
    Returns: list of tasks with extra fields: score (float), explanation (str)
    """
    if now is None:
        now = datetime.now(timezone.utc)

    weights = STRATEGIES.get(strategy, DEFAULT_WEIGHTS).copy()
    if strategy == "custom" and custom_weights:
        weights.update(custom_weights)

    # Validate / clean inputs
    clean = []
    for t in tasks:
        title = t.get("title") or "Untitled"
        tid = t.get("id") or title
        estimated_hours = t.get("estimated_hours")
        try:
            estimated_hours = float(estimated_hours) if estimated_hours is not None else None
        except Exception:
            estimated_hours = None
        importance = t.get("importance")
        try:
            importance = float(importance) if importance is not None else 5.0
        except:
            importance = 5.0
        due_date = parse_date(t.get("due_date"))
        deps = t.get("dependencies") or []
        if not isinstance(deps, list):
            deps = []
        clean.append({
            "raw": t,
            "id": tid,
            "title": title,
            "estimated_hours": estimated_hours if estimated_hours and estimated_hours > 0 else None,
            "importance": max(1.0, min(10.0, importance)),
            "due_date": due_date,
            "dependencies": deps
        })

    # detect cycles
    cycles = detect_circular_dependencies(clean)
    # compute dependency scores: how many tasks depend on this task
    dependent_count = {}
    for t in clean:
        dependent_count[t["id"]] = 0
    for t in clean:
        for d in t["dependencies"]:
            if d in dependent_count:
                dependent_count[d] += 1

    # compute raw component values
    urgencies = []
    importances = []
    efforts = []
    dep_scores = []

    for t in clean:
        # urgency: days until due. if no due date -> low urgency
        if t["due_date"]:
            delta = t["due_date"].astimezone(timezone.utc) - now
            days = delta.total_seconds() / 86400.0
            # convert to a urgency measure where negative (past due) yields higher urgency
            # use a smooth function: urgency_raw = exp(-k * days), but for past due days>0 high
            if days < 0:
                urgency_raw = 1.0 + min(7.0, -days)/7.0  # past-due boost up to +1
            else:
                # scale so tasks due today have high urgency, far future lower
                urgency_raw = 1.0 / (1.0 + days)
        else:
            urgency_raw = 0.05  # small urgency if no due date
        urgencies.append(urgency_raw)

        importances.append(t["importance"])

        # effort: lower estimated_hours => more desirable (quick wins)
        if t["estimated_hours"] is None:
            effort_raw = 0.5  # neutral if unknown
        else:
            # We want smaller hours => higher score. Use inverse transformation:
            effort_raw = 1.0 / (1.0 + math.log1p(t["estimated_hours"]))
        efforts.append(effort_raw)

        dep_scores.append(float(dependent_count.get(t["id"], 0)))

    # normalize components
    umin, umax = min(urgencies), max(urgencies)
    imin, imax = min(importances), max(importances)
    emin, emax = min(efforts), max(efforts)
    dmin, dmax = min(dep_scores), max(dep_scores)

    results = []
    for idx, t in enumerate(clean):
        u = normalize(urgencies[idx], umin, umax)
        im = normalize(importances[idx], imin, imax)
        ef = normalize(efforts[idx], emin, emax)
        ds = normalize(dep_scores[idx], dmin, dmax)

        # Weighted sum
        score = (
            weights["urgency"] * u +
            weights["importance"] * im +
            weights["effort"] * ef +
            weights["dependency"] * ds
        )

        explanation_parts = []
        # explain urgency
        if t["due_date"]:
            days_left = (t["due_date"].astimezone(timezone.utc) - now).total_seconds() / 86400.0
            if days_left < 0:
                explanation_parts.append(f"Past due by {int(-days_left)} day(s) → urgency high.")
            elif days_left < 1:
                explanation_parts.append("Due today → high urgency.")
            else:
                explanation_parts.append(f"Due in {int(days_left)} day(s).")
        else:
            explanation_parts.append("No due date → low urgency.")

        explanation_parts.append(f"Importance: {t['importance']}/10.")
        if t["estimated_hours"] is None:
            explanation_parts.append("Effort unknown.")
        else:
            explanation_parts.append(f"Estimated {t['estimated_hours']} hour(s).")

        if dependent_count.get(t["id"], 0) > 0:
            explanation_parts.append(f"Blocks {dependent_count[t['id']]} other task(s) → higher priority.")

        # circular dependency notes
        involved_in_cycle = any(t['id'] in cycle for cycle in cycles)
        if involved_in_cycle:
            explanation_parts.append("In circular dependency → review order/resolve cycle.")

        results.append({
            "id": t["id"],
            "title": t["title"],
            "raw": t["raw"],
            "score": round(float(score), 4),
            "components": {"urgency": round(u,4),"importance":round(im,4),"effort":round(ef,4),"dependency":round(ds,4)},
            "explanation": " ".join(explanation_parts),
            "circular": involved_in_cycle
        })

    # sort by score desc, but boost past-due tasks a notch (we included in urgency)
    results.sort(key=lambda x: x["score"], reverse=True)
    return {"results": results, "cycles": cycles, "weights": weights}
