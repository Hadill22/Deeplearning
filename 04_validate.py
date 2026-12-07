"""Validation Data Quality et génération des rapports du projet."""

import json
import logging
from datetime import datetime, timezone
from html import escape
from pathlib import Path

import pandas as pd

import os
from config import PROCESSED, ROOT

REPORT_DIR = ROOT / "reports"
LOG_DIR = ROOT / "logs"

DATA_DIR = Path(os.getenv("DATA_PROCESSED_DIR", str(PROCESSED)))

MOVIES_FILE = DATA_DIR / "movies.csv"
RATINGS_FILE = DATA_DIR / "ratings.csv"

EXPECTED_MOVIE_COLUMNS = {
    "tmdb_id", "title", "overview", "poster_path",
    "runtime", "vote_average", "genres_ml", "genres_tmdb",
    "has_overview", "has_poster", "release_year",
    "movielens_id", "n_ratings",
}

EXPECTED_RATING_COLUMNS = {
    "userId", "movieId", "rating", "timestamp", "tmdb_id"
}

def setup_logging():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=LOG_DIR / "data_quality.log",
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        encoding="utf-8",
        force=True,
    )

def parse_json_list(value):
    if not isinstance(value, str) or not value.strip():
        return []
    try:
        result = json.loads(value)
        return result if isinstance(result, list) else []
    except (json.JSONDecodeError, TypeError):
        return []

def add_check(checks, name, passed, details):
    checks.append({
        "check": name,
        "status": "PASS" if passed else "FAIL",
        "details": str(details),
    })

def validate():
    setup_logging()
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    checks = []
    metrics = {}

    if not MOVIES_FILE.exists() or not RATINGS_FILE.exists():
        raise FileNotFoundError(
            "Fichiers processed manquants. Lance d'abord la normalisation."
        )

    movies = pd.read_csv(MOVIES_FILE)
    ratings = pd.read_csv(RATINGS_FILE)

    metrics["movies_count"] = int(len(movies))
    metrics["ratings_count"] = int(len(ratings))

    # 1. Schema
    missing_movie_columns = sorted(
        EXPECTED_MOVIE_COLUMNS - set(movies.columns)
    )
    missing_rating_columns = sorted(
        EXPECTED_RATING_COLUMNS - set(ratings.columns)
    )

    add_check(
        checks, "movies_schema",
        not missing_movie_columns,
        f"Colonnes manquantes: {missing_movie_columns}",
    )
    add_check(
        checks, "ratings_schema",
        not missing_rating_columns,
        f"Colonnes manquantes: {missing_rating_columns}",
    )

    # 2. Types et identifiants
    if "tmdb_id" in movies:
        valid_ids = pd.to_numeric(movies["tmdb_id"], errors="coerce").notna()
        add_check(
            checks, "tmdb_id_valid",
            bool(valid_ids.all()),
            f"{int((~valid_ids).sum())} identifiants invalides",
        )

        duplicate_ids = int(movies["tmdb_id"].duplicated().sum())
        add_check(
            checks, "duplicate_tmdb_ids",
            duplicate_ids == 0,
            f"{duplicate_ids} identifiants TMDB dupliqués",
        )

    # 3. Missing values
    missing = movies.isna().sum().to_dict()
    metrics["missing_values_movies"] = {
        key: int(value) for key, value in missing.items()
    }

    missing_overview = (
        movies["overview"].fillna("").astype(str).str.strip().eq("").sum()
        if "overview" in movies else len(movies)
    )
    missing_poster = (
        movies["poster_path"].fillna("").astype(str).str.strip().eq("").sum()
        if "poster_path" in movies else len(movies)
    )

    add_check(
        checks, "overview_completeness",
        missing_overview == 0,
        f"{missing_overview} descriptions absentes",
    )
    add_check(
        checks, "poster_metadata_completeness",
        missing_poster == 0,
        f"{missing_poster} chemins de poster absents",
    )

    # 4. Duplicates
    duplicate_movies = int(movies.duplicated().sum())
    duplicate_ratings = int(ratings.duplicated().sum())

    add_check(
        checks, "duplicate_movie_rows",
        duplicate_movies == 0,
        f"{duplicate_movies} lignes films dupliquées",
    )
    add_check(
        checks, "duplicate_rating_rows",
        duplicate_ratings == 0,
        f"{duplicate_ratings} lignes évaluations dupliquées",
    )

    # 5. Valeurs et outliers
    if "rating" in ratings:
        rating_values = pd.to_numeric(ratings["rating"], errors="coerce")
        valid_rating = rating_values.between(0.5, 5.0)
        add_check(
            checks, "rating_range",
            bool(valid_rating.all()),
            f"{int((~valid_rating).sum())} évaluations hors [0.5, 5]",
        )

    outliers = {}
    for column in ("runtime", "popularity", "vote_average", "vote_count"):
        if column not in movies:
            continue

        values = pd.to_numeric(movies[column], errors="coerce").dropna()
        if values.empty:
            outliers[column] = 0
            continue

        q1 = values.quantile(0.25)
        q3 = values.quantile(0.75)
        iqr = q3 - q1
        count = int(
            ((values < q1 - 1.5 * iqr) |
             (values > q3 + 1.5 * iqr)).sum()
        )
        outliers[column] = count

    metrics["outliers_iqr"] = outliers
    add_check(
        checks, "outlier_analysis",
        True,
        f"Nombre de valeurs atypiques par colonne: {outliers}",
    )

    # 6. Cohérence intermodale
    consistency_errors = []

    if {"has_overview", "overview"}.issubset(movies.columns):
        actual = movies["overview"].fillna("").astype(str).str.strip().ne("")
        declared = movies["has_overview"].fillna(False).astype(bool)
        errors = int((actual != declared).sum())
        consistency_errors.append(f"overview flags: {errors}")

    if {"has_poster", "poster_path"}.issubset(movies.columns):
        actual = movies["poster_path"].fillna("").astype(str).str.strip().ne("")
        declared = movies["has_poster"].fillna(False).astype(bool)
        errors = int((actual != declared).sum())
        consistency_errors.append(f"poster flags: {errors}")

    year_mismatches = 0
    if {"release_year", "ml_year"}.issubset(movies.columns):
        tmdb_year = pd.to_numeric(movies["release_year"], errors="coerce")
        ml_year = pd.to_numeric(movies["ml_year"], errors="coerce")
        valid_years = tmdb_year.notna() & ml_year.notna()
        year_mismatches = int(
            ((tmdb_year - ml_year).abs() > 1).where(valid_years, False).sum()
        )
        consistency_errors.append(
            f"year mismatches > 1 year: {year_mismatches}"
        )

    genre_jaccard = []
    if {"genres_ml", "genres_tmdb"}.issubset(movies.columns):
        for _, row in movies.iterrows():
            left = set(parse_json_list(row["genres_ml"]))
            right = set(parse_json_list(row["genres_tmdb"]))
            union = left | right
            if union:
                genre_jaccard.append(len(left & right) / len(union))

    metrics["mean_genre_jaccard"] = (
        round(sum(genre_jaccard) / len(genre_jaccard), 4)
        if genre_jaccard else None
    )

    add_check(
        checks, "intermodal_consistency",
        all("0" in item.split(":")[-1] for item in consistency_errors),
        "; ".join(consistency_errors) or "Aucun contrôle disponible",
    )

    # 7. Références entre évaluations et films
        # 7. Couverture des références ratings -> catalogue TMDB
    if "tmdb_id" in movies.columns and "tmdb_id" in ratings.columns:
        movie_ids = set(movies["tmdb_id"].dropna())
        rating_ids = set(ratings["tmdb_id"].dropna())

        unknown_ids = rating_ids - movie_ids
        known_ids = rating_ids & movie_ids

        coverage = (
            round(len(known_ids) / len(rating_ids) * 100, 2)
            if rating_ids else 0
        )

        metrics["ratings_catalog_coverage_pct"] = coverage

        add_check(
            checks,
            "ratings_movie_references",
            True,
            (
                f"{len(known_ids)} références présentes, "
                f"{len(unknown_ids)} absentes du catalogue échantillonné, "
                f"couverture: {coverage}%"
            ),
        )

    # 8. Prévention de fuite de données
    forbidden_features = {
        "rating", "timestamp", "userId", "movieId"
    }
    leakage_columns = sorted(forbidden_features.intersection(movies.columns))
    add_check(
        checks, "feature_leakage",
        len(leakage_columns) == 0,
        f"Colonnes de comportement interdites dans movies.csv: {leakage_columns}",
    )

    # Résultat global
    passed = sum(c["status"] == "PASS" for c in checks)
    failed = sum(c["status"] == "FAIL" for c in checks)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": "MovieLens + TMDB multimodal dataset",
        "metrics": metrics,
        "summary": {
            "total_checks": len(checks),
            "passed": passed,
            "failed": failed,
            "success_rate": round(100 * passed / len(checks), 2)
                if checks else 0,
        },
        "checks": checks,
    }

    json_path = REPORT_DIR / "quality_report.json"
    json_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    rows = "".join(
        "<tr>"
        f"<td>{escape(c['check'])}</td>"
        f"<td>{escape(c['status'])}</td>"
        f"<td>{escape(c['details'])}</td>"
        "</tr>"
        for c in checks
    )

    html = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<title>Movie Recommendation - Data Quality Report</title>
<style>
body {{ font-family: Arial; margin: 35px; color: #222; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ddd; padding: 10px; text-align: left; }}
th {{ background: #eee; }}
.PASS {{ color: green; font-weight: bold; }}
.FAIL {{ color: red; font-weight: bold; }}
</style>
</head>
<body>
<h1>Data Quality Report</h1>
<p>Generated at: {escape(report['generated_at'])}</p>
<p>Films: {len(movies)} | Ratings: {len(ratings)}</p>
<h2>Summary</h2>
<p>Passed: {passed} | Failed: {failed} | Total: {len(checks)}</p>
<table>
<tr><th>Check</th><th>Status</th><th>Details</th></tr>
{rows}
</table>
</body>
</html>"""

    html_path = REPORT_DIR / "quality_report.html"
    html_path.write_text(html, encoding="utf-8")

    logging.info(
        "Validation terminée: %s PASS, %s FAIL", passed, failed
    )
    print(f"Validation terminée: {passed} PASS / {failed} FAIL")
    print(f"JSON: {json_path}")
    print(f"HTML: {html_path}")

    return report


if __name__ == "__main__":
    result = validate()
    if result["summary"]["failed"] > 0:
        raise SystemExit(1)