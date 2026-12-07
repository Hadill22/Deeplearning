from pathlib import Path
import pandas as pd

root = Path(__file__).resolve().parents[1]
source = root / "data" / "processed"
target = root / "tests" / "fixtures" / "processed"
target.mkdir(parents=True, exist_ok=True)

movies = pd.read_csv(source / "movies.csv")
ratings = pd.read_csv(source / "ratings.csv")

sample_movies = movies.head(2)
ids = sample_movies["tmdb_id"].dropna().unique()

sample_ratings = ratings[ratings["tmdb_id"].isin(ids)].head(10)

sample_movies.to_csv(target / "movies.csv", index=False)
sample_ratings.to_csv(target / "ratings.csv", index=False)

print("Dataset CI créé.")
print("Movies:", len(sample_movies))
print("Ratings:", len(sample_ratings))