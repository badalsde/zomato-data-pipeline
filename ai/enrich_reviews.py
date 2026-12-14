# Run code - uv run python enrich_reviews.py
import os
import json
from dotenv import load_dotenv
from google import genai
from databricks import sql


load_dotenv()

# Gemini API
api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("GEMINI_API_KEY not found in environment")

client = genai.Client(api_key=api_key)


# response = client.models.generate_content(
#     model="gemini-2.5-flash",
#     contents="Explain what a Zomato data pipeline does in 3 sentences."
# )
# print(response.text)

# Configuration
MODEL = "gemini-2.5-flash"
SAMPLE_N = 10  # Number of reviews to process in one batch
TOPICS = ["food quality", "delivery", "pricing", "service", "packaging", "other"]

SYSTEM_PROMPT = f"""
You classify customer reviews for a food delivery app.

Analyze the review and return valid JSON.

Rules:

1. sentiment_label must be exactly one of:
   positive, negative, neutral, mixed, other.

2. sentiment_score must be between -1.0 and 1.0.
   -1.0 = very negative
    0.0 = neutral
    1.0 = very positive

3. topic must be exactly one of:
   {TOPICS}

4. key_issue must be a short phrase of 6 words or less.
   If there is no identifiable issue, return null.

5. Do not invent information.
6. Return JSON only.

Required JSON structure:
{{
    "sentiment_label": "positive",
    "sentiment_score": 0.8,
    "topic": "food quality",
    "key_issue": null
}}
"""


# def get_connection():
#     return sql.connect(
#         server_hostname=os.getenv("DATABRICKS_HOST"),
#         http_path=os.getenv("DATABRICKS_HTTP_PATH"),
#         access_token=os.getenv("DATABRICKS_TOKEN")
#     )
def get_connection():

    required_vars = [
        "DATABRICKS_HOST",
        "DATABRICKS_HTTP_PATH",
        "DATABRICKS_TOKEN"
    ]

    missing = [
        var for var in required_vars
        if not os.getenv(var)
    ]

    if missing:
        raise ValueError(
            f"Missing Databricks variables: {missing}"
        )

    return sql.connect(
        server_hostname=os.getenv("DATABRICKS_HOST"),
        http_path=os.getenv("DATABRICKS_HTTP_PATH"),
        access_token=os.getenv("DATABRICKS_TOKEN")
    )


def create_output_table(cursor):
    cursor.execute("""
        CREATE SCHEMA IF NOT EXISTS zomato.ai
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS zomato.ai.review_enriched (
            review_id STRING,
            sentiment_label STRING,
            sentiment_score DOUBLE,
            topic STRING,
            key_issue STRING,
            model STRING,
            enriched_at TIMESTAMP
        )
        USING DELTA
    """)

 
def get_reviews_to_enrich(cursor):
    cursor.execute("""
        SELECT
            r.review_id,
            r.comment
        FROM zomato.raw.reviews AS r
        WHERE NOT EXISTS (
            SELECT 1
            FROM zomato.ai.review_enriched AS e
            WHERE e.review_id = r.review_id
        )
        AND r.comment IS NOT NULL
        AND TRIM(r.comment) != ''
        LIMIT ?
    """, (SAMPLE_N,))

    return cursor.fetchall()


# def classify_review(comment):
#     response = client.models.generate_content(
#         model=MODEL,
#         contents=f"""{SYSTEM_PROMPT}\n\nReview: {comment}""",
#         config={"temperature": 0,"response_mime_type": "application/json" }
#     )

#     return json.loads(response.text)

def classify_review(comment):

    response = client.models.generate_content(
        model=MODEL,
        contents=f"{SYSTEM_PROMPT}\n\nReview: {comment}",
        config={
            "temperature": 0,
            "response_mime_type": "application/json"
        }
    )

    labels = json.loads(response.text)

    # Validate sentiment
    valid_sentiments = {
        "positive", "negative", "neutral", "mixed", "other"
    }

    if labels["sentiment_label"] not in valid_sentiments:
        raise ValueError("Invalid sentiment label")

    # Validate score
    score = float(labels["sentiment_score"])

    if not -1.0 <= score <= 1.0:
        raise ValueError("Sentiment score must be between -1 and 1")

    # Validate topic
    if labels["topic"] not in TOPICS:
        raise ValueError("Invalid topic")

    # Validate key issue
    key_issue = labels["key_issue"]

    if key_issue is not None and len(key_issue.split()) > 6:
        raise ValueError("Key issue exceeds 6 words")

    labels["sentiment_score"] = score

    return labels


def save_results(cursor, results):
    """Insert enriched review rows into Databricks in one batch."""

    if not results:
        print("No enriched reviews to save.")
        return

    print(f"Saving {len(results)} enriched reviews to Databricks...")

    cursor.executemany(
        """
        INSERT INTO ZOMATO.AI.REVIEW_ENRICHED
            (
                REVIEW_ID,
                SENTIMENT_LABEL,
                SENTIMENT_SCORE,
                TOPIC,
                KEY_ISSUE,
                MODEL
            )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        results,
    )

    print("Enriched reviews saved successfully.")
    

def main():
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        create_output_table(cursor)

        reviews = get_reviews_to_enrich(cursor)

        if not reviews:
            print("No new reviews to enrich.")
            return

        print(f"Enriching {len(reviews)} reviews...")

        results = []

        for review_id, comment in reviews:
            print(f"Classifying review {review_id}...")

            try:
                labels = classify_review(comment)

                results.append((
                    review_id,
                    labels["sentiment_label"],
                    labels["sentiment_score"],
                    labels["topic"],
                    labels["key_issue"],
                    MODEL
                ))

                print(f"Successfully classified review {review_id}")

            except Exception as e:
                print(
                    f"Error classifying review {review_id}: {e}"
                )

        if results:
            save_results(cursor, results)
            conn.commit()

            print(
                f"Successfully saved {len(results)} enriched "
                "reviews to Databricks."
            )
        else:
            print("No reviews were successfully classified.")

    except Exception as e:
        if conn:
            conn.rollback()

        print(f"Pipeline execution failed: {e}")
        raise

    finally:
        if cursor:
            cursor.close()

        if conn:
            conn.close()


if __name__ == "__main__":
    main()