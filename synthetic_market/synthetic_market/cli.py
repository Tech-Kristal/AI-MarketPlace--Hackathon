from __future__ import annotations

import argparse
import sys
from typing import Optional

import pandas as pd
from pydantic import ValidationError

from . import analytics
from .config import api_key_source, database_path, mask_key, resolve_api_key
from .engine import parse_price_list
from .models import Product, ProviderMode
from .providers import ProviderError, create_provider
from .services import AppContext


def _print_table(frame) -> None:
    if frame is None or len(frame) == 0:
        print("(no rows)")
        return
    print(frame.to_string(index=False))


def _progress(done: int, total: int) -> None:
    if total and (done == total or done % max(1, total // 10) == 0):
        print(f"  progress: {done}/{total}")


def cmd_populate(ctx: AppContext, args) -> int:
    pop = ctx.service.create_population(args.name, args.size, args.seed)
    print(f"Population created: {pop.id}  ({pop.size} customers, seed {pop.seed})")
    return 0


def cmd_product(ctx: AppContext, args) -> int:
    if args.action == "list":
        products = ctx.db.list_products()
        _print_table(pd.DataFrame(
            [{"id": p.id, "name": p.name, "category": p.category, "price": p.price, "quality": p.quality}
             for p in products]
        ))
        return 0
    product = Product(
        name=args.name,
        category=args.category,
        description=args.description or "",
        price=args.price,
        quality=args.quality,
        features=args.features or [],
    )
    ctx.db.save_product(product)
    print(f"Product saved: {product.id}  {product.name} @ {product.price:.2f}")
    return 0


def _provider(ctx: AppContext, mode: str):
    return create_provider(ProviderMode(mode), ctx.settings)


def cmd_simulate(ctx: AppContext, args) -> int:
    product = _require_product(ctx, args.product_id)
    if args.price is not None:
        product = product.with_price(args.price)
    provider = _provider(ctx, args.provider)
    print(f"Running simulation with provider '{provider.name}'...")
    sim = ctx.service.run_simulation(product, args.population_id, provider, progress=_progress)
    print(f"Simulation {sim.id}: {sim.status.value} | ok={sim.succeeded} failed={sim.failed} | {sim.message}")
    return 0


def cmd_experiment(ctx: AppContext, args) -> int:
    product = _require_product(ctx, args.product_id)
    prices = parse_price_list(args.prices)
    provider = _provider(ctx, args.provider)
    exp = ctx.service.run_price_experiment(
        args.name or f"{product.name} price test", product, args.population_id, prices, provider, progress=_progress
    )
    print(f"Experiment {exp.id} finished across {len(prices)} prices.")
    return cmd_experiment_report(ctx, exp.id)


def cmd_experiment_report(ctx: AppContext, experiment_id: str) -> int:
    sims = ctx.db.list_experiment_simulations(experiment_id)
    pairs = [(s, analytics.evaluations_frame(ctx.db.get_evaluations(s.id), ctx.db.get_customers(s.population_id)))
             for s in sims]
    table = analytics.price_experiment_table(pairs)
    _print_table(table)
    best = analytics.best_price(table)
    print(f"Best revenue-index price: {best if best is not None else 'n/a'}")
    return 0


def cmd_results(ctx: AppContext, args) -> int:
    sim = ctx.db.get_simulation(args.simulation_id)
    if sim is None:
        print("Simulation not found.", file=sys.stderr)
        return 1
    customers = ctx.db.get_customers(sim.population_id)
    frame = analytics.evaluations_frame(ctx.db.get_evaluations(sim.id), customers)
    summary = analytics.summarize(sim, frame)
    print(f"{sim.name} [{sim.status.value}] provider={sim.provider}")
    for key, value in summary.items():
        if key != "top_concerns":
            print(f"  {key}: {value}")
    print("  top concerns:", summary["top_concerns"])
    if args.export:
        path = analytics.export_frame(frame, args.export)
        print(f"Exported {len(frame)} rows to {path}")
    return 0


def cmd_history(ctx: AppContext, args) -> int:
    sims = ctx.db.list_simulations(limit=args.limit)
    summaries = {}
    for s in sims:
        frame = analytics.evaluations_frame(ctx.db.get_evaluations(s.id), ctx.db.get_customers(s.population_id))
        summaries[s.id] = analytics.summarize(s, frame)
    _print_table(analytics.history_frame(sims, summaries).drop(columns=["Experiment"]))
    return 0


def cmd_status(ctx: AppContext, args) -> int:
    stats = ctx.db.overall_stats()
    print(f"Database: {ctx.db.path}")
    print(f"API key: {api_key_source(ctx.settings)} {mask_key(resolve_api_key(ctx.settings))}".rstrip())
    for key, value in stats.items():
        print(f"  {key}: {value}")
    return 0


def cmd_demo(ctx: AppContext, args) -> int:
    """Create a sample product and population, then run a mock price experiment."""
    product = Product(
        name="Solar Desk Lamp",
        category="Home office",
        description="Rechargeable LED desk lamp with adjustable colour temperature and solar top panel.",
        price=34.0,
        quality=72,
        features=["solar charging", "dimmable", "USB-C", "3-year warranty"],
    )
    ctx.db.save_product(product)
    pop = ctx.service.create_population("Demo population", 120, 2024)
    print(f"Demo product {product.id}, population {pop.id}")
    exp = ctx.service.run_price_experiment(
        "Lamp price test", product, pop.id, [24.0, 29.0, 34.0, 39.0, 45.0],
        create_provider("mock", ctx.settings), progress=_progress,
    )
    return cmd_experiment_report(ctx, exp.id)


def _require_product(ctx: AppContext, product_id: str) -> Product:
    product = ctx.db.get_product(product_id)
    if product is None:
        raise SystemExit(f"Product {product_id} not found.")
    return product


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="synthetic_market.cli", description="Synthetic Market CLI")
    parser.add_argument("--db", help="Database path (defaults to the app data directory)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("populate", help="Generate a customer population")
    p.add_argument("--name", required=True)
    p.add_argument("--size", type=int, default=100)
    p.add_argument("--seed", type=int, default=42)
    p.set_defaults(func=cmd_populate)

    p = sub.add_parser("product", help="List or add products")
    p.add_argument("action", choices=["list", "add"])
    p.add_argument("--name")
    p.add_argument("--category", default="General")
    p.add_argument("--description")
    p.add_argument("--price", type=float)
    p.add_argument("--quality", type=int, default=50)
    p.add_argument("--features", nargs="*")
    p.set_defaults(func=cmd_product)

    p = sub.add_parser("simulate", help="Run one simulation")
    p.add_argument("product_id")
    p.add_argument("population_id")
    p.add_argument("--provider", choices=["auto", "gemini", "mock"], default="auto")
    p.add_argument("--price", type=float)
    p.set_defaults(func=cmd_simulate)

    p = sub.add_parser("experiment", help="Run a price experiment on one population")
    p.add_argument("product_id")
    p.add_argument("population_id")
    p.add_argument("--prices", required=True, help="Comma-separated prices, e.g. 12,15,18")
    p.add_argument("--name")
    p.add_argument("--provider", choices=["auto", "gemini", "mock"], default="auto")
    p.set_defaults(func=cmd_experiment)

    p = sub.add_parser("results", help="Show and optionally export a simulation's results")
    p.add_argument("simulation_id")
    p.add_argument("--export", help="CSV path to write")
    p.set_defaults(func=cmd_results)

    p = sub.add_parser("history", help="List recent simulations")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=cmd_history)

    p = sub.add_parser("status", help="Show database and configuration status (never the key)")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("demo", help="Create demo data and run a mock price experiment")
    p.set_defaults(func=cmd_demo)
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    ctx = AppContext.open(args.db or database_path())
    try:
        return args.func(ctx, args)
    except (ValueError, ValidationError, ProviderError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    finally:
        ctx.close()


if __name__ == "__main__":
    raise SystemExit(main())
