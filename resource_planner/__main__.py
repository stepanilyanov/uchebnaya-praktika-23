import argparse
import json
import os
from pathlib import Path
from .core import calculate


def main():
    parser = argparse.ArgumentParser(description="Планировщик ресурсов — вариант 23")
    parser.add_argument("--input", default="data/demo.json")
    parser.add_argument("--output", default="results/plan.json")
    parser.add_argument("--dsn", default=os.environ.get("PLANNER_DSN"))
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--port", type=int, default=8091)
    args = parser.parse_args()
    if args.serve:
        from .web import serve
        serve(args.input, args.port)
        return
    try:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
        result = calculate(data)
        if args.dsn:
            from .storage import save
            result["run_id"] = save(args.dsn, data, result)
        target = Path(args.output)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(result["summary"], ensure_ascii=False))
        for row in result["recommendations"]:
            print(f"{row['job_id']}: {row['status']}; {row['node_id']}; {row['start']}–{row['end']} мин")
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Ошибка: {exc}\n")


if __name__ == "__main__":
    main()
