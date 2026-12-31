def summarize(records):
    by_client = {}
    errors = 0
    for r in records:
        by_client[r["client"]] = by_client.get(r["client"], 0) + 1
        if r["status"] >= 500:
            errors += 1
    return {"requests": len(records), "errors": errors, "by_client": by_client}


def format_summary(s):
    lines = [f"requests: {s['requests']}", f"errors: {s['errors']}", "by_client:"]
    for client in sorted(s["by_client"]):
        lines.append(f"  {client}: {s['by_client'][client]}")
    return "\n".join(lines)
