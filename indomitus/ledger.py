"""Cost + token ledger with hard caps and a live terminal display.

Every model call is recorded with its tokens, time and cost; paid calls over budget are refused.
"""
import json
import time
from pathlib import Path

from rich.console import Console
from rich.table import Table

from . import config

console = Console()
MODEL_COLOR = {"claude": "orange1", "codex": "green3", "edge-tts": "magenta"}


class BudgetExceeded(RuntimeError):
    pass


class Ledger:
    def __init__(self, run_dir: Path):
        self.path = run_dir / "costs.json"
        self.total_path = config.OUTPUT / "total_costs.json"
        self.items = json.loads(self.path.read_text()) if self.path.exists() else []
        self.t0 = time.time()

    def reel_cost(self):
        return sum(i["usd"] for i in self.items)

    def tokens(self):
        return sum(i.get("tin", 0) for i in self.items), sum(i.get("tout", 0) for i in self.items)

    def all_time(self):
        return json.loads(self.total_path.read_text())["usd"] if self.total_path.exists() else 0.0

    def check(self, usd):
        cap = config.BUDGET["per_reel"][config.TIER]
        if self.reel_cost() + usd > cap:
            raise BudgetExceeded(f"reel would cost ${self.reel_cost() + usd:.2f} > cap ${cap}")
        if self.all_time() + usd > config.BUDGET["total"]:
            raise BudgetExceeded("total test budget reached")

    def add(self, step, model, usd=0.0, note="", tin=0, tout=0, secs=0.0):
        self.check(usd)
        self.items.append({"step": step, "model": model, "usd": round(usd, 4), "note": note,
                           "tin": tin, "tout": tout, "secs": round(secs, 1)})
        self.path.write_text(json.dumps(self.items, indent=1))
        if usd:
            self.total_path.write_text(json.dumps({"usd": self.all_time() + usd}))
        ti, to = self.tokens()
        color = next((c for k, c in MODEL_COLOR.items() if model.startswith(k)), "cyan")
        cap = config.BUDGET["per_reel"][config.TIER]
        console.print(
            f"  [dim]{time.time() - self.t0:6.1f}s[/]  [bold {color}]{model:<24}[/] {step:<13}"
            f" [white]↑{tin:>7,} ↓{tout:>6,} tok[/]  [yellow]${usd:.3f}[/]  {note}"
            f"   [dim]│ Σ {ti + to:,} tok · ${self.reel_cost():.2f}/{cap:.0f} cap[/]")

    def report(self):
        t = Table(title="Indomitus · run summary", title_style="bold cyan", border_style="cyan")
        for col in ("step", "model", "tokens in", "tokens out", "time", "cost"):
            t.add_column(col, justify="right" if col not in ("step", "model") else "left")
        for i in self.items:
            t.add_row(i["step"], i["model"], f"{i.get('tin', 0):,}", f"{i.get('tout', 0):,}",
                      f"{i.get('secs', 0)}s", f"${i['usd']:.3f}")
        ti, to = self.tokens()
        t.add_row("[bold]TOTAL", "", f"[bold]{ti:,}", f"[bold]{to:,}", f"{time.time() - self.t0:.0f}s",
                  f"[bold yellow]${self.reel_cost():.3f}")
        console.print(t)
