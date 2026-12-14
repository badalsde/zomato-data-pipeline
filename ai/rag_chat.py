
import os
import numpy as np
import pandas as pd
import streamlit as st

from google import genai
from databricks import sql
from dotenv import load_dotenv


# --------------------------------------------------
# 1. CONFIGURATION
# --------------------------------------------------

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY not found in environment")

client = genai.Client(api_key=GEMINI_API_KEY)

CHAT_MODEL = "gemini-2.5-flash"
EMBEDDING_MODEL = "gemini-embedding-001"

NEW_REVIEW = 50
TOP_K = 5
EMBEDDING_DIMENSIONS = 768

CACHE_FILE = "review_embeddings.parquet"


# --------------------------------------------------
# 2. DATABRICKS CONNECTION
# --------------------------------------------------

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
            f"Missing Databricks environment variables: {missing}"
        )

    return sql.connect(
        server_hostname=os.getenv("DATABRICKS_HOST"),
        http_path=os.getenv("DATABRICKS_HTTP_PATH"),
        access_token=os.getenv("DATABRICKS_TOKEN")
    )


# --------------------------------------------------
# 3. READ REVIEWS FROM DATABRICKS
# --------------------------------------------------

def read_reviews_from_databricks():

    conn = get_connection()
    cursor = conn.cursor()

    try:

        query = f"""
            SELECT
                review_id,
                city,
                rating,
                comment
            FROM zomato.staging.stg_reviews
            WHERE comment IS NOT NULL
              AND TRIM(comment) != ''
            ORDER BY review_id
            LIMIT {int(NEW_REVIEW)}
        """

        cursor.execute(query)

        rows = cursor.fetchall()

        columns = [
            desc[0].lower()
            for desc in cursor.description
        ]

        df = pd.DataFrame(rows, columns=columns)

        return df

    finally:
        cursor.close()
        conn.close()


# --------------------------------------------------
# 4. GENERATE GEMINI EMBEDDINGS
# --------------------------------------------------

def embed(texts):

    if not texts:
        return []

    response = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=texts,
        config={
            "output_dimensionality": EMBEDDING_DIMENSIONS
        }
    )

    return [
        item.values
        for item in response.embeddings
    ]


# --------------------------------------------------
# 5. LOAD REVIEWS AND CACHE EMBEDDINGS
# --------------------------------------------------

@st.cache_data(show_spinner=False)
def load_reviews():

    if os.path.exists(CACHE_FILE):

        df = pd.read_parquet(CACHE_FILE)

        return df

    df = read_reviews_from_databricks()

    if df.empty:
        return df

    df = df.dropna(subset=["comment"]).copy()

    df["comment"] = df["comment"].astype(str)

    df = df[df["comment"].str.strip() != ""].copy()

    if df.empty:
        return df

    comments = df["comment"].tolist()

    # Generate embeddings in manageable chunks
    all_embeddings = []

    chunk_size = 20

    for start in range(0, len(comments), chunk_size):

        chunk = comments[start:start + chunk_size]

        embeddings = embed(chunk)

        all_embeddings.extend(embeddings)

    df["embedding"] = all_embeddings

    df.to_parquet(
        CACHE_FILE,
        index=False
    )

    return df


# --------------------------------------------------
# 6. COSINE SIMILARITY
# --------------------------------------------------

def cosine_similarity(vect_a, vect_b):

    vect_a = np.array(vect_a, dtype=float)
    vect_b = np.array(vect_b, dtype=float)

    denominator = (
        np.linalg.norm(vect_a) *
        np.linalg.norm(vect_b)
    )

    if denominator == 0:
        return 0.0

    return np.dot(vect_a, vect_b) / denominator


# --------------------------------------------------
# 7. FIND SIMILAR REVIEWS
# --------------------------------------------------

def find_similar_reviews(question, df):

    question_vector = embed([question])[0]

    scores = []

    for review_vector in df["embedding"]:

        score = cosine_similarity(
            question_vector,
            review_vector
        )

        scores.append(score)

    result_df = df.copy()

    result_df["score"] = scores

    return result_df.nlargest(
        TOP_K,
        "score"
    )


# --------------------------------------------------
# 8. GENERATE ANSWER USING GEMINI
# --------------------------------------------------

def ask_llm(question, top_reviews):

    context = ""

    for _, row in top_reviews.iterrows():

        context += f"""
        City: {row['city']}
        Rating: {row['rating']} stars
        Review: {row['comment']}
        ---
        """

    prompt = f"""
    You are a helpful assistant for analyzing Zomato
    customer reviews.

    Answer the user's question using ONLY the reviews
    provided below.

    Instructions:
    1. Be concise and accurate.
    2. Do not invent information.
    3. If the reviews do not contain enough information,
       clearly say so.
    4. Identify common patterns when multiple reviews
       support them.

    CUSTOMER REVIEWS:

    {context}

    USER QUESTION:

    {question}
    """

    response = client.models.generate_content(
        model=CHAT_MODEL,
        contents=prompt,
        config={
            "temperature": 0.2
        }
    )

    return response.text


# --------------------------------------------------
# 9. STREAMLIT APPLICATION
# --------------------------------------------------

st.set_page_config(
    page_title="Zomato Review RAG",
    page_icon="🍽️",
    layout="wide"
)

st.title("🍽️ Chat with your Zomato Reviews")

st.caption(
    f"Searching up to {NEW_REVIEW} reviews | "
    f"Using {CHAT_MODEL}"
)


# Load reviews
try:

    with st.spinner("Loading reviews and embeddings..."):

        review_df = load_reviews()

    if review_df.empty:

        st.warning("No reviews found in Databricks.")

        st.stop()

    st.success(
        f"Successfully loaded {len(review_df)} reviews."
    )

except Exception as e:

    st.error(f"Error loading reviews: {e}")

    st.stop()


# User question
question = st.text_input(
    "Ask a question about your reviews:",
    placeholder="e.g. What are the most common complaints about delivery?"
)


# Process question
if question:

    try:

        with st.spinner("Searching relevant reviews..."):

            top_reviews = find_similar_reviews(
                question,
                review_df
            )

        with st.spinner("Generating answer..."):

            answer = ask_llm(
                question,
                top_reviews
            )

        st.subheader("Answer")

        st.write(answer)

        st.subheader("Relevant reviews")

        with st.expander("View reviews used to generate this answer"):

            st.dataframe(
                top_reviews[
                    ["city", "rating", "comment", "score"]
                ],
                hide_index=True
            )

    except Exception as e:

        st.error(f"Error processing your question: {e}")
