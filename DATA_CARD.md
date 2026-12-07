
# DATA CARD — Movie Recommendation System

## 1. Project Overview

This project develops a multimodal movie recommendation system using MovieLens and TMDB datasets.

The objective is to combine different data modalities to represent movies and improve recommendation quality.

## 2. Data Sources

### MovieLens
- Source: https://grouplens.org/datasets/movielens/
- Contains movie ratings, user IDs, movie IDs and timestamps.
- Used for collaborative filtering and recommendation evaluation.

### TMDB
- Source: https://www.themoviedb.org/
- Contains movie posters, descriptions, genres and metadata.
- Used to enrich movie representations with visual and textual information.

## 3. Data Modalities

| Modality | Data | Purpose |
|---|---|---|
| Text | Overview, tagline, keywords | Semantic representation |
| Images | Movie posters | Visual representation |
| Structured | Genres, runtime, year, popularity | Metadata representation |
| Ratings | User ratings and timestamps | User preferences |

## 4. Dataset Statistics

Current local dataset:
- MovieLens ratings: 100,823 records.
- TMDB movie catalogue: 20 movies.
- Movie metadata: 46 columns.
- Ratings data: 5 columns.
- Poster images: collected for the TMDB sample.

These statistics describe the current local dataset and may change after data collection.

## 5. Data Processing

The pipeline includes:
1. Download MovieLens data.
2. Collect movie metadata from TMDB.
3. Normalize and merge movie information.
4. Generate processed CSV files.
5. Validate data quality.
6. Generate JSON and HTML quality reports.

## 6. Data Quality

The validation pipeline checks:
- Schema and required columns.
- Data types and missing values.
- Duplicate records.
- Rating value ranges.
- Numerical outliers.
- Consistency between text, image and structured metadata.
- References between ratings and the movie catalogue.
- Potential data leakage.

Latest local validation:
- 13 checks passed.
- 0 checks failed.

## 7. Limitations and Biases

- The current TMDB catalogue contains only 20 movies.
- The movie catalogue is therefore a sample, not the complete MovieLens catalogue.
- Ratings coverage is limited by the collected TMDB sample.
- User ratings may reflect popularity and personal preferences.
- Poster availability and metadata completeness may vary.
- The current dataset is not sufficient to claim that a multimodal model has been trained or validated at production scale.

## 8. Privacy and Ethics

- User IDs are used as dataset identifiers.
- No real names or direct personal contact information are required.
- Recommendations should avoid reinforcing popularity bias.
- Dataset sources and their usage conditions must be respected.

## 9. Reproducibility

The project uses:
- Python
- Pandas
- DVC
- Pytest
- GitHub Actions
- YAML configuration

The pipeline and validation reports support reproducibility and traceability.

## 10. Intended Use

The dataset is intended for academic research and experimentation on multimodal movie recommendation, data quality, and data fusion.
