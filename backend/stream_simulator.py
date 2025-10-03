import random
import time
from datetime import datetime
import json

# Simulated data sources
COMPANIES = ["Apple", "Tesla", "Amazon", "Google", "Microsoft", "Meta"]
SOURCES = ["Twitter", "Reddit", "News", "Bloomberg"]

POSITIVE_TEMPLATES = [
    "{company} just announced amazing quarterly results!",
    "I love my new {company} product, best purchase ever",
    "{company} stock looking strong today, great fundamentals",
    "Impressed by {company}'s innovation and leadership"
]

NEGATIVE_TEMPLATES = [
    "{company} customer service is terrible, very disappointed",
    "Thinking of selling my {company} shares, not looking good",
    "{company} product quality has declined significantly",
    "Bad news for {company} investors today"
]

NEUTRAL_TEMPLATES = [
    "{company} releases new update today",
    "Analysts discussing {company} market position",
    "{company} CEO speaks at conference",
    "New report published about {company} industry"
]

def generate_sentiment_data():
    """Generate simulated market sentiment data"""
    while True:
        company = random.choice(COMPANIES)
        source = random.choice(SOURCES)
        
        # 40% positive, 30% negative, 30% neutral
        sentiment_type = random.choices(
            ["positive", "negative", "neutral"],
            weights=[0.4, 0.3, 0.3]
        )[0]
        
        if sentiment_type == "positive":
            text = random.choice(POSITIVE_TEMPLATES).format(company=company)
            sentiment_score = random.uniform(0.5, 1.0)
        elif sentiment_type == "negative":
            text = random.choice(NEGATIVE_TEMPLATES).format(company=company)
            sentiment_score = random.uniform(-1.0, -0.5)
        else:
            text = random.choice(NEUTRAL_TEMPLATES).format(company=company)
            sentiment_score = random.uniform(-0.2, 0.2)
        
        data = {
            "id": random.randint(100000, 999999),
            "text": text,
            "company": company,
            "source": source,
            "sentiment": sentiment_type,
            "sentiment_score": round(sentiment_score, 2),
            "timestamp": datetime.utcnow().isoformat(),
            "engagement": random.randint(10, 10000)
        }
        
        yield data
        time.sleep(random.uniform(0.5, 2))  # Random delay between posts
