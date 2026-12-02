"""Lightweight accent-insensitive chunked search index generator."""

from __future__ import annotations

import json
import os
import unicodedata
from typing import Any, Dict, List


def fold_accents(text: str) -> str:
    """Convert Hungarian accented characters into ASCII equivalents for search matching."""
    nfkd = unicodedata.normalize("NFKD", (text or "").lower())
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def generate_search_index(
    movies: List[Dict[str, Any]],
    staging_dir: str,
    catalog_version: str,
    chunk_size: int = 50,
) -> Dict[str, Any]:
    """Build compact, chunked search index files under staging_dir/search/."""
    search_dir = os.path.join(staging_dir, "search")
    chunks_dir = os.path.join(search_dir, "chunks")
    os.makedirs(chunks_dir, exist_ok=True)

    active = [m for m in movies if m.get("availability_status", "available") != "unavailable"]
    entries: List[Dict[str, Any]] = []
    years_set = set()
    genres_set = set()
    certs_set = set()
    qualities_set = set()

    for m in active:
        title = m.get("hungarian_title") or m.get("original_title") or ""
        orig = m.get("original_title") or ""
        director = m.get("director") or ""
        cast = m.get("cast", [])[:6]
        genres = m.get("genres", [])
        year = m.get("year")
        cert = m.get("certification", "KN")
        quality = m.get("best_quality", "ismeretlen")

        if year:
            years_set.add(int(year))
        for g in genres:
            genres_set.add(g)
        if cert:
            certs_set.add(cert)
        if quality:
            qualities_set.add(quality)

        searchable_blob = fold_accents(
            " ".join([title, orig, str(year or ""), director, " ".join(cast), " ".join(genres), " ".join(m.get("categories", []))])
        )
        entries.append(
            {
                "id": m["id"],
                "t": title,
                "ot": orig,
                "tf": fold_accents(title),
                "otf": fold_accents(orig),
                "sb": searchable_blob,
                "y": year,
                "g": m.get("categories", []),
                "gn": genres[:3],
                "d": director,
                "c": cast[:4],
                "r": m.get("rating", 0.0),
                "rt": m.get("runtime", 0),
                "cert": cert,
                "l": m.get("available_languages", ["ismeretlen"]),
                "sub": m.get("subtitles", ["ismeretlen"]),
                "q": quality,
                "p": m.get("poster_url", ""),
                "s": len([src for src in m.get("sources", []) if src.get("status", "available") != "unavailable"]),
                "dp": 1 if any(src.get("stream_type") == "video" for src in m.get("sources", [])) else 0,
            }
        )

    chunk_files: List[Dict[str, Any]] = []
    total_chunks = max(1, (len(entries) + chunk_size - 1) // chunk_size)
    for i in range(total_chunks):
        slice_items = entries[i * chunk_size : (i + 1) * chunk_size]
        rel_path = f"chunks/chunk-{i + 1:03d}.json"
        full_path = os.path.join(search_dir, rel_path)
        with open(full_path, "w", encoding="utf-8") as fh:
            json.dump({"chunk": i + 1, "items": slice_items}, fh, ensure_ascii=False, separators=(",", ":"))
        chunk_files.append(
            {
                "path": f"search/{rel_path}",
                "count": len(slice_items),
                "bytes": os.path.getsize(full_path),
            }
        )

    decades = sorted({(y // 10) * 10 for y in years_set})
    manifest = {
        "version": catalog_version,
        "total_items": len(entries),
        "chunk_size": chunk_size,
        "chunks": chunk_files,
        "facets": {
            "years": sorted(years_set, reverse=True),
            "decades": sorted(decades, reverse=True),
            "certifications": sorted(certs_set),
            "qualities": sorted(qualities_set),
            "genres": sorted(genres_set),
        },
    }
    with open(os.path.join(search_dir, "index.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)

    return manifest
