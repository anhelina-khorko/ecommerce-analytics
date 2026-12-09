import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from db import PROJECT_ROOT, connect

OUTPUT = PROJECT_ROOT / "docs" / "labeled_reviews_sample.csv"

SAMPLE_PER_SCORE = {1: 45, 2: 20, 3: 25, 4: 25, 5: 35}

QUERY = """
    with reviews as (
        select distinct on (review_id) review_id, review_score, review_text
        from staging.stg_order_reviews
        where review_text is not null
        order by review_id
    ),
    ranked as (
        select *, row_number() over (partition by review_score order by md5(review_id || 'labeling-sample')) as rn
        from reviews
    )
    select review_id, review_score, review_text, rn
    from ranked
"""


def main():
    if OUTPUT.exists():
        raise SystemExit(f"{OUTPUT} already exists; delete it first to draw a new sample.")
    with connect() as conn:
        df = pd.DataFrame(conn.execute(QUERY).fetchall(), columns=["review_id", "review_score", "review_text", "rn"])
    sample = pd.concat(
        df[(df.review_score == score) & (df.rn <= n)] for score, n in SAMPLE_PER_SCORE.items()
    ).drop(columns="rn")
    sample = sample.sample(frac=1, random_state=42).reset_index(drop=True)
    sample["true_topic"] = ""
    sample["true_sentiment"] = ""
    OUTPUT.parent.mkdir(exist_ok=True)
    sample.to_csv(OUTPUT, index=False, encoding="utf-8")
    print(f"Wrote {len(sample)} reviews to {OUTPUT}")


if __name__ == "__main__":
    main()
