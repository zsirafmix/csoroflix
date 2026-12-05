#!/usr/bin/env python3
"""CSOROFLIX – Grafikus Indexelő Figyelő és Adatbázis Inspektor (PySide6)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.request
from datetime import datetime
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QObject, QProcess, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

INDEXER_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(INDEXER_DIR)
DB_DIR = os.path.join(ROOT_DIR, "database")
LOGS_DIR = os.path.join(DB_DIR, "logs")
STATE_FILE = os.path.join(INDEXER_DIR, "state", "movies_state.json")
CURATED_FILE = os.path.join(INDEXER_DIR, "curated_links.json")
EXCLUDED_FILE = os.path.join(INDEXER_DIR, "excluded_ids.json")
OVERRIDES_FILE = os.path.join(INDEXER_DIR, "tmdb_overrides.json")
TMDB_CACHE_FILE = os.path.join(INDEXER_DIR, "cache", "tmdb_cache.json")
APP_ICON_PATH = os.path.join(ROOT_DIR, "webos-app", "assets", "logo-256.png")

if INDEXER_DIR not in sys.path:
    sys.path.insert(0, INDEXER_DIR)


def load_json_safe(path: str, default: Any) -> Any:
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return default


def fmt_bytes(num: int) -> str:
    val = float(num or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if val < 1024.0:
            return f"{val:.2f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024.0
    return f"{val:.2f} TB"


def find_gh_cli() -> Optional[str]:
    for cand in ("gh", os.path.expanduser("~/.local/bin/gh"), "/usr/bin/gh"):
        try:
            res = subprocess.run([cand, "--version"], capture_output=True, text=True, timeout=3)
            if res.returncode == 0:
                return cand
        except Exception:
            continue
    return None


class DryRunProbeWorker(QObject):
    """Háttérszálon megvizsgálja a Videa.hu kategóriaoldalakat módosítás nélkül."""

    finished = Signal(dict)
    log_line = Signal(str)

    def __init__(self, pages: int = 3) -> None:
        super().__init__()
        self.pages = max(1, min(15, int(pages)))

    def run(self) -> None:
        try:
            from videa import VideaClient, extract_vcode, is_full_movie_candidate

            state = load_json_safe(STATE_FILE, {"movies": []})
            known = {
                s.get("vcode")
                for m in state.get("movies", [])
                for s in m.get("sources", [])
                if s.get("vcode")
            }
            excluded = set(load_json_safe(EXCLUDED_FILE, {}).get("excluded_vcodes", []))

            vc = VideaClient()
            rows: List[Dict[str, Any]] = []
            seen = set()
            base_url = "https://videa.hu/kategoriak/film-animacio"

            for p in range(1, self.pages + 1):
                url = base_url if p == 1 else f"{base_url}?page={p}"
                self.log_line.emit(f"[SZÁRAZ TESZT] Oldal lekérése: {url}")
                if not vc.can_fetch(url):
                    self.log_line.emit(f"[BLOKKOLVA] robots.txt tiltja: {url}")
                    break
                resp = vc._get(url)
                if resp.status_code != 200:
                    self.log_line.emit(f"[HIBA] HTTP {resp.status_code}: {url}")
                    break
                cards = vc.parse_category_cards(resp.text)
                self.log_line.emit(f"[OLDAL {p}] Talált kártyák száma: {len(cards)}")
                for card in cards:
                    code = card.get("vcode") or extract_vcode(card.get("url", ""))
                    if not code or code in seen:
                        continue
                    seen.add(code)
                    dur = card.get("duration")
                    title = card.get("title", "")
                    if code in excluded:
                        decision = "KIZÁRVA (excluded_ids)"
                    elif code in known:
                        decision = "MÁR INDEXELVE"
                    else:
                        ok, reason = is_full_movie_candidate(
                            title,
                            dur,
                            min_duration_seconds=3300,
                            exclude_episodes=True,
                        )
                        if not ok:
                            decision = f"SZŰRVE ({reason})"
                        elif dur is None:
                            decision = "SZŰRVE (ismeretlen_hossz)"
                        else:
                            decision = "ÚJ JELÖLT (FELVEHETŐ)"
                    rows.append(
                        {
                            "page": p,
                            "vcode": code,
                            "title": title,
                            "duration": dur,
                            "channel": card.get("channel_name", ""),
                            "quality": card.get("quality") or "-",
                            "decision": decision,
                            "url": card.get("url", ""),
                        }
                    )

            self.finished.emit({"ok": True, "rows": rows})
        except Exception as exc:
            self.finished.emit({"ok": False, "error": str(exc), "rows": []})


class GitHubFetchWorker(QObject):
    """GitHub Actions futások és logok lekérése a háttérben."""

    runs_ready = Signal(list, str)
    log_ready = Signal(str, str)

    def __init__(self, action: str = "list", run_id: str = "") -> None:
        super().__init__()
        self.action = action
        self.run_id = run_id

    def run(self) -> None:
        gh = find_gh_cli()
        if not gh:
            if self.action == "list":
                self.runs_ready.emit([], "A 'gh' CLI nincs telepítve vagy nem érhető el.")
            else:
                self.log_ready.emit(self.run_id, "A 'gh' CLI nem található.")
            return

        if self.action == "list":
            try:
                res = subprocess.run(
                    [
                        gh,
                        "run",
                        "list",
                        "-R",
                        "zsirafmix/csoroflix",
                        "-L",
                        "20",
                        "--json",
                        "databaseId,workflowName,status,conclusion,createdAt,event,displayTitle",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                if res.returncode != 0:
                    self.runs_ready.emit([], res.stderr.strip() or "GitHub CLI hiba")
                    return
                runs = json.loads(res.stdout or "[]")
                self.runs_ready.emit(runs, "")
            except Exception as exc:
                self.runs_ready.emit([], str(exc))
        elif self.action == "log" and self.run_id:
            try:
                res = subprocess.run(
                    [gh, "run", "view", str(self.run_id), "-R", "zsirafmix/csoroflix", "--log"],
                    capture_output=True,
                    text=True,
                    timeout=25,
                )
                txt = res.stdout if res.returncode == 0 else (res.stderr or "Nem sikerült lekérni a naplót.")
                self.log_ready.emit(str(self.run_id), txt)
            except Exception as exc:
                self.log_ready.emit(str(self.run_id), f"Hiba a log lekérésekor: {exc}")


class IndexerMonitorWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("CSOROFLIX – Indexelő Figyelő és Adatbázis Inspektor")
        self.resize(1380, 880)
        if os.path.exists(APP_ICON_PATH):
            self.setWindowIcon(QIcon(APP_ICON_PATH))

        self.movies_cache: List[Dict[str, Any]] = []
        self.filtered_movies: List[Dict[str, Any]] = []
        self.run_logs_cache: List[Dict[str, Any]] = []
        self.gh_runs_cache: List[Dict[str, Any]] = []
        self.dry_rows_cache: List[Dict[str, Any]] = []

        self.indexer_proc: Optional[QProcess] = None
        self.worker_threads: List[QThread] = []

        self._apply_csoroflix_theme()
        self._build_ui()

        self.auto_timer = QTimer(self)
        self.auto_timer.timeout.connect(self.refresh_all_data)
        self._on_auto_interval_changed()

        self.refresh_all_data()

    def _apply_csoroflix_theme(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background-color: #0C111B;
                color: #FFFFFF;
                font-family: "Noto Sans", "DejaVu Sans", Arial, sans-serif;
                font-size: 13px;
            }
            QFrame#Card {
                background-color: #131B29;
                border: 1px solid #2B394F;
                border-radius: 10px;
            }
            QLabel#BrandTitle {
                color: #FFB800;
                font-size: 20px;
                font-weight: 800;
            }
            QLabel#KpiValue {
                color: #FFB800;
                font-size: 21px;
                font-weight: 800;
            }
            QLabel#KpiLabel {
                color: #CBD5E1;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton {
                background-color: #202B3D;
                color: #FFFFFF;
                border: 1px solid #33445E;
                border-radius: 8px;
                padding: 7px 14px;
                font-weight: 700;
            }
            QPushButton:hover {
                border-color: #FFB800;
                background-color: #28364C;
            }
            QPushButton#PrimaryBtn {
                background-color: #FFB800;
                color: #0C111B;
                border-color: #FFB800;
            }
            QPushButton#PrimaryBtn:hover {
                background-color: #FFCA3A;
            }
            QPushButton#DangerBtn {
                background-color: #9F1239;
                border-color: #FB7185;
            }
            QPushButton:disabled {
                opacity: 0.45;
                color: #94A3B8;
            }
            QLineEdit, QComboBox, QSpinBox {
                background-color: #131B29;
                color: #FFFFFF;
                border: 1px solid #2B394F;
                border-radius: 6px;
                padding: 6px 10px;
            }
            QTabWidget::pane {
                border: 1px solid #2B394F;
                border-radius: 8px;
                background-color: #0F1623;
            }
            QTabBar::tab {
                background-color: #131B29;
                color: #CBD5E1;
                padding: 9px 16px;
                margin-right: 4px;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
                font-weight: 700;
            }
            QTabBar::tab:selected {
                background-color: #FFB800;
                color: #0C111B;
            }
            QTableWidget {
                background-color: #0C111B;
                alternate-background-color: #121A28;
                gridline-color: #1E293B;
                border: 1px solid #2B394F;
                selection-background-color: #293852;
                selection-color: #FFB800;
            }
            QHeaderView::section {
                background-color: #192436;
                color: #FFB800;
                padding: 6px 8px;
                border: 1px solid #2B394F;
                font-weight: 700;
            }
            QPlainTextEdit {
                background-color: #080C14;
                color: #E2E8F0;
                border: 1px solid #2B394F;
                border-radius: 6px;
                font-family: "DejaVu Sans Mono", "Consolas", monospace;
                font-size: 12px;
            }
            QProgressBar {
                border: 1px solid #2B394F;
                border-radius: 6px;
                background-color: #131B29;
                text-align: center;
                color: #FFFFFF;
            }
            QProgressBar::chunk {
                background-color: #FFB800;
                border-radius: 5px;
            }
            """
        )

    def _make_kpi_card(self, title: str, initial: str = "-") -> tuple[QFrame, QLabel]:
        frame = QFrame()
        frame.setObjectName("Card")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(2)
        lbl_t = QLabel(title)
        lbl_t.setObjectName("KpiLabel")
        lbl_v = QLabel(initial)
        lbl_v.setObjectName("KpiValue")
        lay.addWidget(lbl_t)
        lay.addWidget(lbl_v)
        return frame, lbl_v

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root_lay = QVBoxLayout(central)
        root_lay.setContentsMargins(14, 12, 14, 12)
        root_lay.setSpacing(10)

        # Header Bar
        hdr = QHBoxLayout()
        title_box = QVBoxLayout()
        lbl_brand = QLabel("CSOROFLIX • Indexelő Felügyelet & Adatbázis Nézőke")
        lbl_brand.setObjectName("BrandTitle")
        self.lbl_sub = QLabel("Állapot betöltése...")
        self.lbl_sub.setStyleSheet("color: #CBD5E1;")
        title_box.addWidget(lbl_brand)
        title_box.addWidget(self.lbl_sub)
        hdr.addLayout(title_box, 1)

        hdr.addWidget(QLabel("Auto-frissítés:"))
        self.cmb_auto = QComboBox()
        self.cmb_auto.addItems(["Kikapcsolva", "15 mp", "30 mp", "60 mp"])
        self.cmb_auto.setCurrentIndex(1)
        self.cmb_auto.currentIndexChanged.connect(self._on_auto_interval_changed)
        hdr.addWidget(self.cmb_auto)

        btn_refresh = QPushButton("Frissítés most")
        btn_refresh.clicked.connect(self.refresh_all_data)
        hdr.addWidget(btn_refresh)

        btn_pull = QPushButton("Git Pull (GitHub DB)")
        btn_pull.clicked.connect(self.pull_from_github)
        hdr.addWidget(btn_pull)

        root_lay.addLayout(hdr)

        # KPI Cards Row
        kpi_lay = QHBoxLayout()
        self.kpi_cards: Dict[str, QLabel] = {}
        for key, label in (
            ("total_movies", "ÖSSZES FILM"),
            ("sources", "ELÉRHETŐ / HIBÁS FORRÁS"),
            ("new_last", "UTÓBBI FUTÁS ÚJ FILMEK"),
            ("discovery", "FELDERÍTÉS (KATEGÓRIA / API)"),
            ("db_size", "ADATBÁZIS MÉRET"),
            ("version", "KATALÓGUS VERZIÓ"),
        ):
            card, val_lbl = self._make_kpi_card(label)
            self.kpi_cards[key] = val_lbl
            kpi_lay.addWidget(card)
        root_lay.addLayout(kpi_lay)

        # Action Control Strip
        ctrl_frame = QFrame()
        ctrl_frame.setObjectName("Card")
        ctrl_lay = QHBoxLayout(ctrl_frame)
        ctrl_lay.setContentsMargins(12, 8, 12, 8)

        ctrl_lay.addWidget(QLabel("Helyi indexelő mód:"))
        self.cmb_mode = QComboBox()
        self.cmb_mode.addItems(["incremental", "full"])
        ctrl_lay.addWidget(self.cmb_mode)

        ctrl_lay.addWidget(QLabel("Max új felfedezés:"))
        self.spn_discover = QSpinBox()
        self.spn_discover.setRange(0, 300)
        self.spn_discover.setValue(30)
        ctrl_lay.addWidget(self.spn_discover)

        ctrl_lay.addWidget(QLabel("Max forrás-ellenőrzés:"))
        self.spn_validate = QSpinBox()
        self.spn_validate.setRange(0, 500)
        self.spn_validate.setValue(40)
        ctrl_lay.addWidget(self.spn_validate)

        self.btn_run_local = QPushButton("Helyi indexelő indítása")
        self.btn_run_local.setObjectName("PrimaryBtn")
        self.btn_run_local.clicked.connect(self.start_local_indexer)
        ctrl_lay.addWidget(self.btn_run_local)

        self.btn_stop_local = QPushButton("Leállítás")
        self.btn_stop_local.setObjectName("DangerBtn")
        self.btn_stop_local.setEnabled(False)
        self.btn_stop_local.clicked.connect(self.stop_local_indexer)
        ctrl_lay.addWidget(self.btn_stop_local)

        self.btn_trigger_gh = QPushButton("GitHub Robot Indítása")
        self.btn_trigger_gh.clicked.connect(self.trigger_github_workflow)
        ctrl_lay.addWidget(self.btn_trigger_gh)

        ctrl_lay.addStretch(1)
        root_lay.addWidget(ctrl_frame)

        self.progress = QProgressBar()
        self.progress.setMaximum(0)
        self.progress.setMinimum(0)
        self.progress.setVisible(False)
        self.progress.setFixedHeight(10)
        root_lay.addWidget(self.progress)

        # Tabs
        self.tabs = QTabWidget()
        root_lay.addWidget(self.tabs, 1)

        self._build_tab_live_console()
        self._build_tab_runs_history()
        self._build_tab_movies_inspector()
        self._build_tab_videa_dryrun()
        self._build_tab_genres_and_config()

    def _build_tab_live_console(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        top = QHBoxLayout()
        top.addWidget(QLabel("Helyi futási kimenet és diagnosztika (stdout / stderr):"))
        top.addStretch(1)
        btn_clear = QPushButton("Konzol törlése")
        btn_clear.clicked.connect(lambda: self.txt_console.clear())
        top.addWidget(btn_clear)
        lay.addLayout(top)

        self.txt_console = QPlainTextEdit()
        self.txt_console.setReadOnly(True)
        lay.addWidget(self.txt_console, 2)

        lay.addWidget(QLabel("Legutóbbi állapot- és futásösszegző JSON (status.json + latest_run.json):"))
        self.txt_status_json = QPlainTextEdit()
        self.txt_status_json.setReadOnly(True)
        self.txt_status_json.setMaximumHeight(220)
        lay.addWidget(self.txt_status_json, 1)
        self.tabs.addTab(w, "1. Élő Konzol && Állapot")

    def _build_tab_runs_history(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        splitter = QSplitter(Qt.Orientation.Vertical)

        # Top: Local JSON run logs + GH workflow list side-by-side
        top_w = QWidget()
        top_lay = QHBoxLayout(top_w)

        left_box = QVBoxLayout()
        left_box.addWidget(QLabel("Helyi / tárolt futási naplók (database/logs/run-*.json):"))
        self.tbl_local_runs = QTableWidget(0, 9)
        self.tbl_local_runs.setHorizontalHeaderLabels(
            ["Időpont (UTC)", "Mód", "Verzió", "Összes film", "Új filmek", "Kiszűrt", "Kategória új", "API új", "Ellenőrzött OK/Hibás"]
        )
        self.tbl_local_runs.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_local_runs.horizontalHeader().setStretchLastSection(True)
        self.tbl_local_runs.setAlternatingRowColors(True)
        self.tbl_local_runs.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_local_runs.itemSelectionChanged.connect(self._on_local_run_selected)
        left_box.addWidget(self.tbl_local_runs)
        top_lay.addLayout(left_box, 1)

        right_box = QVBoxLayout()
        gh_hdr = QHBoxLayout()
        gh_hdr.addWidget(QLabel("GitHub Actions futások (élő):"))
        gh_hdr.addStretch(1)
        btn_gh_ref = QPushButton("GitHub lista frissítése")
        btn_gh_ref.clicked.connect(self.fetch_github_runs)
        gh_hdr.addWidget(btn_gh_ref)
        right_box.addLayout(gh_hdr)

        self.tbl_gh_runs = QTableWidget(0, 5)
        self.tbl_gh_runs.setHorizontalHeaderLabels(["Run ID", "Workflow", "Állapot", "Eredmény", "Indítva"])
        self.tbl_gh_runs.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_gh_runs.horizontalHeader().setStretchLastSection(True)
        self.tbl_gh_runs.setAlternatingRowColors(True)
        self.tbl_gh_runs.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_gh_runs.itemSelectionChanged.connect(self._on_gh_run_selected)
        right_box.addWidget(self.tbl_gh_runs)
        top_lay.addLayout(right_box, 1)

        splitter.addWidget(top_w)

        bot_w = QWidget()
        bot_lay = QVBoxLayout(bot_w)
        bot_hdr = QHBoxLayout()
        self.lbl_run_detail_title = QLabel("Kiválasztott futás részletei / naplója:")
        bot_hdr.addWidget(self.lbl_run_detail_title)
        bot_hdr.addStretch(1)
        self.btn_load_gh_log = QPushButton("Kiválasztott GitHub futás teljes logjának betöltése")
        self.btn_load_gh_log.clicked.connect(self.load_selected_gh_run_log)
        bot_hdr.addWidget(self.btn_load_gh_log)
        bot_lay.addLayout(bot_hdr)

        self.txt_run_detail = QPlainTextEdit()
        self.txt_run_detail.setReadOnly(True)
        bot_lay.addWidget(self.txt_run_detail)
        splitter.addWidget(bot_w)

        splitter.setSizes([380, 320])
        lay.addWidget(splitter)
        self.tabs.addTab(w, "2. Futási Naplók && GitHub Actions")

    def _build_tab_movies_inspector(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)

        flt = QHBoxLayout()
        self.edt_movie_search = QLineEdit()
        self.edt_movie_search.setPlaceholderText("Keresés cím, ID, TMDB ID vagy Videa vcode alapján...")
        self.edt_movie_search.textChanged.connect(self._apply_movie_filters)
        flt.addWidget(self.edt_movie_search, 2)

        self.cmb_movie_filter = QComboBox()
        self.cmb_movie_filter.addItems(
            [
                "Minden film",
                "Csak Videa források",
                "Csak Internet Archive / közvetlen",
                "Legfrissebben hozzáadottak (utolsó 50)",
                "TMDB találat nélküli / Bizonytalan",
                "Hibás vagy ellenőrzési hibás források",
                "Több videóváltozattal rendelkezők (>1 forrás)",
            ]
        )
        self.cmb_movie_filter.currentIndexChanged.connect(self._apply_movie_filters)
        flt.addWidget(self.cmb_movie_filter, 1)

        self.lbl_movie_count = QLabel("Találat: 0")
        flt.addWidget(self.lbl_movie_count)
        lay.addLayout(flt)

        splitter = QSplitter(Qt.Orientation.Vertical)
        self.tbl_movies = QTableWidget(0, 9)
        self.tbl_movies.setHorizontalHeaderLabels(
            ["Film ID", "Magyar cím", "Év", "Források", "Szolgáltató", "Nyelv / Minőség", "TMDB ID / Bizonyosság", "Állapot", "Hozzáadva"]
        )
        self.tbl_movies.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.tbl_movies.horizontalHeader().setStretchLastSection(True)
        self.tbl_movies.setColumnWidth(0, 210)
        self.tbl_movies.setColumnWidth(1, 290)
        self.tbl_movies.setColumnWidth(2, 60)
        self.tbl_movies.setColumnWidth(3, 75)
        self.tbl_movies.setColumnWidth(4, 110)
        self.tbl_movies.setColumnWidth(5, 160)
        self.tbl_movies.setColumnWidth(6, 150)
        self.tbl_movies.setColumnWidth(7, 100)
        self.tbl_movies.setAlternatingRowColors(True)
        self.tbl_movies.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_movies.itemSelectionChanged.connect(self._on_movie_selected)
        splitter.addWidget(self.tbl_movies)

        self.txt_movie_json = QPlainTextEdit()
        self.txt_movie_json.setReadOnly(True)
        splitter.addWidget(self.txt_movie_json)
        splitter.setSizes([450, 260])

        lay.addWidget(splitter)
        self.tabs.addTab(w, "3. Filmadatbázis && Források")

    def _build_tab_videa_dryrun(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Élő Videa.hu kategória-vizsgáló (/kategoriak/film-animacio?page=1..N – NEM módosítja az adatbázist):"))
        bar.addWidget(QLabel("Oldalak:"))
        self.spn_dry_pages = QSpinBox()
        self.spn_dry_pages.setRange(1, 15)
        self.spn_dry_pages.setValue(3)
        bar.addWidget(self.spn_dry_pages)

        self.btn_dry_run = QPushButton("Élő Videa Száraz Teszt Indítása")
        self.btn_dry_run.setObjectName("PrimaryBtn")
        self.btn_dry_run.clicked.connect(self.start_dry_run_probe)
        bar.addWidget(self.btn_dry_run)

        self.lbl_dry_summary = QLabel("Még nem futott ebben a munkamenetben.")
        bar.addWidget(self.lbl_dry_summary, 1)
        lay.addLayout(bar)

        self.tbl_dry = QTableWidget(0, 7)
        self.tbl_dry.setHorizontalHeaderLabels(["Oldal", "vcode", "Cím a Videán", "Hossz", "Feltöltő", "Minőség", "Indexelő döntése"])
        self.tbl_dry.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.tbl_dry.horizontalHeader().setStretchLastSection(True)
        self.tbl_dry.setColumnWidth(0, 55)
        self.tbl_dry.setColumnWidth(1, 160)
        self.tbl_dry.setColumnWidth(2, 380)
        self.tbl_dry.setColumnWidth(3, 90)
        self.tbl_dry.setColumnWidth(4, 170)
        self.tbl_dry.setColumnWidth(5, 80)
        self.tbl_dry.setAlternatingRowColors(True)
        lay.addWidget(self.tbl_dry)
        self.tabs.addTab(w, "4. Élő Videa Szűrő && Száraz Teszt")

    def _build_tab_genres_and_config(self) -> None:
        w = QWidget()
        lay = QHBoxLayout(w)

        left = QVBoxLayout()
        left.addWidget(QLabel("Műfajonkénti eloszlás (admin_report.json):"))
        self.tbl_genres = QTableWidget(0, 3)
        self.tbl_genres.setHorizontalHeaderLabels(["Slug", "Kategória neve", "Filmek száma"])
        self.tbl_genres.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_genres.setAlternatingRowColors(True)
        left.addWidget(self.tbl_genres)
        lay.addLayout(left, 1)

        right = QVBoxLayout()
        right.addWidget(QLabel("Indexelő konfiguráció, cache & jelentések:"))
        self.txt_config_summary = QPlainTextEdit()
        self.txt_config_summary.setReadOnly(True)
        right.addWidget(self.txt_config_summary)
        lay.addLayout(right, 1)

        self.tabs.addTab(w, "5. Műfajok, Cache && Jelentés")

    def _on_auto_interval_changed(self) -> None:
        idx = self.cmb_auto.currentIndex()
        secs = {0: 0, 1: 15, 2: 30, 3: 60}.get(idx, 0)
        if secs > 0:
            self.auto_timer.start(secs * 1000)
        else:
            self.auto_timer.stop()

    def _append_console(self, msg: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self.txt_console.appendPlainText(f"[{ts}] {msg}")

    def refresh_all_data(self) -> None:
        status = load_json_safe(os.path.join(DB_DIR, "status.json"), {})
        latest_run = load_json_safe(os.path.join(LOGS_DIR, "latest_run.json"), {})
        state = load_json_safe(STATE_FILE, {"movies": []})
        admin_rep = load_json_safe(os.path.join(DB_DIR, "admin_report.json"), {})

        self.movies_cache = state.get("movies", [])
        total_m = status.get("total_movies", len(self.movies_cache))
        avail_s = status.get("available_sources_count", 0)
        broken_s = status.get("broken_sources_count", 0)
        new_cnt = latest_run.get("new_movies_added", status.get("new_movies_count", 0))
        disc = latest_run.get("discovery", {})
        disc_txt = f"{disc.get('category_candidates', 0)} kat / {disc.get('openapi_candidates', 0)} API"
        if disc.get("indavideo_candidates"):
            disc_txt += f" / {disc.get('indavideo_candidates', 0)} inda"
        if disc.get("youtube_candidates"):
            disc_txt += f" / {disc.get('youtube_candidates', 0)} yt"
        if disc.get("openapi_disabled"):
            disc_txt += " (API off)"

        self.kpi_cards["total_movies"].setText(str(total_m))
        self.kpi_cards["sources"].setText(f"{avail_s} / {broken_s}")
        self.kpi_cards["new_last"].setText(f"+{new_cnt} (szűrve: {latest_run.get('filtered_out_count', 0)})")
        self.kpi_cards["discovery"].setText(disc_txt)
        self.kpi_cards["db_size"].setText(fmt_bytes(status.get("database_size_bytes", 0)))
        self.kpi_cards["version"].setText(str(status.get("catalog_version", "-")))

        last_upd = status.get("last_successful_update", "-")
        self.lbl_sub.setText(
            f"Utolsó frissítés: {last_upd}  |  Állapot: {status.get('status', '-').upper()}  |  "
            f"Betöltött filmek: {len(self.movies_cache)}"
        )

        self.txt_status_json.setPlainText(
            json.dumps({"status": status, "latest_run": latest_run}, ensure_ascii=False, indent=2)
        )

        self._load_local_runs_table()
        self._apply_movie_filters()
        self._load_genres_and_config(admin_rep)
        self.fetch_github_runs()

    def _load_local_runs_table(self) -> None:
        self.run_logs_cache = []
        if os.path.exists(LOGS_DIR):
            files = sorted(
                [f for f in os.listdir(LOGS_DIR) if f.startswith("run-") and f.endswith(".json")],
                reverse=True,
            )
            for fname in files[:100]:
                data = load_json_safe(os.path.join(LOGS_DIR, fname), {})
                if data:
                    data["_file"] = fname
                    self.run_logs_cache.append(data)

        self.tbl_local_runs.setRowCount(len(self.run_logs_cache))
        for r, item in enumerate(self.run_logs_cache):
            val = item.get("validation", {})
            disc = item.get("discovery", {})
            vals = [
                str(item.get("timestamp", item.get("_file", "-"))),
                str(item.get("mode", "-")),
                str(item.get("catalog_version", "-")),
                str(item.get("total_movies", "-")),
                str(item.get("new_movies_added", 0)),
                str(item.get("filtered_out_count", 0)),
                str(disc.get("category_candidates", "-")),
                str(disc.get("openapi_candidates", "-")),
                f"{val.get('ok', 0)} / {val.get('unavailable', 0)} (skip: {val.get('skipped_fresh', 0)})",
            ]
            for c, v in enumerate(vals):
                self.tbl_local_runs.setItem(r, c, QTableWidgetItem(v))

    def _on_local_run_selected(self) -> None:
        rows = self.tbl_local_runs.selectionModel().selectedRows()
        if not rows:
            return
        idx = rows[0].row()
        if 0 <= idx < len(self.run_logs_cache):
            data = self.run_logs_cache[idx]
            self.lbl_run_detail_title.setText(f"Helyi futási napló: {data.get('_file', '')}")
            self.txt_run_detail.setPlainText(json.dumps(data, ensure_ascii=False, indent=2))

    def fetch_github_runs(self) -> None:
        worker = GitHubFetchWorker(action="list")
        thread = QThread(self)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.runs_ready.connect(self._on_gh_runs_ready)
        worker.runs_ready.connect(thread.quit)
        thread.finished.connect(lambda: self._cleanup_worker(thread, worker))
        self.worker_threads.append(thread)
        thread.start()

    def _cleanup_worker(self, thread: QThread, worker: QObject) -> None:
        if thread in self.worker_threads:
            self.worker_threads.remove(thread)
        worker.deleteLater()
        thread.deleteLater()

    def _on_gh_runs_ready(self, runs: list, err: str) -> None:
        if err:
            return
        self.gh_runs_cache = runs
        self.tbl_gh_runs.setRowCount(len(runs))
        for r, item in enumerate(runs):
            vals = [
                str(item.get("databaseId", "")),
                str(item.get("workflowName", "")),
                str(item.get("status", "")),
                str(item.get("conclusion", "") or "-"),
                str(item.get("createdAt", "")),
            ]
            for c, v in enumerate(vals):
                cell = QTableWidgetItem(v)
                if c == 3:
                    if v == "success":
                        cell.setForeground(QColor("#4ADE80"))
                    elif v == "failure":
                        cell.setForeground(QColor("#F87171"))
                self.tbl_gh_runs.setItem(r, c, cell)

    def _on_gh_run_selected(self) -> None:
        rows = self.tbl_gh_runs.selectionModel().selectedRows()
        if not rows:
            return
        idx = rows[0].row()
        if 0 <= idx < len(self.gh_runs_cache):
            run_obj = self.gh_runs_cache[idx]
            self.lbl_run_detail_title.setText(f"GitHub Actions futás meta: #{run_obj.get('databaseId')}")
            self.txt_run_detail.setPlainText(json.dumps(run_obj, ensure_ascii=False, indent=2))

    def load_selected_gh_run_log(self) -> None:
        rows = self.tbl_gh_runs.selectionModel().selectedRows()
        if not rows:
            QMessageBox.information(self, "Nincs kijelölés", "Jelölj ki egy sort a GitHub Actions táblázatban.")
            return
        idx = rows[0].row()
        if not (0 <= idx < len(self.gh_runs_cache)):
            return
        run_id = str(self.gh_runs_cache[idx].get("databaseId", ""))
        self.lbl_run_detail_title.setText(f"GitHub Actions futás teljes log betöltése (#{run_id})...")
        self.txt_run_detail.setPlainText("Napló letöltése a GitHub-ról...")
        worker = GitHubFetchWorker(action="log", run_id=run_id)
        thread = QThread(self)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.log_ready.connect(self._on_gh_log_ready)
        worker.log_ready.connect(thread.quit)
        thread.finished.connect(lambda: self._cleanup_worker(thread, worker))
        self.worker_threads.append(thread)
        thread.start()

    def _on_gh_log_ready(self, run_id: str, txt: str) -> None:
        self.lbl_run_detail_title.setText(f"GitHub Actions teljes futási log (#{run_id})")
        self.txt_run_detail.setPlainText(txt)

    def _apply_movie_filters(self) -> None:
        q = self.edt_movie_search.text().strip().lower()
        mode = self.cmb_movie_filter.currentIndex()

        pool = list(self.movies_cache)
        if mode == 3:
            pool = sorted(pool, key=lambda m: str(m.get("added_at", "")), reverse=True)[:50]

        out: List[Dict[str, Any]] = []
        for m in pool:
            srcs = m.get("sources", [])
            providers = {s.get("provider", "videa") for s in srcs}
            if mode == 1 and "videa" not in providers:
                continue
            if mode == 2 and "archive" not in providers and "direct" not in providers:
                continue
            if mode == 4 and (not m.get("uncertain") and m.get("tmdb_id") is not None):
                continue
            if mode == 5 and m.get("availability_status") == "available" and not any(s.get("last_error") for s in srcs):
                continue
            if mode == 6 and len(srcs) <= 1:
                continue

            if q:
                vcodes = " ".join(s.get("vcode", "") for s in srcs).lower()
                hay = f"{m.get('id', '')} {m.get('hungarian_title', '')} {m.get('original_title', '')} {m.get('tmdb_id', '')} {vcodes}".lower()
                if q not in hay:
                    continue
            out.append(m)

        self.filtered_movies = out
        self.lbl_movie_count.setText(f"Találat: {len(out)} / {len(self.movies_cache)}")

        # Cap visible rows at 1500 for instantaneous UI responsiveness (all matchable via search/filter)
        visible = out[:1500]
        self.tbl_movies.setRowCount(len(visible))
        for r, m in enumerate(visible):
            srcs = m.get("sources", [])
            provs = ", ".join(sorted({s.get("provider", "videa") for s in srcs}))
            langs = ", ".join(m.get("available_languages", []))
            qual = m.get("best_quality", "-")
            tmdb_txt = f"{m.get('tmdb_id') or 'NINCS'} ({m.get('match_confidence', 0):.2f})"
            if m.get("uncertain"):
                tmdb_txt += " [!]"
            vals = [
                str(m.get("id", "")),
                str(m.get("hungarian_title", m.get("title", ""))),
                str(m.get("year") or "-"),
                str(len(srcs)),
                provs,
                f"{langs} • {qual}",
                tmdb_txt,
                str(m.get("availability_status", "-")),
                str(m.get("added_at", "-"))[:19],
            ]
            for c, v in enumerate(vals):
                cell = QTableWidgetItem(v)
                if c == 7 and v != "available":
                    cell.setForeground(QColor("#F87171"))
                self.tbl_movies.setItem(r, c, cell)

    def _on_movie_selected(self) -> None:
        rows = self.tbl_movies.selectionModel().selectedRows()
        if not rows:
            return
        idx = rows[0].row()
        if 0 <= idx < len(self.filtered_movies):
            self.txt_movie_json.setPlainText(json.dumps(self.filtered_movies[idx], ensure_ascii=False, indent=2))

    def _load_genres_and_config(self, admin_rep: Dict[str, Any]) -> None:
        stats = admin_rep.get("genre_stats", [])
        self.tbl_genres.setRowCount(len(stats))
        for r, g in enumerate(stats):
            self.tbl_genres.setItem(r, 0, QTableWidgetItem(str(g.get("slug", ""))))
            self.tbl_genres.setItem(r, 1, QTableWidgetItem(str(g.get("name", ""))))
            self.tbl_genres.setItem(r, 2, QTableWidgetItem(str(g.get("count", 0))))

        curated = load_json_safe(CURATED_FILE, {"items": []})
        excluded = load_json_safe(EXCLUDED_FILE, {})
        overrides = load_json_safe(OVERRIDES_FILE, {})
        tmdb_cache = load_json_safe(TMDB_CACHE_FILE, {})
        uncertain = admin_rep.get("uncertain_matches", [])
        near_dups = admin_rep.get("near_duplicates", [])

        report = {
            "tmdb_api_key_set_in_env": bool(os.environ.get("TMDB_API_KEY")),
            "videa_openapi_key_set_in_env": bool(os.environ.get("VIDEA_OPENAPI_KEY")),
            "curated_links_count": len(curated.get("items", [])),
            "tmdb_cache_entries": len(tmdb_cache) if isinstance(tmdb_cache, dict) else 0,
            "excluded": excluded,
            "tmdb_overrides_count": len(overrides.get("overrides", {})),
            "uncertain_matches_count": len(uncertain),
            "near_duplicates_count": len(near_dups),
            "uncertain_sample": uncertain[:15],
            "near_duplicates_sample": near_dups[:15],
        }
        self.txt_config_summary.setPlainText(json.dumps(report, ensure_ascii=False, indent=2))

    def start_local_indexer(self) -> None:
        if self.indexer_proc and self.indexer_proc.state() != QProcess.ProcessState.NotRunning:
            QMessageBox.information(self, "Már fut", "A helyi indexelő folyamat már fut.")
            return
        mode = self.cmb_mode.currentText()
        disc = self.spn_discover.value()
        val = self.spn_validate.value()

        args = [
            os.path.join(INDEXER_DIR, "main.py"),
            f"--{mode}",
            "--max-discover",
            str(disc),
            "--max-validate",
            str(val),
            "--fallback-demo",
        ]
        self._append_console(f"Helyi indexelő indítása: {sys.executable} {' '.join(args)}")
        if not os.environ.get("TMDB_API_KEY"):
            self._append_console("FIGYELEM: Nincs beállítva TMDB_API_KEY környezeti változó helyben (a GitHub Actions Secretet használja).")

        self.indexer_proc = QProcess(self)
        self.indexer_proc.setWorkingDirectory(ROOT_DIR)
        self.indexer_proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.indexer_proc.readyReadStandardOutput.connect(self._read_indexer_output)
        self.indexer_proc.finished.connect(self._on_indexer_finished)

        self.btn_run_local.setEnabled(False)
        self.btn_stop_local.setEnabled(True)
        self.progress.setVisible(True)
        self.tabs.setCurrentIndex(0)
        self.indexer_proc.start(sys.executable, args)

    def _read_indexer_output(self) -> None:
        if not self.indexer_proc:
            return
        data = self.indexer_proc.readAllStandardOutput().data().decode("utf-8", errors="replace")
        for line in data.splitlines():
            if line.strip():
                self.txt_console.appendPlainText(line)

    def stop_local_indexer(self) -> None:
        if self.indexer_proc and self.indexer_proc.state() != QProcess.ProcessState.NotRunning:
            self._append_console("Folyamat leállítása kérésre...")
            self.indexer_proc.terminate()

    def _on_indexer_finished(self, exit_code: int, _status: Any) -> None:
        self._append_console(f"Helyi indexelő befejeződött (kilépési kód: {exit_code}).")
        self.btn_run_local.setEnabled(True)
        self.btn_stop_local.setEnabled(False)
        self.progress.setVisible(False)
        self.refresh_all_data()

    def start_dry_run_probe(self) -> None:
        self.btn_dry_run.setEnabled(False)
        self.lbl_dry_summary.setText("Videa.hu kategóriaoldalak vizsgálata folyamatban...")
        self.progress.setVisible(True)
        pages = self.spn_dry_pages.value()

        worker = DryRunProbeWorker(pages=pages)
        thread = QThread(self)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.log_line.connect(self._append_console)
        worker.finished.connect(self._on_dry_run_finished)
        worker.finished.connect(thread.quit)
        thread.finished.connect(lambda: self._cleanup_worker(thread, worker))
        self.worker_threads.append(thread)
        thread.start()

    def _on_dry_run_finished(self, result: Dict[str, Any]) -> None:
        self.btn_dry_run.setEnabled(True)
        self.progress.setVisible(False)
        if not result.get("ok"):
            self.lbl_dry_summary.setText(f"Hiba: {result.get('error')}")
            return
        rows = result.get("rows", [])
        self.dry_rows_cache = rows
        new_c = sum(1 for r in rows if "ÚJ JELÖLT" in r["decision"])
        known_c = sum(1 for r in rows if "MÁR INDEXELVE" in r["decision"])
        filt_c = sum(1 for r in rows if "SZŰRVE" in r["decision"])
        self.lbl_dry_summary.setText(
            f"Megvizsgálva: {len(rows)} videó | Új felvehető film: {new_c} | Már indexelve: {known_c} | Kiszűrve: {filt_c}"
        )
        self.tbl_dry.setRowCount(len(rows))
        for idx, row in enumerate(rows):
            dur = row.get("duration")
            dur_str = f"{dur // 60}p {dur % 60:02d}mp" if isinstance(dur, int) else "-"
            vals = [
                str(row.get("page", "")),
                str(row.get("vcode", "")),
                str(row.get("title", "")),
                dur_str,
                str(row.get("channel", "")),
                str(row.get("quality", "-")),
                str(row.get("decision", "")),
            ]
            for c, v in enumerate(vals):
                cell = QTableWidgetItem(v)
                if c == 6:
                    if "ÚJ JELÖLT" in v:
                        cell.setForeground(QColor("#4ADE80"))
                    elif "MÁR INDEXELVE" in v:
                        cell.setForeground(QColor("#FFB800"))
                    else:
                        cell.setForeground(QColor("#94A3B8"))
                self.tbl_dry.setItem(idx, c, cell)

    def pull_from_github(self) -> None:
        self._append_console("git pull --rebase origin main futtatása...")
        try:
            res = subprocess.run(["git", "pull", "--rebase", "origin", "main"], cwd=ROOT_DIR, capture_output=True, text=True, timeout=25)
            self._append_console(res.stdout.strip() or res.stderr.strip() or "Kész.")
            self.refresh_all_data()
        except Exception as exc:
            self._append_console(f"Git pull hiba: {exc}")

    def trigger_github_workflow(self) -> None:
        gh = find_gh_cli()
        if not gh:
            QMessageBox.warning(self, "Hiányzó gh CLI", "A GitHub CLI ('gh') nem érhető el ezen a gépen.")
            return
        mode = self.cmb_mode.currentText()
        disc = str(self.spn_discover.value())
        val = str(self.spn_validate.value())
        try:
            res = subprocess.run(
                [gh, "workflow", "run", "daily-update.yml", "-R", "zsirafmix/csoroflix", "-f", f"mode={mode}", "-f", f"max_discover={disc}", "-f", f"max_validate={val}"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if res.returncode == 0:
                self._append_console(f"GitHub Actions workflow elindítva: {res.stdout.strip()}")
                QTimer.singleShot(2500, self.fetch_github_runs)
            else:
                QMessageBox.warning(self, "Workflow hiba", res.stderr or res.stdout)
        except Exception as exc:
            QMessageBox.warning(self, "Hiba", str(exc))

    def closeEvent(self, event: Any) -> None:
        self.auto_timer.stop()
        if self.indexer_proc and self.indexer_proc.state() != QProcess.ProcessState.NotRunning:
            self.indexer_proc.terminate()
            self.indexer_proc.waitForFinished(1500)
        for thread in list(self.worker_threads):
            try:
                thread.quit()
                thread.wait(3000)
            except Exception:
                pass
        super().closeEvent(event)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("CSOROFLIX Indexer Monitor")
    win = IndexerMonitorWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
