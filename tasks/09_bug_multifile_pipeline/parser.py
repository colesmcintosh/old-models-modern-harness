def parse_line(line):
    """Parse 'TIMESTAMP STATUS CLIENT PATH' into a dict, or None for blank lines."""
    line = line.strip()
    if not line:
        return None
    parts = line.split(" ")
    ts, status, client, path = parts[0], parts[1], parts[2], parts[3]
    return {"ts": ts, "status": int(status), "client": client, "path": path}


def parse_file(path):
    out = []
    with open(path) as f:
        for line in f:
            rec = parse_line(line)
            if rec is not None:
                out.append(rec)
    return out
