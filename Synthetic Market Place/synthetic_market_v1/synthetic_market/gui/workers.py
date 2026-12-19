from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from ai.factory import build_provider
from config.settings import Settings
from database.db import connect
from database.repository import Repository
from engine.experiment import run_experiment
from models.customer import Customer
from models.product import Product
from services.image_analyzer import analyze_product_images
from services.product_extractor import download_image_bytes, extract_product_from_url


class UrlExtractWorker(QThread):
    finished_extraction = Signal(object, object)  # (ExtractionResult, tuple[bytes, str] | None)

    def __init__(self, url: str, timeout_s: int = 12, parent=None) -> None:
        super().__init__(parent)
        self.url = url
        self.timeout_s = timeout_s

    def run(self) -> None:
        result = extract_product_from_url(self.url, timeout_s=self.timeout_s)
        img_payload = None
        if result.ok and result.image_url:
            img_payload = download_image_bytes(result.image_url, timeout_s=self.timeout_s)
        self.finished_extraction.emit(result, img_payload)


class ImageAnalysisWorker(QThread):
    finished_analysis = Signal(object)  # ImageAnalysisResult

    def __init__(self, image_paths: list[str], settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.image_paths = list(image_paths)
        self.settings = settings

    def run(self) -> None:
        result = analyze_product_images(self.image_paths, self.settings)
        self.finished_analysis.emit(result)


class SimulationWorker(QThread):
    progress = Signal(int, int)             # (done, total)
    finished_run = Signal(int, str, int, int)  # (simulation_id, status, evaluated, failed)
    failed = Signal(str)

    def __init__(
        self,
        *,
        db_path: Path,
        settings: Settings,
        product: Product,
        customers: list[Customer],
        mode: str,
        experiment_name: str | None = None,
        batch_size: int | None = None,
        max_workers: int | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.db_path = Path(db_path)
        self.settings = settings
        self.product = product
        self.customers = list(customers)
        self.mode = mode
        self.experiment_name = experiment_name
        self.batch_size = batch_size or settings.batch_size
        self.max_workers = max_workers or settings.max_workers
        self.cancel_event = threading.Event()

    def cancel(self) -> None:
        self.cancel_event.set()

    def run(self) -> None:
        conn = None
        try:
            provider = build_provider(self.mode, self.settings)
            conn = connect(self.db_path)
            repo = Repository(conn)
            result = run_experiment(
                repo,
                provider,
                self.product,
                self.customers,
                mode=self.mode,
                batch_size=self.batch_size,
                max_workers=self.max_workers,
                max_retries=self.settings.max_retries,
                experiment_name=self.experiment_name,
                cancel_event=self.cancel_event,
                progress=lambda d, t: self.progress.emit(d, t),
            )
            self.finished_run.emit(
                result.simulation_id,
                result.status,
                len(result.outcome.evaluations),
                len(result.outcome.failed),
            )
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            if conn is not None:
                conn.close()


class PriceExperimentWorker(QThread):
    step_started = Signal(int, int, float)  # (step_index, total_steps, price)
    step_progress = Signal(int, int)        # (done, total)
    finished_all = Signal(list)             # list[dict] with experiment results
    failed = Signal(str)

    def __init__(
        self,
        *,
        db_path: Path,
        settings: Settings,
        product: Product,
        customers: list[Customer],
        prices: list[float],
        mode: str,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.db_path = Path(db_path)
        self.settings = settings
        self.product = product
        self.customers = list(customers)
        self.prices = list(prices)
        self.mode = mode
        self.cancel_event = threading.Event()

    def cancel(self) -> None:
        self.cancel_event.set()

    def run(self) -> None:
        conn = None
        results: list[dict] = []
        try:
            provider = build_provider(self.mode, self.settings)
            conn = connect(self.db_path)
            repo = Repository(conn)
            total_steps = len(self.prices)
            for idx, price in enumerate(self.prices, start=1):
                if self.cancel_event.is_set():
                    break
                self.step_started.emit(idx, total_steps, price)
                exp_name = f"{self.product.product_id} @ {price:g} {self.product.currency} ({self.mode.upper()})"
                priced_product = self.product.with_price(price)
                res = run_experiment(
                    repo,
                    provider,
                    priced_product,
                    self.customers,
                    mode=self.mode,
                    batch_size=self.settings.batch_size,
                    max_workers=self.settings.max_workers,
                    max_retries=self.settings.max_retries,
                    experiment_name=exp_name,
                    cancel_event=self.cancel_event,
                    progress=lambda d, t: self.step_progress.emit(d, t),
                )
                results.append(
                    {
                        "name": exp_name,
                        "price": price,
                        "simulation_id": res.simulation_id,
                        "status": res.status,
                    }
                )
            self.finished_all.emit(results)
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            if conn is not None:
                conn.close()
