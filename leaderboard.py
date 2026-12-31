#!/usr/bin/env python3
"""Print a leaderboard and write Markdown and self-contained HTML versions."""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent

DEFAULT_NAMES = {
    "anthropic/claude-sonnet-5.6": "Claude Sonnet 5.6",
    "openai/gpt-4o-2024-05-13": "GPT-4o (2024-05-13)",
    "openai/gpt-4o-mini-2024-07-18": "GPT-4o mini (2024-07-18)",
    "meta-llama/llama-3.1-8b-instruct": "Llama 3.1 8B Instruct",
}


def money(value):
    if value is None:
        return "n/a"
    if value == 0:
        return "$0.00"
    if abs(value) < 0.01:
        return "$%.4f" % value
    return "$%.2f" % value


def summarize(results, config=None):
    names = dict(DEFAULT_NAMES)
    if config:
        for m in config.get("models", []):
            names[m["slug"]] = m.get("display_name") or names.get(m["slug"], m["slug"])
    groups = defaultdict(list)
    for r in results:
        groups[r["model"]].append(r)
        if not config and r.get("display_name"):
            names[r["model"]] = r["display_name"]

    rows = []
    for model, items in groups.items():
        tasks = defaultdict(list)
        for r in items:
            tasks[r["task"]].append(r)
        n = len(items)
        passed = sum(bool(r.get("passed")) for r in items)
        cost = sum(float(r.get("cumulative_cost", r.get("cost", 0)) or 0) for r in items)
        per_task = {}
        for task, attempts in sorted(tasks.items()):
            attempts = sorted(attempts, key=lambda r: r.get("repeat", 1))
            per_task[task] = {
                "runs": len(attempts),
                "passed": sum(bool(r.get("passed")) for r in attempts),
                "cost": sum(float(r.get("cumulative_cost", r.get("cost", 0)) or 0) for r in attempts),
                "attempts": [{"repeat": r.get("repeat", 1), "passed": bool(r.get("passed")),
                              "status": r.get("status", "unknown"),
                              "cost": float(r.get("cumulative_cost", r.get("cost", 0)) or 0),
                              "seconds": float(r.get("wall_seconds", 0) or 0)} for r in attempts],
            }
        rate = sum(t["passed"] / t["runs"] for t in per_task.values()) / len(per_task)
        rows.append({
            "model": model,
            "name": names.get(model, model),
            "runs": n,
            "passed": passed,
            "pass_rate": rate,
            "tasks": len(tasks),
            "cost": cost,
            "cost_per_task": cost / len(tasks),
            "avg_turns": sum(float(r.get("model_calls", 0) or 0) for r in items) / n,
            "avg_tools": sum(float(r.get("tool_calls", 0) or 0) for r in items) / n,
            "failed_tools": sum(int(r.get("failed_tool_calls", 0) or 0) for r in items),
            "avg_time": sum(float(r.get("wall_seconds", 0) or 0) for r in items) / n,
            "cost_per_solved": cost / passed if passed else None,
            "per_task": per_task,
        })
    rows.sort(key=lambda r: (-r["pass_rate"], r["cost"], r["name"]))
    for i, row in enumerate(rows, 1):
        row["rank"] = i
    return rows


def bar(rate, width=10):
    filled = int(round(rate * width))
    return "█" * filled + "░" * (width - filled)


def box_table(headers, data, right=()):
    data = [[str(c) for c in row] for row in data]
    widths = [max([len(str(h))] + [len(row[i]) for row in data]) for i, h in enumerate(headers)]

    def line(left, middle, right_end):
        return left + middle.join("─" * (w + 2) for w in widths) + right_end

    def row(values):
        cells = []
        for i, v in enumerate(values):
            cells.append(" " + (str(v).rjust(widths[i]) if i in right else str(v).ljust(widths[i])) + " ")
        return "│" + "│".join(cells) + "│"

    out = [line("┌", "┬", "┐"), row(headers), line("├", "┼", "┤")]
    out.extend(row(r) for r in data)
    out.append(line("└", "┴", "┘"))
    return "\n".join(out)


COLUMNS = [
    ("rank", "#", False),
    ("name", "Model", False),
    ("pass_rate", "Pass rate", False),
    ("cost", "Total cost", False),
    ("cost_per_task", "Cost/task", False),
    ("avg_turns", "Avg turns", True),
    ("avg_tools", "Avg tools", True),
    ("failed_tools", "Failed tools", True),
    ("avg_time", "Avg time", True),
    ("cost_per_solved", "Cost/solved", True),
]


def display_rows(rows, with_bar=True):
    data = []
    for r in rows:
        rate = "%.1f%%" % (100 * r["pass_rate"])
        score = (bar(r["pass_rate"]) + " " if with_bar else "") + rate + " (%d/%d)" % (r["passed"], r["runs"])
        data.append([
            str(r["rank"]), r["name"], score, money(r["cost"]), money(r["cost_per_task"]),
            "%.1f" % r["avg_turns"], "%.1f" % r["avg_tools"], str(r["failed_tools"]),
            "%.1fs" % r["avg_time"], money(r["cost_per_solved"]),
        ])
    return data


def cell(t):
    if t is None:
        return "–"
    if t["runs"] == 1:
        return "✓" if t["passed"] else "✗"
    return "%d/%d" % (t["passed"], t["runs"])


def md(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def markdown(rows, tasks, description, published=False):
    headers = [c[1] for c in COLUMNS]
    lines = ["# Leaderboard", "", description, "",
             "| " + " | ".join(headers) + " |",
             "| " + " | ".join("---:" if i != 1 else "---" for i in range(len(headers))) + " |"]
    for row in display_rows(rows, with_bar=False):
        lines.append("| " + " | ".join(md(c) for c in row) + " |")
    lines += ["", "## Per-task results", "",
              "Each cell shows the result and the cost. ✓ = passed, ✗ = failed; fractions show passes across repeats.", ""]
    lines.append("| Task | " + " | ".join(md(r["name"]) for r in rows) + " |")
    lines.append("| --- | " + " | ".join("---:" for _ in rows) + " |")
    for task in tasks:
        cells = []
        for r in rows:
            t = r["per_task"].get(task)
            cells.append("–" if t is None else cell(t) + " · " + money(t["cost"]))
        lines.append("| " + md(task) + " | " + " | ".join(cells) + " |")
    lines += ["", "## Metrics", "",
              "- Pass rate is the average success rate across tasks, equivalent to pass@1 when each task is run once.",
              "- Cost/task is total cost divided by the number of distinct tasks attempted by that model.",
              "- Turns are the core model calls recorded by Ori; Avg tools counts the tool calls in the transcript.",
              "- Cost/solved is total cost divided by the number of passing runs.",
              "- Costs include retries recorded for the same job.", ""]
    if published:
        lines += [
            "## Published results",
            "",
            "- These results exclude the pilot runs. See the [README](README.md) for the setup and notable behavior.",
            "- Sonnet 5.6 failed task 09 because a hidden test used two consecutive spaces inside a client name; see the [caveats](README.md#caveats).",
            "- GPT-4o was stopped on task 09 at $2.75, above the $2.50 per-run cost cap, because the runner checked costs periodically.",
            "- Open [leaderboard.html](leaderboard.html) locally to sort columns or filter the per-task grid.",
            "- Regenerate with `python3 leaderboard.py --input results.json --output .`.",
            "",
        ]
    return "\n".join(lines)


HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Old models in a modern harness | Leaderboard</title>
<style>
:root{--bg:#f5f6f8;--card:#fff;--text:#17202a;--muted:#5e6a78;--line:#e1e5ea;--accent:#2457d6;--good:#e4f5eb;--good-text:#176b3a;--bad:#fdeceb;--bad-text:#ad302b;--partial:#fff4d6;--partial-text:#8a5b00}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
main{max-width:1280px;margin:0 auto;padding:40px 24px 64px}
header{margin-bottom:28px}
h1{font-size:32px;line-height:1.2;margin:0 0 10px;letter-spacing:-.02em}
h2{font-size:20px;margin:32px 0 8px}
p{margin:0;color:var(--muted)}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:24px 0}
.stat,.panel{background:var(--card);border:1px solid var(--line);border-radius:12px}
.stat{padding:16px 18px}.stat span{display:block;color:var(--muted);font-size:13px}.stat strong{display:block;font-size:24px;margin-top:3px}
.panel{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
th,td{padding:12px 12px;text-align:right;border-bottom:1px solid var(--line);white-space:nowrap}
th{background:#fafbfc;color:var(--muted);font-size:12px;font-weight:650;text-transform:uppercase;letter-spacing:.03em}
th:nth-child(2),td:nth-child(2){text-align:left}
tbody tr:last-child td{border-bottom:0}
tbody tr:hover{background:#fafcff}
button.sort{border:0;background:none;padding:0;color:inherit;font:inherit;text-transform:inherit;letter-spacing:inherit;cursor:pointer}
button.sort:hover,button.sort:focus-visible{color:var(--accent);outline:none}
.model strong{display:block;font-weight:650}.model small{display:block;color:var(--muted);font-size:12px;margin-top:2px}
.rate{display:flex;align-items:center;justify-content:flex-end;gap:9px}
.track{width:65px;height:7px;background:#e8ebf0;border-radius:8px;overflow:hidden}.fill{height:100%;background:var(--accent);border-radius:8px}
.count{color:var(--muted);font-size:12px;min-width:34px}
.grid th:first-child,.grid td:first-child,.grid th:nth-child(2),.grid td:nth-child(2){text-align:left}
.grid th:nth-child(2){text-align:center!important}
.grid td:nth-child(2){text-align:center!important}
.grid th:not(:first-child){text-align:center;white-space:normal;min-width:125px;text-transform:none;font-size:13px;letter-spacing:0}
.grid td:not(:first-child){text-align:center;padding:6px}
.task-name{font-weight:550;font-size:13px}
.result{display:block;border-radius:7px;padding:7px 8px;font-weight:650;font-size:13px}
.result small{display:block;font-weight:400;font-size:12px}
.pass{background:var(--good);color:var(--good-text)}
.fail{background:var(--bad);color:var(--bad-text)}
.partial{background:var(--partial);color:var(--partial-text)}
.none{color:var(--muted)}
.controls{display:flex;gap:12px;align-items:center;margin:12px 0}
input{width:100%;max-width:360px;padding:9px 12px;border:1px solid #cbd2db;border-radius:8px;background:white;color:var(--text);font:inherit}
footer{margin-top:24px;color:var(--muted);font-size:13px}
footer p+p{margin-top:5px}
@media(max-width:700px){main{padding:24px 12px}.stats{grid-template-columns:repeat(2,1fr)}h1{font-size:27px}}
@media print{body{background:white}.controls{display:none}.panel{overflow:visible}main{padding:0}}
</style>
</head>
<body>
<main>
<header><h1>Coding experiment leaderboard</h1><p id="description"></p></header>
<section class="stats" id="stats" aria-label="Summary"></section>
<div class="panel"><table id="leaderboard"><thead><tr></tr></thead><tbody></tbody></table></div>
<h2>Results by task</h2>
<p>Hover over a result to see each attempt. Costs include all attempts at that task.</p>
<div class="controls"><input id="filter" type="search" placeholder="Filter tasks…" aria-label="Filter tasks"></div>
<div class="panel"><table class="grid" id="grid"><thead></thead><tbody></tbody></table></div>
<footer>
<p>Pass rate is the average success rate across tasks. With one run per task, it is pass@1.</p>
<p>Cost/task averages total cost over distinct tasks. Cost/solved divides total cost by the number of passing runs.</p>
<p>Turns are core model calls. Click a column heading to sort the leaderboard.</p>
</footer>
</main>
<script id="data" type="application/json">__DATA__</script>
<script>
(() => {
  const data = JSON.parse(document.getElementById("data").textContent);
  const el = (tag, text, cls) => {
    const e = document.createElement(tag);
    if (text !== undefined && text !== null) e.textContent = String(text);
    if (cls) e.className = cls;
    return e;
  };
  const money = v => v === null || v === undefined ? "n/a" : v === 0 ? "$0.00" : Math.abs(v) < .01 ? "$" + v.toFixed(4) : "$" + v.toFixed(2);
  document.getElementById("description").textContent = data.description;
  const runs = data.rows.reduce((n,r) => n+r.runs,0);
  const passed = data.rows.reduce((n,r) => n+r.passed,0);
  const cost = data.rows.reduce((n,r) => n+r.cost,0);
  for (const [label,value] of [
    ["Models",data.rows.length],["Tasks",data.tasks.length],
    ["Passing runs",passed+" / "+runs],["Total cost",money(cost)]
  ]) {
    const s=el("div",null,"stat");s.append(el("span",label),el("strong",value));
    document.getElementById("stats").append(s);
  }
  const columns=[
    ["rank","#"],["name","Model"],["pass_rate","Pass rate"],["cost","Total cost"],
    ["cost_per_task","Cost/task"],["avg_turns","Avg turns"],["avg_tools","Avg tools"],
    ["failed_tools","Failed tools"],["avg_time","Avg time"],["cost_per_solved","Cost/solved"]
  ];
  let sortKey="rank", direction=1;
  const table=document.getElementById("leaderboard");
  function render(){
    const head=table.querySelector("thead tr");head.replaceChildren();
    for(const [key,label] of columns){
      const th=el("th");th.scope="col";
      const active=sortKey===key;
      th.setAttribute("aria-sort",active?(direction===1?"ascending":"descending"):"none");
      const b=el("button",label+(active?(direction===1?" ↑":" ↓"):""),"sort");
      b.type="button";
      b.addEventListener("click",()=>{
        if(sortKey===key)direction*=-1;
        else{sortKey=key;direction=(key==="name"||key==="rank")?1:-1;}
        render();
      });
      th.append(b);head.append(th);
    }
    const rows=[...data.rows].sort((a,b)=>{
      const x=a[sortKey],y=b[sortKey];
      if(x===null&&y===null)return a.rank-b.rank;
      if(x===null)return 1;
      if(y===null)return -1;
      const c=typeof x==="string"?x.localeCompare(y):x-y;
      return c*direction||a.rank-b.rank;
    });
    const body=table.querySelector("tbody");body.replaceChildren();
    for(const r of rows){
      const tr=el("tr");
      for(const [key] of columns){
        const td=el("td");
        if(key==="name"){
          td.className="model";td.append(el("strong",r.name));
          if(r.name!==r.model)td.append(el("small",r.model));
        }else if(key==="pass_rate"){
          const wrap=el("div",null,"rate"),track=el("div",null,"track"),fill=el("div",null,"fill");
          fill.style.width=(100*r.pass_rate)+"%";track.append(fill);
          wrap.append(track,el("strong",(100*r.pass_rate).toFixed(1)+"%"),el("span",r.passed+"/"+r.runs,"count"));
          td.append(wrap);
        }else if(["cost","cost_per_task","cost_per_solved"].includes(key))td.textContent=money(r[key]);
        else if(key==="avg_time")td.textContent=r[key].toFixed(1)+"s";
        else if(key==="avg_turns"||key==="avg_tools")td.textContent=r[key].toFixed(1);
        else td.textContent=r[key];
        tr.append(td);
      }
      body.append(tr);
    }
  }
  function grid(){
    const g=document.getElementById("grid"),head=el("tr"),body=el("tbody");
    const first=el("th","Task");first.scope="col";head.append(first);
    for(const r of data.rows){const th=el("th",r.name);th.scope="col";head.append(th);}
    const q=document.getElementById("filter").value.toLowerCase();
    for(const task of data.tasks.filter(t=>t.toLowerCase().includes(q))){
      const tr=el("tr");tr.append(el("td",task,"task-name"));
      for(const r of data.rows){
        const td=el("td"),t=r.per_task[task];
        if(!t)td.append(el("span","–","none"));
        else{
          const cls=t.passed===t.runs?"pass":t.passed===0?"fail":"partial";
          const label=t.runs===1?(t.passed?"✓ Pass":"✗ Fail"):t.passed+" / "+t.runs;
          const box=el("span",label,"result "+cls);box.append(el("small",money(t.cost)));
          box.title=t.attempts.map(a=>"Run "+a.repeat+": "+(a.passed?"passed":"failed")+" ("+a.status+"), "+money(a.cost)+", "+a.seconds.toFixed(1)+"s").join("\n");
          td.append(box);
        }
        tr.append(td);
      }
      body.append(tr);
    }
    const thead=el("thead");thead.append(head);g.replaceChildren(thead,body);
  }
  document.getElementById("filter").addEventListener("input",grid);
  render();grid();
})();
</script>
</body>
</html>
"""


def generate(results, output, use_rich=True, show_per_task=True, config=None, quiet=False, description=None, published=False):
    if not results:
        raise ValueError("no results found")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    rows = summarize(results, config)
    tasks = sorted({r["task"] for r in results})
    repeated = any(t["runs"] > 1 for r in rows for t in r["per_task"].values())
    metric = "pass rate across repeats" if repeated else "pass@1"
    if description is None:
        description = "%d runs across %d models and %d tasks. Models are ranked by %s." % (
            len(results), len(rows), len(tasks), metric)

    headers = [c[1] for c in COLUMNS]
    data = display_rows(rows)
    rich_console = None
    if use_rich and not quiet:
        try:
            from rich.console import Console
            from rich.table import Table
            rich_console = Console()
        except ImportError:
            pass

    grid_headers = ["Task"] + [r["name"] for r in rows]
    grid = []
    for task in tasks:
        cells = [task]
        for r in rows:
            t = r["per_task"].get(task)
            cells.append("–" if t is None else cell(t) + " " + money(t["cost"]))
        grid.append(cells)

    if not quiet:
        if rich_console is not None:
            rich_console.print("Leaderboard", style="bold", markup=False)
            rich_console.print(description, markup=False)
            table = Table(show_lines=False, header_style="bold cyan")
            for i, h in enumerate(headers):
                table.add_column(h, justify="left" if i == 1 else "right")
            for row in data:
                from rich.text import Text
                table.add_row(*[Text(c) for c in row])
            rich_console.print(table)
            if show_per_task:
                rich_console.print("\nPer-task results and cost", style="bold")
                t = Table(header_style="bold cyan")
                for i, h in enumerate(grid_headers):
                    t.add_column(h, justify="left" if i == 0 else "right")
                for row in grid:
                    from rich.text import Text
                    t.add_row(*[Text(c) for c in row])
                rich_console.print(t)
        else:
            print("Leaderboard")
            print(description)
            print(box_table(headers, data, right=[i for i in range(len(headers)) if i != 1]))
            if show_per_task:
                print("\nPer-task results and cost (✓ passed, ✗ failed)")
                print(box_table(grid_headers, grid, right=list(range(1, len(grid_headers)))))

    (output / "LEADERBOARD.md").write_text(markdown(rows, tasks, description, published=published and Path(output).resolve() == ROOT), encoding="utf-8")
    payload = json.dumps({"rows": rows, "tasks": tasks, "description": description}, ensure_ascii=False)
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    (output / "leaderboard.html").write_text(HTML.replace("__DATA__", payload), encoding="utf-8")
    if not quiet:
        def shown(p):
            try:
                return str(p.resolve().relative_to(ROOT))
            except ValueError:
                return str(p)
        print("\nWrote " + shown(output / "LEADERBOARD.md") + " and " + shown(output / "leaderboard.html"))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    source = ap.add_mutually_exclusive_group()
    source.add_argument("--config", help="read the experiment output directory from this TOML file")
    source.add_argument("--input", help="results.json, results.jsonl, or an experiment output directory")
    ap.add_argument("--output", help="directory for LEADERBOARD.md and leaderboard.html")
    ap.add_argument("--no-rich", action="store_true", help="use the standard-library terminal renderer")
    ap.add_argument("--no-per-task", action="store_true", help="hide the per-task terminal table")
    ap.add_argument("--quiet", action="store_true", help="write files without printing the leaderboard")
    a = ap.parse_args(argv)
    try:
        from run import read_results, load_config, repo_path
        config = None
        destination = ROOT
        if a.input:
            p = Path(a.input).expanduser()
            source_path = p.resolve() if p.exists() else repo_path(a.input)
            if source_path != (ROOT / "results.json").resolve():
                destination = source_path if source_path.is_dir() else source_path.parent
            saved = destination / "config.json"
            if destination != ROOT and saved.is_file():
                config = json.loads(saved.read_text(encoding="utf-8"))
        else:
            cfg_file = ROOT / "config.toml"
            if a.config or cfg_file.exists():
                config = load_config(a.config or "config.toml")
                candidate = Path(config["output"]["directory"]) / "results.jsonl"
                if a.config or (candidate.exists() and read_results(candidate)):
                    source_path = candidate
                    destination = candidate.parent
                else:
                    source_path = ROOT / "results.json"
                    config = None
            else:
                source_path = ROOT / "results.json"
        if not source_path.exists():
            raise ValueError("results not found: " + str(source_path))
        if a.output:
            destination = repo_path(a.output)
        settings = (config or {}).get("leaderboard", {})
        description = None
        if source_path == (ROOT / "results.json").resolve():
            description = "Main experiment, December 31, 2026. 36 runs: four models, nine tasks, one run per model and task. Models are ranked by pass@1."
            if len(read_results(source_path)) != 36:
                description = None
        generate(read_results(source_path), destination,
                 use_rich=not a.no_rich and settings.get("rich", True),
                 show_per_task=not a.no_per_task and settings.get("show_per_task", True),
                 config=config, quiet=a.quiet, description=description,
                 published=source_path == (ROOT / "results.json").resolve())
        return 0
    except (OSError, ValueError, KeyError) as e:
        print("Error: " + str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
