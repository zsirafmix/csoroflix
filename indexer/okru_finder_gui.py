#!/usr/bin/env python3
"""CSOROFLIX – OK.ru Magyar Nyelvű Mozifilm Listázó & TMDB Összesítő (PySide6)."""

from __future__ import annotations

import csv
import json
import os
import re
import sys
import time
import urllib.parse
import webbrowser
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import requests
from bs4 import BeautifulSoup
from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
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
    QVBoxLayout,
    QWidget,
)

INDEXER_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(INDEXER_DIR)
TMDB_CACHE_FILE = os.path.join(INDEXER_DIR, "cache", "tmdb_cache.json")
CURATED_FILE = os.path.join(INDEXER_DIR, "curated_links.json")
APP_ICON_PATH = os.path.join(ROOT_DIR, "webos-app", "assets", "logo-256.png")

if INDEXER_DIR not in sys.path:
    sys.path.insert(0, INDEXER_DIR)

from okru_core import is_hungarian_movie_text, load_json_safe, resolve_tmdb_link  # noqa: E402
from videa import (  # noqa: E402
    clean_upload_title,
    detect_language_and_subtitles,
    detect_quality,
    is_likely_series_episode,
)

DEFAULT_QUERIES = [
    'site:ok.ru/video "teljes film" magyarul',
    'site:ok.ru/video "teljes film" szinkronos',
    'site:ok.ru/video "magyarul" 1080p film',
    'site:ok.ru/video "teljes film" 720p',
    'site:ok.ru/video "vígjáték" "teljes film"',
    'site:ok.ru/video "akció" "teljes film"',
    'site:ok.ru/video "sci-fi" "teljes film"',
    'site:ok.ru/video "horror" "teljes film"',
    'site:ok.ru/video "animáció" OR "rajzfilm" magyarul',
    'site:ok.ru/video "thriller" "teljes film"',
]


class OkRuScanWorker(QObject):
    """Háttérszálon felderíti, megszűri (>50 perc, magyar) és TMDB-vel gazdagítja az OK.ru filmeket."""

    log_line = Signal(str)
    movie_found = Signal(dict)
    progress_changed = Signal(int, int)
    finished = Signal(dict)

    def __init__(
        self,
        queries: List[str],
        extra_urls: List[str],
        min_minutes: int = 50,
        max_results: int = 40,
        exclude_series: bool = True,
        tmdb_api_key: str = "",
    ) -> None:
        super().__init__()
        self.queries = queries
        self.extra_urls = extra_urls
        self.min_seconds = max(1, int(min_minutes)) * 60
        self.max_results = max(1, int(max_results))
        self.exclude_series = exclude_series
        self.tmdb_api_key = tmdb_api_key.strip()
        self._stop = False

    def stop(self) -> None:
        self._stop = True

    def run(self) -> None:
        session = requests.Session()
        session.headers.update(
            {
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
                "Accept-Language": "hu-HU,hu;q=0.9,en;q=0.8",
            }
        )

        tmdb_cache = load_json_safe(TMDB_CACHE_FILE, {})
        if not isinstance(tmdb_cache, dict):
            tmdb_cache = {}

        candidate_ids: List[str] = []
        seen_ids = set()

        def add_id(vid: str) -> None:
            if vid and vid not in seen_ids:
                seen_ids.add(vid)
                candidate_ids.append(vid)

        # 1. Process explicit user-provided OK.ru video/group/channel URLs first (respecting robots.txt rules)
        for u in self.extra_urls:
            if self._stop:
                break
            u = u.strip()
            if not u:
                continue
            m_direct = re.search(r"ok\.ru/video(?:embed)?/(\d{6,})", u)
            if m_direct:
                add_id(m_direct.group(1))
                continue
            # Disallowed search paths on ok.ru are skipped
            if "/search/" in u or "/dk?" in u:
                self.log_line.emit(f"[KIHAGYVA robots.txt miatt] Tiltott OK.ru kereső URL: {u}")
                continue
            try:
                self.log_line.emit(f"[OLDAL] OK.ru oldal vizsgálata: {u}")
                r = session.get(u, timeout=10)
                if r.status_code == 200:
                    found = re.findall(r"/video/(\d{6,})", r.text)
                    self.log_line.emit(f"  -> Talált videóazonosítók: {len(set(found))}")
                    for fid in found:
                        add_id(fid)
                else:
                    self.log_line.emit(f"  -> HTTP {r.status_code}")
                time.sleep(0.8)
            except Exception as exc:
                self.log_line.emit(f"  -> Hiba: {exc}")

        # 2. Discover candidate ok.ru/video/<ID> links via public web search (lite.duckduckgo.com)
        for idx, query in enumerate(self.queries, start=1):
            if self._stop or len(candidate_ids) >= self.max_results * 3:
                break
            self.log_line.emit(f"[KERESÉS {idx}/{len(self.queries)}] {query}")
            try:
                resp = session.get(
                    "https://lite.duckduckgo.com/lite/",
                    params={"q": query},
                    timeout=10,
                )
                if resp.status_code != 200:
                    self.log_line.emit(f"  -> Kereső HTTP {resp.status_code}, továbblépés.")
                    time.sleep(1.0)
                    continue
                low = resp.text.lower()
                if "captcha" in low or "anomaly.js" in low:
                    self.log_line.emit("  -> Anti-bot / CAPTCHA észlelve a keresőnél; kíméletes megállás.")
                    break
                vids = re.findall(r"ok\.ru/video(?:embed)?/(\d{6,})", resp.text)
                before = len(candidate_ids)
                for fid in vids:
                    add_id(fid)
                self.log_line.emit(f"  -> Új egyedi OK.ru azonosítók: +{len(candidate_ids) - before} (össz jelölt: {len(candidate_ids)})")
                time.sleep(1.1)
            except Exception as exc:
                self.log_line.emit(f"  -> Keresési hiba: {exc}")

        if not candidate_ids:
            self.finished.emit({"found": 0, "checked": 0, "filtered": 0, "stopped": self._stop})
            return

        # 3. Inspect each ok.ru/video/<ID>, filter >50min + Hungarian, match TMDB
        found_movies = 0
        filtered_cnt = 0
        checked_cnt = 0
        total_to_check = min(len(candidate_ids), self.max_results * 3)

        for vid in candidate_ids:
            if self._stop or found_movies >= self.max_results:
                break
            checked_cnt += 1
            self.progress_changed.emit(checked_cnt, total_to_check)
            watch_url = f"https://ok.ru/video/{vid}"
            embed_url = f"https://ok.ru/videoembed/{vid}"

            try:
                r = session.get(watch_url, timeout=10)
                if r.status_code != 200:
                    filtered_cnt += 1
                    self.log_line.emit(f"[KIHAGYVA HTTP {r.status_code}] {watch_url}")
                    time.sleep(0.6)
                    continue

                low_html = r.text.lower()
                if "showcaptcha" in low_html or "login" in r.url.lower() or "vkidautologin" in r.url.lower():
                    filtered_cnt += 1
                    self.log_line.emit(f"[KORLÁTOZVA / LOGIN / CAPTCHA] {watch_url}")
                    if "showcaptcha" in low_html:
                        self.log_line.emit("  -> OK.ru anti-bot ellenőrzés miatt megállítva.")
                        break
                    continue

                soup = BeautifulSoup(r.text, "lxml")

                def meta_prop(key: str) -> str:
                    el = soup.find("meta", attrs={"property": key}) or soup.find("meta", attrs={"name": key})
                    return (el.get("content") or "").strip() if el else ""

                raw_title = meta_prop("og:title") or (soup.title.string.strip() if soup.title and soup.title.string else "")
                desc = meta_prop("og:description")
                dur_str = meta_prop("og:video:duration")
                dur_sec = int(dur_str) if dur_str.isdigit() else 0

                if dur_sec < self.min_seconds:
                    filtered_cnt += 1
                    mins = dur_sec // 60 if dur_sec else 0
                    self.log_line.emit(f"[KISZŰRVE: {mins} perc < {self.min_seconds // 60}p] {raw_title} ({vid})")
                    time.sleep(0.6)
                    continue

                if self.exclude_series and is_likely_series_episode(raw_title):
                    filtered_cnt += 1
                    self.log_line.emit(f"[KISZŰRVE: sorozatrész] {raw_title}")
                    time.sleep(0.6)
                    continue

                ok_hun, reason = is_hungarian_movie_text(raw_title, desc)
                if not ok_hun:
                    filtered_cnt += 1
                    self.log_line.emit(f"[KISZŰRVE: {reason}] {raw_title}")
                    time.sleep(0.6)
                    continue

                cleaned = clean_upload_title(raw_title)
                lang, sub = detect_language_and_subtitles(f"{raw_title} {desc}", [])
                if lang == "ismeretlen":
                    lang = "magyar"
                qual = detect_quality(f"{raw_title} {desc}")

                tmdb_info = resolve_tmdb_link(
                    session=session,
                    hu_title=cleaned["hungarian_title_guess"],
                    orig_title=cleaned["original_title_guess"],
                    year=cleaned["year_guess"],
                    tmdb_cache=tmdb_cache,
                    api_key=self.tmdb_api_key,
                )

                movie_row = {
                    "video_id": vid,
                    "title": cleaned["hungarian_title_guess"],
                    "original_title": cleaned["original_title_guess"],
                    "raw_title": raw_title,
                    "year": cleaned["year_guess"] or "-",
                    "duration_min": dur_sec // 60,
                    "duration_sec": dur_sec,
                    "quality": qual,
                    "language": f"{lang}" + (f" ({sub} felirat)" if sub == "magyar" else ""),
                    "watch_url": watch_url,
                    "embed_url": embed_url,
                    "tmdb_url": tmdb_info["tmdb_url"],
                    "tmdb_id": tmdb_info["tmdb_id"],
                    "tmdb_rating": tmdb_info["tmdb_rating"],
                    "genres": tmdb_info["genres"],
                    "tmdb_source": tmdb_info["source"],
                }
                found_movies += 1
                self.movie_found.emit(movie_row)
                self.log_line.emit(
                    f"[FELVÉVE #{found_movies}] {movie_row['title']} ({movie_row['year']}) • {movie_row['duration_min']} perc -> {movie_row['tmdb_url']}"
                )
                time.sleep(0.8)
            except Exception as exc:
                filtered_cnt += 1
                self.log_line.emit(f"[HIBA] {watch_url}: {exc}")

        self.finished.emit(
            {
                "found": found_movies,
                "checked": checked_cnt,
                "filtered": filtered_cnt,
                "stopped": self._stop,
            }
        )


class OkRuFinderWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("CSOROFLIX • OK.ru Magyar Mozifilm Listázó & TMDB Összesítő")
        self.resize(1380, 860)
        if os.path.exists(APP_ICON_PATH):
            self.setWindowIcon(QIcon(APP_ICON_PATH))

        self.results: List[Dict[str, Any]] = []
        self.worker: Optional[OkRuScanWorker] = None
        self.worker_thread: Optional[QThread] = None

        self._apply_theme()
        self._build_ui()

    def _apply_theme(self) -> None:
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
            QLineEdit, QSpinBox {
                background-color: #131B29;
                color: #FFFFFF;
                border: 1px solid #2B394F;
                border-radius: 6px;
                padding: 6px 10px;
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

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        # Title Header
        hdr = QHBoxLayout()
        lbl = QLabel("CSOROFLIX • OK.ru Magyar Mozifilm Kereső & Táblázatos Összesítő")
        lbl.setObjectName("BrandTitle")
        hdr.addWidget(lbl)
        hdr.addStretch(1)
        self.lbl_stats = QLabel("Kész a keresésre • Minimum hossz: 50 perc")
        self.lbl_stats.setStyleSheet("color: #CBD5E1; font-weight: 700;")
        hdr.addWidget(self.lbl_stats)
        root.addLayout(hdr)

        # Settings Card
        cfg_frame = QFrame()
        cfg_frame.setObjectName("Card")
        cfg_lay = QVBoxLayout(cfg_frame)
        cfg_lay.setContentsMargins(12, 10, 12, 10)
        cfg_lay.setSpacing(8)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Egyedi film / kulcsszó (opcionális):"))
        self.edt_custom_query = QLineEdit()
        self.edt_custom_query.setPlaceholderText("pl. Macskafogó, Keresztapa, horror 2024 (üresen hagyva az általános magyar mozifilmeket gyűjti)")
        row1.addWidget(self.edt_custom_query, 2)

        row1.addWidget(QLabel("Min. hossz (perc):"))
        self.spn_min_mins = QSpinBox()
        self.spn_min_mins.setRange(20, 180)
        self.spn_min_mins.setValue(50)
        row1.addWidget(self.spn_min_mins)

        row1.addWidget(QLabel("Max film (db):"))
        self.spn_max_items = QSpinBox()
        self.spn_max_items.setRange(5, 200)
        self.spn_max_items.setValue(30)
        row1.addWidget(self.spn_max_items)

        self.chk_no_series = QCheckBox("Sorozatepizódok kizárása")
        self.chk_no_series.setChecked(True)
        row1.addWidget(self.chk_no_series)
        cfg_lay.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Extra OK.ru linkek / nyilvános csoportok (vesszővel elválasztva):"))
        self.edt_extra_urls = QLineEdit()
        self.edt_extra_urls.setPlaceholderText("pl. https://ok.ru/group/..., https://ok.ru/video/10100824148593")
        row2.addWidget(self.edt_extra_urls, 2)

        row2.addWidget(QLabel("TMDB API kulcs (opcionális):"))
        self.edt_tmdb_key = QLineEdit()
        self.edt_tmdb_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.edt_tmdb_key.setText(os.environ.get("TMDB_API_KEY", ""))
        self.edt_tmdb_key.setPlaceholderText("Üresen is működik (helyi cache + TMDB kereső)")
        row2.addWidget(self.edt_tmdb_key, 1)

        self.btn_start = QPushButton("Keresés indítása")
        self.btn_start.setObjectName("PrimaryBtn")
        self.btn_start.clicked.connect(self.start_scan)
        row2.addWidget(self.btn_start)

        self.btn_stop = QPushButton("Leállítás")
        self.btn_stop.setObjectName("DangerBtn")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.stop_scan)
        row2.addWidget(self.btn_stop)
        cfg_lay.addLayout(row2)
        root.addWidget(cfg_frame)

        # Progress Bar
        self.progress = QProgressBar()
        self.progress.setValue(0)
        self.progress.setFixedHeight(16)
        root.addWidget(self.progress)

        # Main Splitter: Top Summary Table, Bottom Live Log & Quick Actions
        splitter = QSplitter(Qt.Orientation.Vertical)

        # Results Table Box
        tbl_box = QWidget()
        tbl_lay = QVBoxLayout(tbl_box)
        tbl_lay.setContentsMargins(0, 0, 0, 0)

        flt_bar = QHBoxLayout()
        flt_bar.addWidget(QLabel("Összesített Mozifilm Táblázat:"))
        self.edt_filter = QLineEdit()
        self.edt_filter.setPlaceholderText("Szűrés a talált filmek között (cím, év, műfaj, TMDB ID)...")
        self.edt_filter.textChanged.connect(self._render_table)
        flt_bar.addWidget(self.edt_filter, 1)

        btn_open_ok = QPushButton("OK.ru megnyitása")
        btn_open_ok.clicked.connect(lambda: self._open_selected_url("watch_url"))
        flt_bar.addWidget(btn_open_ok)

        btn_open_tmdb = QPushButton("TMDB megnyitása")
        btn_open_tmdb.clicked.connect(lambda: self._open_selected_url("tmdb_url"))
        flt_bar.addWidget(btn_open_tmdb)

        btn_csv = QPushButton("Export CSV (Excel)")
        btn_csv.clicked.connect(self.export_csv)
        flt_bar.addWidget(btn_csv)

        btn_json = QPushButton("Export JSON")
        btn_json.clicked.connect(self.export_json)
        flt_bar.addWidget(btn_json)

        btn_curate = QPushButton("+ Mentés CSOROFLIX listába")
        btn_curate.clicked.connect(self.add_selected_to_curated)
        flt_bar.addWidget(btn_curate)
        tbl_lay.addLayout(flt_bar)

        self.tbl_results = QTableWidget(0, 9)
        self.tbl_results.setHorizontalHeaderLabels(
            [
                "Filmcím",
                "Év",
                "Hossz",
                "Minőség",
                "Nyelv",
                "OK.ru Link",
                "Embed Link",
                "TMDB Link",
                "Eredeti OK.ru feltöltés",
            ]
        )
        self.tbl_results.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.tbl_results.horizontalHeader().setStretchLastSection(True)
        self.tbl_results.setColumnWidth(0, 210)
        self.tbl_results.setColumnWidth(1, 55)
        self.tbl_results.setColumnWidth(2, 75)
        self.tbl_results.setColumnWidth(3, 75)
        self.tbl_results.setColumnWidth(4, 115)
        self.tbl_results.setColumnWidth(5, 225)
        self.tbl_results.setColumnWidth(6, 225)
        self.tbl_results.setColumnWidth(7, 240)
        self.tbl_results.setAlternatingRowColors(True)
        self.tbl_results.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_results.itemDoubleClicked.connect(lambda _: self._open_selected_url("watch_url"))
        tbl_lay.addWidget(self.tbl_results)
        splitter.addWidget(tbl_box)

        # Log Console Box
        log_box = QWidget()
        log_lay = QVBoxLayout(log_box)
        log_lay.setContentsMargins(0, 0, 0, 0)
        log_lay.addWidget(QLabel("Élő keresési, hossz-szűrési és TMDB-egyeztetési napló:"))
        self.txt_log = QPlainTextEdit()
        self.txt_log.setReadOnly(True)
        log_lay.addWidget(self.txt_log)
        splitter.addWidget(log_box)

        splitter.setSizes([520, 200])
        root.addWidget(splitter, 1)

    def _log(self, msg: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self.txt_log.appendPlainText(f"[{ts}] {msg}")

    def start_scan(self) -> None:
        if self.worker_thread and self.worker_thread.isRunning():
            return

        self.results = []
        self._render_table()
        self.txt_log.clear()
        self.progress.setValue(0)
        self.progress.setMaximum(0)

        custom_q = self.edt_custom_query.text().strip()
        if custom_q:
            queries = [
                f'site:ok.ru/video "{custom_q}" teljes film',
                f'site:ok.ru/video "{custom_q}" magyarul',
                f'site:ok.ru/video {custom_q}',
            ]
        else:
            queries = list(DEFAULT_QUERIES)

        extras = [x.strip() for x in self.edt_extra_urls.text().split(",") if x.strip()]

        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.lbl_stats.setText("Keresés és szűrés folyamatban...")

        self.worker = OkRuScanWorker(
            queries=queries,
            extra_urls=extras,
            min_minutes=self.spn_min_mins.value(),
            max_results=self.spn_max_items.value(),
            exclude_series=self.chk_no_series.isChecked(),
            tmdb_api_key=self.edt_tmdb_key.text(),
        )
        self.worker_thread = QThread(self)
        self.worker.moveToThread(self.worker_thread)
        self.worker_thread.started.connect(self.worker.run)
        self.worker.log_line.connect(self._log)
        self.worker.movie_found.connect(self._on_movie_found)
        self.worker.progress_changed.connect(self._on_progress)
        self.worker.finished.connect(self._on_finished)
        self.worker.finished.connect(self.worker_thread.quit)
        self.worker_thread.start()

    def stop_scan(self) -> None:
        if self.worker:
            self._log("Keresés leállítása...")
            self.worker.stop()
            self.btn_stop.setEnabled(False)

    def _on_progress(self, current: int, total: int) -> None:
        self.progress.setMaximum(max(1, total))
        self.progress.setValue(current)
        self.lbl_stats.setText(f"Ellenőrizve: {current}/{total} • Talált magyar mozifilm: {len(self.results)}")

    def _on_movie_found(self, row: Dict[str, Any]) -> None:
        self.results.append(row)
        self._render_table()
        self.lbl_stats.setText(f"Talált magyar mozifilm: {len(self.results)} (folyamatban...)")

    def _on_finished(self, summary: Dict[str, Any]) -> None:
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.progress.setMaximum(max(1, summary.get("checked", 1)))
        self.progress.setValue(summary.get("checked", 1))
        status_word = "Megszakítva" if summary.get("stopped") else "Kész"
        self.lbl_stats.setText(
            f"{status_word} • Talált >{self.spn_min_mins.value()}p magyar mozifilm: {summary.get('found', 0)} "
            f"(ellenőrzött: {summary.get('checked', 0)}, kiszűrve: {summary.get('filtered', 0)})"
        )
        self._log(
            f"=== ÖSSZESÍTÉS === Találatok: {summary.get('found', 0)}, Ellenőrizve: {summary.get('checked', 0)}, Kiszűrve: {summary.get('filtered', 0)}"
        )

    def _filtered_rows(self) -> List[Dict[str, Any]]:
        q = self.edt_filter.text().strip().lower()
        if not q:
            return self.results
        out = []
        for r in self.results:
            hay = f"{r.get('title', '')} {r.get('raw_title', '')} {r.get('year', '')} {r.get('tmdb_id', '')} {r.get('genres', '')}".lower()
            if q in hay:
                out.append(r)
        return out

    def _render_table(self) -> None:
        rows = self._filtered_rows()
        self.tbl_results.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [
                str(r.get("title", "")),
                str(r.get("year", "-")),
                f"{r.get('duration_min', 0)} perc",
                str(r.get("quality", "-")),
                str(r.get("language", "-")),
                str(r.get("watch_url", "")),
                str(r.get("embed_url", "")),
                str(r.get("tmdb_url", "")),
                str(r.get("raw_title", "")),
            ]
            for c, val in enumerate(vals):
                item = QTableWidgetItem(val)
                if c in (5, 7):
                    item.setForeground(QColor("#FFB800" if c == 5 else "#60A5FA"))
                self.tbl_results.setItem(i, c, item)

    def _selected_row_dict(self) -> Optional[Dict[str, Any]]:
        sel = self.tbl_results.selectionModel().selectedRows()
        if not sel:
            return None
        rows = self._filtered_rows()
        idx = sel[0].row()
        return rows[idx] if 0 <= idx < len(rows) else None

    def _open_selected_url(self, field: str) -> None:
        row = self._selected_row_dict()
        if not row:
            QMessageBox.information(self, "Nincs kijelölés", "Jelölj ki egy sort a táblázatban.")
            return
        url = row.get(field)
        if url:
            webbrowser.open(url)

    def export_csv(self) -> None:
        if not self.results:
            QMessageBox.information(self, "Üres táblázat", "Nincs exportálható találat.")
            return
        default_path = os.path.join(ROOT_DIR, "dist", f"okru_magyar_filmek_{datetime.now().strftime('%Y%m%d_%H%M')}.csv")
        os.makedirs(os.path.dirname(default_path), exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(self, "Mentés CSV-be", default_path, "CSV fájl (*.csv)")
        if not path:
            return
        fields = ["title", "year", "duration_min", "quality", "language", "watch_url", "embed_url", "tmdb_url", "tmdb_id", "tmdb_rating", "genres", "raw_title"]
        with open(path, "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore", delimiter=";")
            w.writeheader()
            w.writerows(self.results)
        self._log(f"CSV export mentve: {path}")
        QMessageBox.information(self, "Mentve", f"CSV exportálva:\n{path}")

    def export_json(self) -> None:
        if not self.results:
            QMessageBox.information(self, "Üres táblázat", "Nincs exportálható találat.")
            return
        default_path = os.path.join(ROOT_DIR, "dist", f"okru_magyar_filmek_{datetime.now().strftime('%Y%m%d_%H%M')}.json")
        os.makedirs(os.path.dirname(default_path), exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(self, "Mentés JSON-be", default_path, "JSON fájl (*.json)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.results, fh, ensure_ascii=False, indent=2)
        self._log(f"JSON export mentve: {path}")
        QMessageBox.information(self, "Mentve", f"JSON exportálva:\n{path}")

    def add_selected_to_curated(self) -> None:
        row = self._selected_row_dict()
        if not row:
            QMessageBox.information(self, "Nincs kijelölés", "Jelölj ki egy filmet a táblázatban.")
            return
        curated = load_json_safe(CURATED_FILE, {"description": "Engedélyezett filmforrások", "items": []})
        items = curated.get("items", [])
        if any(it.get("url") == row["watch_url"] for it in items):
            QMessageBox.information(self, "Már szerepel", "Ez az OK.ru film már benne van a curated_links.json listában.")
            return
        entry: Dict[str, Any] = {
            "url": row["embed_url"],
            "watch_url": row["watch_url"],
            "provider": "okru",
            "title": row["title"],
            "duration": row["duration_sec"],
            "quality": row["quality"],
            "language": "magyar",
            "added_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        if str(row.get("year", "")).isdigit():
            entry["year"] = int(row["year"])
        if str(row.get("tmdb_id", "")).isdigit():
            entry["tmdb_id"] = int(row["tmdb_id"])
        items.append(entry)
        curated["items"] = items
        with open(CURATED_FILE, "w", encoding="utf-8") as fh:
            json.dump(curated, fh, ensure_ascii=False, indent=2)
        self._log(f"Hozzáadva a curated_links.json-hoz: {row['title']} ({row['embed_url']})")
        QMessageBox.information(self, "Hozzáadva", f"Elmentve a curated_links.json-ba:\n{row['title']}")

    def closeEvent(self, event: Any) -> None:
        if self.worker:
            self.worker.stop()
        if self.worker_thread and self.worker_thread.isRunning():
            self.worker_thread.quit()
            self.worker_thread.wait(3000)
        super().closeEvent(event)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("CSOROFLIX OK.ru Film Listázó")
    win = OkRuFinderWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
