import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path

from PySide6.QtWidgets import QApplication

from analysis.dataframe import add_price_sensitivity_band, to_dataframe
from analysis.metrics import segment_acceptance
from analysis.reports import build_report, export_csv
from config.settings import Settings
from database.db import connect
from database.repository import Repository
from engine.customer_loader import save_population
from engine.experiment import run_experiment
from engine.population import generate_population
from ai.mock_provider import MockProvider
from gui.main_window import MainWindow
from models.product import Product


def _get_app():
    return QApplication.instance() or QApplication([])


def test_gui_launches_and_navigates_all_pages(tmp_path):
    _get_app()
    data_dir = tmp_path / "data"
    (data_dir / "customers").mkdir(parents=True, exist_ok=True)
    customers = generate_population(15, seed=42)
    save_population(customers, data_dir / "customers" / "population_seed42_15.json")

    settings = Settings(
        gemini_api_key=None,
        gemini_model="gemini-2.5-flash",
        batch_size=5,
        max_workers=1,
        max_retries=1,
        request_timeout_s=10,
        db_path=data_dir / "test.db",
        data_dir=data_dir,
    )

    conn = connect(settings.db_path)
    repo = Repository(conn)
    product = Product(product_id="P001", name="Test Mug", category="Home", price=25.0, warranty="1 year")
    repo.upsert_product(product)
    run_experiment(
        repo, MockProvider(), product, customers,
        mode="mock", batch_size=5, max_workers=1, max_retries=1,
        experiment_name="Test at 25",
    )
    conn.close()

    window = MainWindow(settings)
    for key in (
        "dashboard",
        "add_product",
        "product_library",
        "simulation_center",
        "market_results",
        "price_experiments",
        "customer_population",
        "settings",
    ):
        window.navigate(key)

    # Verify manual entry -> review screen shows badges without auto-saving
    window.navigate("add_product")
    page = window.add_product_page
    page.m_name.setText("Draft Bottle")
    page.m_category.setText("Outdoors")
    page.m_price.setValue(30.0)
    page._open_review_from_manual()
    assert page.stack.currentIndex() == 1
    assert page.r_name.text() == "Draft Bottle"
    assert "Entered manually" in page._review_badges["name"].text()
    assert "Missing information" in page._review_badges["warranty"].text()

    # Confirm product was NOT saved before explicit confirmation
    conn2 = connect(settings.db_path)
    assert len(Repository(conn2).list_products()) == 1
    conn2.close()

    # Verify export helpers on the MOCK simulation
    conn3 = connect(settings.db_path)
    repo3 = Repository(conn3)
    sim = repo3.list_simulations(limit=1)[0]
    df = add_price_sensitivity_band(to_dataframe(repo3.rows_for_simulation(sim["id"])))
    segments = {
        "occupation": segment_acceptance(df, "occupation"),
        "income_level": segment_acceptance(df, "income_level"),
        "price_sensitivity_band": segment_acceptance(df, "price_sensitivity_band"),
    }
    report = build_report(product=product, simulation=sim, df=df, segments=segments, mode="mock")
    assert "MOCK (rule-based, NOT Gemini)" in report
    csv_out = export_csv(df, tmp_path / "out.csv")
    assert csv_out.exists() and csv_out.stat().st_size > 0
    md_out = Path(tmp_path / "out.md")
    md_out.write_text(report, encoding="utf-8")
    assert md_out.exists() and md_out.stat().st_size > 0
    conn3.close()
    window.close()
