from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from ai.factory import build_provider
from analysis.dataframe import to_dataframe
from analysis.metrics import compare_experiments, segment_acceptance
from analysis.reports import build_report, export_csv
from config.settings import Settings, load_settings
from database.db import connect
from database.repository import Repository
from engine.customer_loader import load_population, save_population
from engine.experiment import run_experiment
from engine.population import generate_population
from engine.product_loader import load_product_file
from ai.provider import ProviderError
from analysis.dataframe import add_price_sensitivity_band
from analysis.metrics import summary


def cmd_generate(args, settings: Settings) -> int:
    customers = generate_population(args.count, seed=args.seed)
    out = Path(args.out) if args.out else settings.data_dir / "customers" / f"population_seed{args.seed}_{args.count}.json"
    save_population(customers, out)
    print(f"Saved {len(customers)} unique customers to {out}")
    return 0


def cmd_add_product(args, settings: Settings) -> int:
    product = load_product_file(Path(args.file))
    Repository(connect(settings.db_path)).upsert_product(product)
    print(f"Saved product {product.product_id} ({product.name}) at {product.price} {product.currency}")
    return 0


def cmd_list_products(args, settings: Settings) -> int:
    for product in Repository(connect(settings.db_path)).list_products():
        print(f"{product.product_id}  {product.name}  {product.price} {product.currency}")
    return 0


def cmd_simulate(args, settings: Settings) -> int:
    repo = Repository(connect(settings.db_path))
    product = repo.get_product(args.product)
    if product is None:
        raise ValueError(f"Product {args.product} not found. Run add-product first.")
    if args.price is not None:
        product = product.with_price(args.price)

    customers = load_population(Path(args.population))
    if args.limit:
        customers = customers[: args.limit]

    label = "MOCK (rule-based, NOT Gemini)" if args.mode == "mock" else "GEMINI"
    print(f"Evaluation source: {label}")
    print(f"Simulating {len(customers)} customers at {product.price} {product.currency}")

    provider = build_provider(args.mode, settings)

    def progress(done: int, total: int) -> None:
        print(f"  progress: {done}/{total}", flush=True)

    result = run_experiment(
        repo, provider, product, customers,
        mode=args.mode,
        batch_size=args.batch_size or settings.batch_size,
        max_workers=args.workers or settings.max_workers,
        max_retries=settings.max_retries,
        experiment_name=args.experiment,
        progress=progress,
    )
    s = summary(to_dataframe(repo.rows_for_simulation(result.simulation_id)))
    print(f"\nSimulation {result.simulation_id} {result.status}.")
    print(f"Evaluated: {s['evaluated']}  Failed: {s['failed']}")
    print(f"Accept: {s['acceptance_rate']}%  Conditional: {s['conditional_rate']}%  Reject: {s['rejection_rate']}%")
    print(f"Average purchase interest: {s['average_purchase_interest']}")
    return 0


def cmd_compare(args, settings: Settings) -> int:
    repo = Repository(connect(settings.db_path))
    experiments = {}
    for item in repo.latest_completed_per_experiment(args.product):
        df = to_dataframe(repo.rows_for_simulation(item["simulation_id"]))
        experiments[item["name"]] = (item["price"], df)
    if not experiments:
        print("No completed experiments found for this product.")
        return 0
    print(compare_experiments(experiments).to_string(index=False))
    return 0


def cmd_report(args, settings: Settings) -> int:
    repo = Repository(connect(settings.db_path))
    simulation = repo.get_simulation(args.simulation)
    if simulation is None:
        raise ValueError(f"Simulation {args.simulation} not found")
    product = repo.get_product(simulation["product_id"])
    df = to_dataframe(repo.rows_for_simulation(args.simulation))
    df = add_price_sensitivity_band(df)
    segments = {
        "occupation": segment_acceptance(df, "occupation"),
        "income_level": segment_acceptance(df, "income_level"),
        "price_sensitivity_band": segment_acceptance(df, "price_sensitivity_band"),
    }
    text = build_report(product=product, simulation=simulation, df=df,
                        segments=segments, mode=simulation["provider"])
    out_dir = settings.data_dir / "exports"
    report_path = out_dir / f"report_sim{args.simulation}.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(text, encoding="utf-8")
    csv_path = export_csv(df, out_dir / f"evaluations_sim{args.simulation}.csv")
    print(f"Report: {report_path}\nCSV:    {csv_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="synthetic_market", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    g = sub.add_parser("generate-customers", help="Create a reproducible customer population")
    g.add_argument("--count", type=int, default=200)
    g.add_argument("--seed", type=int, default=42)
    g.add_argument("--out", type=str, default=None)
    g.set_defaults(handler=cmd_generate)

    a = sub.add_parser("add-product", help="Save a product from a JSON file")
    a.add_argument("--file", required=True)
    a.set_defaults(handler=cmd_add_product)

    sub.add_parser("list-products").set_defaults(handler=cmd_list_products)

    s = sub.add_parser("simulate", help="Run a simulation")
    s.add_argument("--product", required=True)
    s.add_argument("--population", default="data/customers/population_seed42_200.json")
    s.add_argument("--limit", type=int, default=0)
    s.add_argument("--mode", choices=["mock", "gemini"], default="mock")
    s.add_argument("--price", type=float, default=None)
    s.add_argument("--experiment", type=str, default=None)
    s.add_argument("--batch-size", type=int, default=None)
    s.add_argument("--workers", type=int, default=None)
    s.set_defaults(handler=cmd_simulate)

    c = sub.add_parser("compare", help="Compare price experiments for a product")
    c.add_argument("--product", required=True)
    c.set_defaults(handler=cmd_compare)

    r = sub.add_parser("report", help="Write Markdown and CSV reports for a simulation")
    r.add_argument("--simulation", type=int, required=True)
    r.set_defaults(handler=cmd_report)
    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    args = build_parser().parse_args(argv)
    settings = load_settings()
    try:
        return args.handler(args, settings)
    except (ValueError, ProviderError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrupted. Batches completed so far are saved.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
