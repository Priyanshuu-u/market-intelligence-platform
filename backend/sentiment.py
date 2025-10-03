from textblob import TextBlob
from transformers import pipeline
import spacy

# Load models once (not per request - important for performance)
print("Loading sentiment model...")
sentiment_model = pipeline(
    "sentiment-analysis",
    model="distilbert-base-uncased-finetuned-sst-2-english"
)

print("Loading NLP model for entity extraction...")
nlp = spacy.load("en_core_web_sm")

def analyze_sentiment_simple(text: str) -> dict:
    """
    Simple sentiment analysis using TextBlob
    Returns score from -1 (negative) to 1 (positive)
    """
    blob = TextBlob(text)
    score = blob.sentiment.polarity
    
    if score > 0.1:
        label = "positive"
    elif score < -0.1:
        label = "negative"
    else:
        label = "neutral"
    
    return {
        "score": score,
        "label": label,
        "subjectivity": blob.sentiment.subjectivity
    }

def analyze_sentiment_advanced(text: str) -> dict:
    """
    Advanced sentiment using Hugging Face transformer model (BERT-based)
    This is what companies use in production
    """
    try:
        # Truncate text if too long (model has 512 token limit)
        text = text[:500]
        
        result = sentiment_model(text)[0]
        
        # Convert to our format
        label = result['label'].lower()  # POSITIVE or NEGATIVE
        confidence = result['score']
        
        # Convert to -1 to 1 scale
        if label == 'positive':
            score = confidence
        else:
            score = -confidence
            label = 'negative'
        
        return {
            "score": score,
            "label": label,
            "confidence": confidence
        }
    except Exception as e:
        print(f"Advanced sentiment failed, falling back to simple: {e}")
        return analyze_sentiment_simple(text)

def extract_entities(text: str) -> dict:
    """
    Extract named entities (companies, products, people, etc.)
    This is useful for market intelligence!
    """
    doc = nlp(text)
    
    entities = {
        "organizations": [],
        "people": [],
        "products": [],
        "locations": [],
        "other": []
    }
    
    for ent in doc.ents:
        if ent.label_ == "ORG":
            entities["organizations"].append(ent.text)
        elif ent.label_ == "PERSON":
            entities["people"].append(ent.text)
        elif ent.label_ == "PRODUCT":
            entities["products"].append(ent.text)
        elif ent.label_ == "GPE" or ent.label_ == "LOC":
            entities["locations"].append(ent.text)
        else:
            entities["other"].append(ent.text)
    
    # Remove duplicates
    for key in entities:
        entities[key] = list(set(entities[key]))
    
    return entities

def get_key_phrases(text: str, top_n: int = 5) -> list:
    """
    Extract key phrases using spaCy
    Useful for finding trending topics
    """
    doc = nlp(text.lower())
    
    # Extract noun chunks (common phrases)
    phrases = [chunk.text for chunk in doc.noun_chunks]
    
    # Count frequency
    from collections import Counter
    phrase_counts = Counter(phrases)
    
    return [phrase for phrase, count in phrase_counts.most_common(top_n)]