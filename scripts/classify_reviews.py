import argparse
import sys
import time
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

sys.path.insert(0, str(Path(__file__).resolve().parent))

from db import connect

TOPIC_MODEL = "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli"
SENTIMENT_MODEL = "cardiffnlp/twitter-xlm-roberta-base-sentiment"

HYPOTHESIS_TEMPLATE = "This customer review is about {}."

TOPICS = {
    "Delivery": "the delivery time, shipping or an order that has not arrived",
    "Damaged or wrong item": "a damaged, broken, wrong or missing item",
    "Product quality": "the quality or features of the product",
    "Customer service": "the seller's customer service, communication, returns or refunds",
    "Price / value": "the price or value for money",
}

OTHER_TOPIC = "Other"
OTHER_THRESHOLD = 0.5

SENTIMENT_NAMES = {"negative": "Negative", "neutral": "Neutral", "positive": "Positive"}


class TopicClassifier:
    def __init__(self, model_name=TOPIC_MODEL):
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name, dtype=torch.float32).eval()
        label2id = {k.lower(): v for k, v in self.model.config.label2id.items()}
        self.entailment_id = label2id["entailment"]
        self.contradiction_id = label2id["contradiction"]
        self.names = list(TOPICS)
        self.hypotheses = [HYPOTHESIS_TEMPLATE.format(d) for d in TOPICS.values()]

    @torch.inference_mode()
    def scores(self, texts):
        premises = [t for t in texts for _ in self.hypotheses]
        hypotheses = self.hypotheses * len(texts)
        encoded = self.tokenizer(
            premises,
            hypotheses,
            truncation="only_first",
            max_length=256,
            padding=True,
            return_tensors="pt",
        )
        logits = self.model(**encoded).logits
        pair = torch.stack([logits[:, self.contradiction_id], logits[:, self.entailment_id]], dim=-1)
        entailment = torch.softmax(pair, dim=-1)[:, 1]
        return entailment.view(len(texts), len(self.hypotheses))

    def predict(self, texts):
        results = []
        for row in self.scores(texts):
            best = int(row.argmax())
            score = float(row[best])
            topic = self.names[best] if score >= OTHER_THRESHOLD else OTHER_TOPIC
            results.append((topic, score))
        return results


class SentimentClassifier:
    def __init__(self, model_name=SENTIMENT_MODEL):
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name, dtype=torch.float32).eval()
        id2label = self.model.config.id2label
        fallback = ["negative", "neutral", "positive"]
        self.labels = [
            SENTIMENT_NAMES.get(str(id2label[i]).lower(), SENTIMENT_NAMES[fallback[i]])
            for i in range(len(id2label))
        ]

    @torch.inference_mode()
    def predict(self, texts):
        encoded = self.tokenizer(texts, truncation=True, max_length=256, padding=True, return_tensors="pt")
        probs = torch.softmax(self.model(**encoded).logits, dim=-1)
        best = probs.argmax(dim=-1)
        return [(self.labels[int(i)], float(probs[n, i])) for n, i in enumerate(best)]


def load_reviews(conn, limit, rebuild, shard, shards):
    query = """
        select distinct on (r.review_id) r.review_id, r.review_text
        from staging.stg_order_reviews r
        where r.review_text is not null
    """
    if not rebuild:
        query += " and not exists (select 1 from ai.review_classification c where c.review_id = r.review_id)"
    query += " order by r.review_id"
    if limit:
        query += f" limit {int(limit)}"
    rows = conn.execute(query).fetchall()
    return [row for n, row in enumerate(rows) if n % shards == shard]


def save(conn, rows):
    with conn.cursor() as cur:
        cur.executemany(
            """
            insert into ai.review_classification
                (review_id, review_text, topic, topic_score, sentiment, sentiment_score, topic_model, sentiment_model)
            values (%s, %s, %s, %s, %s, %s, %s, %s)
            on conflict (review_id) do update set
                review_text = excluded.review_text,
                topic = excluded.topic,
                topic_score = excluded.topic_score,
                sentiment = excluded.sentiment,
                sentiment_score = excluded.sentiment_score,
                topic_model = excluded.topic_model,
                sentiment_model = excluded.sentiment_model,
                classified_at = now()
            """,
            rows,
        )
    conn.commit()


def main():
    parser = argparse.ArgumentParser(description="Classify review texts by topic and sentiment and store the results.")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--threads", type=int, default=max(1, torch.get_num_threads()))
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--shard", type=int, default=0, help="Index of this worker when running several in parallel")
    parser.add_argument("--shards", type=int, default=1, help="Total number of parallel workers")
    args = parser.parse_args()

    torch.set_num_threads(args.threads)
    topic_classifier = TopicClassifier()
    sentiment_classifier = SentimentClassifier()

    with connect() as conn:
        conn.execute("create schema if not exists ai")
        reviews = load_reviews(conn, args.limit, args.rebuild, args.shard, args.shards)
        reviews.sort(key=lambda r: len(r[1]))
        total = len(reviews)
        print(f"Reviews to classify: {total:,}", flush=True)
        started = time.perf_counter()
        for start in range(0, total, args.batch_size):
            batch = reviews[start:start + args.batch_size]
            texts = [text for _, text in batch]
            topics = topic_classifier.predict(texts)
            sentiments = sentiment_classifier.predict(texts)
            save(
                conn,
                [
                    (review_id, text, topic, round(topic_score, 4), sentiment, round(sentiment_score, 4),
                     TOPIC_MODEL, SENTIMENT_MODEL)
                    for (review_id, text), (topic, topic_score), (sentiment, sentiment_score)
                    in zip(batch, topics, sentiments)
                ],
            )
            done = start + len(batch)
            if done % (args.batch_size * 50) < args.batch_size or done == total:
                elapsed = time.perf_counter() - started
                print(f"{done:>7,}/{total:,}  {done / elapsed:6.1f} reviews/s  {elapsed / 60:6.1f} min", flush=True)


if __name__ == "__main__":
    main()
