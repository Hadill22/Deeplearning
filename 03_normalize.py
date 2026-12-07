
"""Étape 3 : RAW -> PROCESSED (couche silver).

Produit dans data/processed/ :
  - movies.csv          : une ligne par film, schéma harmonisé
  - ratings.csv         : notations MovieLens avec tmdb_id
  - quality_report.json : contrôles de cohérence entre sources
"""

import json
import logging
import re

import pandas as pd

from config import (
    CANONICAL_GENRES,
    ML_DIR,
    ML_TO_CANONICAL,
    ML_VERSION,
    POSTER_DIR,
    PROCESSED,
    TMDB_DIR,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)
log = logging.getLogger("normalize")

YEAR_RE = re.compile(r"\((\d{4})\)\s*$")

# Harmonisation des codes de langue TMDB.
LANG_FIXES = {
    "cn": "zh",
    "xx": None,
}

def normalize_lang(code):
    code = (code or "").strip().lower()
    return LANG_FIXES.get(code, code) or None

def parse_ml_title(title: str) -> tuple[str, float]:
    """'Toy Story (1995)' -> ('Toy Story', 1995)."""
    m = YEAR_RE.search(title)
    if m:
        return title[:m.start()].strip(), float(m.group(1))
    return title.strip(), float("nan")

def ml_genres_to_canonical(raw: str) -> list[str]:
    out = []
    for genre in str(raw).split("|"):
        mapped = ML_TO_CANONICAL.get(genre)
        if mapped and mapped not in out:
            out.append(mapped)
    return out

def load_tmdb_records() -> pd.DataFrame:
    rows = []
    files = sorted(TMDB_DIR.glob("*.json"))

    log.info("Lecture de %d fichiers JSON...", len(files))

    for n, file in enumerate(files, 1):
        data = json.loads(file.read_text(encoding="utf-8"))

        overview = (data.get("overview") or "").strip()
        poster_file = POSTER_DIR / f"{data['id']}.jpg"

        genres = [
            genre["name"]
            for genre in data.get("genres", [])
        ]

        rows.append({
            "tmdb_id": data["id"],
            "imdb_id": data.get("imdb_id"),
            "title": data.get("title"),
            "release_date": pd.to_datetime(
                data.get("release_date") or None,
                errors="coerce"
            ),
            "overview": overview,
            "tagline": (data.get("tagline") or "").strip(),
            "poster_path": data.get("poster_path"),
            "runtime": data.get("runtime") or None,
            "popularity": data.get("popularity"),
            "vote_average": data.get("vote_average"),
            "vote_count": data.get("vote_count"),
            "original_language_raw": (
                data.get("original_language") or ""
            ).lower() or None,
            "original_language": normalize_lang(
                data.get("original_language")
            ),
            "genres_tmdb": genres,
            "keywords": [
                keyword["name"]
                for keyword in data.get("keywords", {}).get("keywords", [])
            ],
            "has_overview": bool(overview),
            "has_poster": poster_file.exists(),
            "has_runtime": bool(data.get("runtime")),
        })

        if n % 2000 == 0:
            log.info("%d/%d fichiers lus", n, len(files))

    return pd.DataFrame(rows)

def save_csv(df: pd.DataFrame, path) -> None:
    """Exporter les données CSV en conservant les listes au format JSON."""
    export = df.copy()

    for col in export.columns:
        contains_lists = export[col].map(
            lambda value: isinstance(value, (list, dict))
        ).any()

        if contains_lists:
            export[col] = export[col].apply(
                lambda value: json.dumps(value, ensure_ascii=False)
                if isinstance(value, (list, dict))
                else value
            )

    export.to_csv(
        path,
        index=False,
        encoding="utf-8-sig"
    )

def main() -> None:
    base = ML_DIR / ML_VERSION

    links = pd.read_csv(base / "links.csv")
    ml_movies = pd.read_csv(base / "movies.csv")
    ratings = pd.read_csv(base / "ratings.csv")

    tmdb = load_tmdb_records()
    log.info("%d films TMDB chargés", len(tmdb))

    if tmdb.empty:
        raise ValueError("Aucun fichier JSON TMDB trouvé.")

    # MovieLens : titre, année et genres harmonisés.
    parsed = ml_movies["title"].apply(parse_ml_title)
    ml_movies["ml_title"] = parsed.str[0]
    ml_movies["ml_year"] = parsed.str[1]

    ml_movies["genres_ml"] = ml_movies["genres"].apply(
        ml_genres_to_canonical
    )

    ml = ml_movies.merge(links, on="movieId", how="left")
    ml = ml.dropna(subset=["tmdbId"])
    ml["tmdbId"] = ml["tmdbId"].astype(int)

    # Regroupement des movieId qui partagent un même tmdbId.
    n_shared_links = int(
        ml["tmdbId"].duplicated(keep=False).sum()
    )

    ml_agg = ml.groupby("tmdbId").agg(
        movielens_id=("movieId", "min"),
        movielens_ids=("movieId", list),
        ml_title=("ml_title", "first"),
        ml_year=("ml_year", "first"),
        genres_ml=(
            "genres_ml",
            lambda series: sorted({
                genre
                for genres in series
                for genre in genres
            })
        ),
    ).reset_index()

    # Jointure exacte par identifiant TMDB.
    movies = (
        tmdb.merge(
            ml_agg,
            left_on="tmdb_id",
            right_on="tmdbId",
            how="left"
        )
        .drop(columns="tmdbId")
    )

    # Ratings et nombre de notations par film.
    ratings = ratings.merge(
        links[["movieId", "tmdbId"]],
        on="movieId",
        how="left"
    )

    ratings = (
        ratings.rename(columns={"tmdbId": "tmdb_id"})
        .dropna(subset=["tmdb_id"])
    )

    ratings["tmdb_id"] = ratings["tmdb_id"].astype(int)

    counts = ratings.groupby("tmdb_id").size().rename("n_ratings")
    movies = movies.merge(counts, on="tmdb_id", how="left")

    movies["n_ratings"] = (
        movies["n_ratings"].fillna(0).astype(int)
    )
    movies["is_cold_start"] = movies["n_ratings"] == 0

    # Référentiel unique des genres et colonnes multi-hot.
    movies["genres"] = movies["genres_tmdb"].apply(
        lambda genres: [
            genre for genre in genres
            if genre in CANONICAL_GENRES
        ]
    )

    for genre in CANONICAL_GENRES:
        col = "genre_" + genre.lower().replace(" ", "_")
        movies[col] = movies["genres"].apply(
            lambda genres, g=genre: int(g in genres)
        )

    movies["release_year"] = movies["release_date"].dt.year

    # Rapport qualité et cohérence inter-sources.
    both = movies.dropna(subset=["genres_ml"])

    agree = both.apply(
        lambda row: (
            len(set(row["genres"]) & set(row["genres_ml"]))
            / max(
                len(set(row["genres"]) | set(row["genres_ml"])),
                1
            )
        ),
        axis=1
    )

    year_gap = (
        movies["release_year"] - movies["ml_year"]
    ).abs()

    report = {
        "n_movies": int(len(movies)),
        "n_cold_start": int(movies["is_cold_start"].sum()),
        "pct_missing_overview": round(
            100 * (1 - movies["has_overview"].mean()), 2
        ),
        "pct_missing_poster": round(
            100 * (1 - movies["has_poster"].mean()), 2
        ),
        "pct_missing_runtime": round(
            100 * (1 - movies["has_runtime"].mean()), 2
        ),
        "languages_top10": (
            movies["original_language"]
            .value_counts()
            .head(10)
            .to_dict()
        ),
        "genre_jaccard_ml_vs_tmdb_mean": (
            round(float(agree.mean()), 3)
            if len(agree) else None
        ),
        "year_mismatch_gt1": int((year_gap > 1).sum()),
        "duplicate_tmdb_ids": int(
            movies["tmdb_id"].duplicated().sum()
        ),
        "movielens_rows_sharing_a_tmdb_id": n_shared_links,
        "unknown_genres_tmdb": sorted({
            genre
            for genres in movies["genres_tmdb"]
            for genre in genres
        } - set(CANONICAL_GENRES)),
    }

    # Contrôles bloquants.
    assert report["duplicate_tmdb_ids"] == 0, (
        "Doublons de tmdb_id"
    )

    assert movies["original_language"].dropna().str.len().eq(2).all(), (
        "Langue non ISO 639-1"
    )

    # Export des données préparées.
    save_csv(movies, PROCESSED / "movies.csv")
    save_csv(ratings, PROCESSED / "ratings.csv")

    (PROCESSED / "quality_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    log.info(
        "Rapport qualité : %s",
        json.dumps(report, ensure_ascii=False)
    )

    log.info("Normalisation terminée avec succès.")

if __name__ == "__main__":
    main()