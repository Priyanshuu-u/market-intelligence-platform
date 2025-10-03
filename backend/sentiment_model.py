from transformers import pipeline
import torch

class SentimentAnalyzer:
    def __init__(self):
        """Initialize sentiment analysis model"""
        print("🤖 Loading sentiment analysis model...")
        
        # Use a more advanced model for financial/news sentiment
        # Options:
        # - "distilbert-base-uncased-finetuned-sst-2-english" (general, fast)
        # - "ProsusAI/finbert" (financial news, slower but better for market data)
        # - "cardiffnlp/twitter-roberta-base-sentiment-latest" (social media)
        
        device = 0 if torch.cuda.is_available() else -1
        
        self.classifier = pipeline(
            "sentiment-analysis",
            model="distilbert-base-uncased-finetuned-sst-2-english",
            device=device
        )
        
        print("✅ Model loaded successfully!")
    
    def analyze(self, text):
        """
        Analyze sentiment of text
        Returns: dict with 'label' and 'score'
        """
        try:
            # Truncate text to model's max length
            text = text[:512]
            
            result = self.classifier(text)[0]
            
            # Normalize output
            label = result['label'].lower()
            score = result['score']
            
            # Convert to positive/negative/neutral
            if label == 'positive':
                sentiment_score = score
            elif label == 'negative':
                sentiment_score = -score
            else:
                sentiment_score = 0.0
            
            # Classify as neutral if confidence is low
            if score < 0.6:
                label = 'neutral'
                sentiment_score = 0.0
            
            return {
                'label': label,
                'score': sentiment_score,
                'confidence': score
            }
        
        except Exception as e:
            print(f"Error analyzing sentiment: {e}")
            return {
                'label': 'neutral',
                'score': 0.0,
                'confidence': 0.0
            }
    
    def batch_analyze(self, texts):
        """Analyze multiple texts at once (faster)"""
        try:
            texts = [t[:512] for t in texts]
            results = self.classifier(texts)
            
            processed = []
            for result in results:
                label = result['label'].lower()
                score = result['score']
                
                if label == 'positive':
                    sentiment_score = score
                elif label == 'negative':
                    sentiment_score = -score
                else:
                    sentiment_score = 0.0
                
                if score < 0.6:
                    label = 'neutral'
                    sentiment_score = 0.0
                
                processed.append({
                    'label': label,
                    'score': sentiment_score,
                    'confidence': score
                })
            
            return processed
        
        except Exception as e:
            print(f"Error in batch analysis: {e}")
            return [{'label': 'neutral', 'score': 0.0, 'confidence': 0.0}] * len(texts)

# Global model instance
sentiment_analyzer = None

def get_sentiment_analyzer():
    """Get or create sentiment analyzer instance"""
    global sentiment_analyzer
    if sentiment_analyzer is None:
        sentiment_analyzer = SentimentAnalyzer()
    return sentiment_analyzer