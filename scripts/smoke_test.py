"""Smoke test for the NYC Airbnb clustering pipeline.

Re-runs the core clustering steps from notebooks/notebooks_03_clustering.ipynb
against data/airbnb_cleaned.csv and asserts the pipeline still produces a
sane K=4 clustering solution. Used by CI to catch broken data/paths/deps
without needing to execute the full notebook.
"""

import sys
from pathlib import Path

import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import LabelEncoder, StandardScaler

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = REPO_ROOT / "data" / "airbnb_cleaned.csv"
CLUSTERED_DATA_PATH = REPO_ROOT / "data" / "airbnb_with_clusters.csv"

FEATURES = [
    "log_price",
    "minimum_nights",
    "number_of_reviews",
    "reviews_per_month",
    "availability_365",
    "calculated_host_listings_count",
    "neighbourhood_group",
    "room_type",
]


def main() -> None:
    print(f"Loading dataset from {DATA_PATH} ...")
    assert DATA_PATH.exists(), f"Missing dataset: {DATA_PATH}"
    df = pd.read_csv(DATA_PATH)
    assert len(df) > 0, "Dataset is empty"
    for col in FEATURES:
        assert col in df.columns, f"Expected column '{col}' missing from dataset"

    df_cluster = df[FEATURES].copy()
    le = LabelEncoder()
    df_cluster["neighbourhood_group"] = le.fit_transform(df_cluster["neighbourhood_group"])
    df_cluster["room_type"] = le.fit_transform(df_cluster["room_type"])

    scaler = StandardScaler()
    df_scaled = scaler.fit_transform(df_cluster)

    k = 4
    kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
    labels = kmeans.fit_predict(df_scaled)
    score = silhouette_score(df_scaled, labels)

    print(f"Refit on {len(df)} rows, K={k} silhouette: {score:.6f}")
    assert len(set(labels)) == k, "Expected exactly K clusters to be produced"
    assert 0.0 < score < 1.0, "Silhouette score out of expected range"
    # The notebook reports ~0.262 for K=4; allow a generous tolerance since
    # KMeans initialisation can shift the score slightly across sklearn versions.
    assert score > 0.15, f"Silhouette score {score:.4f} is lower than expected (>0.15)"

    assert CLUSTERED_DATA_PATH.exists(), "Missing published cluster labels"
    clustered = pd.read_csv(CLUSTERED_DATA_PATH)
    assert "cluster" in clustered.columns, "Precomputed cluster file missing 'cluster' column"
    assert clustered["cluster"].nunique() == k, "Precomputed cluster file has unexpected cluster count"

    pd.testing.assert_frame_equal(
        df[FEATURES], clustered[FEATURES], check_dtype=False, check_exact=False
    )
    saved = clustered["cluster"]
    assert saved.notna().all(), "Missing label in saved results"
    agreement = adjusted_rand_score(saved, labels)
    print(f"Saved versus refitted partition, adjusted Rand index: {agreement:.6f}")
    saved_score = score if agreement == 1.0 else silhouette_score(df_scaled, saved)
    print(f"Saved K={k} silhouette: {saved_score:.6f}")
    assert abs(saved_score - 0.262) <= 0.001, "Check the published silhouette"

    print("Smoke test passed.")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as exc:
        print(f"Smoke test FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
