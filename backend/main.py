from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import httpx
from transformers import pipeline
from collections import Counter, defaultdict
import re
import asyncio
from typing import List
import json
from datetime import datetime, timedelta
import csv
from io import StringIO

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Load sentiment model
print("Loading sentiment analysis model...")
sentiment_analyzer = pipeline("sentiment-analysis", model="distilbert-base-uncased-finetuned-sst-2-english")
print("Model loaded successfully!")

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        print(f"Client connected. Total connections: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
        print(f"Client disconnected. Total connections: {len(self.active_connections)}")

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except:
                pass

manager = ConnectionManager()

# --- DATA STORAGE (In-memory for now, would use DB in production) ---
processed_story_ids = set()
all_stories = []  # Store all stories for historical analysis
alerts = []  # Store generated alerts
sentiment_history = []  # Store sentiment over time

# --- FEATURE B: ANOMALY DETECTION ---
class AnomalyDetector:
    def __init__(self):
        self.baseline_sentiment = 0.0
        self.sentiment_history = []
        self.alert_threshold = 0.3  # 30% deviation triggers alert
    
    def update_baseline(self, current_sentiment):
        """Update running average of sentiment"""
        self.sentiment_history.append(current_sentiment)
        if len(self.sentiment_history) > 20:
            self.sentiment_history.pop(0)
        self.baseline_sentiment = sum(self.sentiment_history) / len(self.sentiment_history)
    
    def detect_anomaly(self, current_sentiment):
        """Check if current sentiment is anomalous"""
        if len(self.sentiment_history) < 5:
            return None  # Need baseline first
        
        deviation = abs(current_sentiment - self.baseline_sentiment)
        
        if deviation > self.alert_threshold:
            severity = "high" if deviation > 0.5 else "medium"
            direction = "spike" if current_sentiment > self.baseline_sentiment else "drop"
            
            alert = {
                "id": len(alerts) + 1,
                "type": "sentiment_anomaly",
                "severity": severity,
                "message": f"Sentiment {direction} detected! Current: {current_sentiment:.2f}, Baseline: {self.baseline_sentiment:.2f}",
                "deviation": deviation,
                "timestamp": datetime.utcnow().isoformat(),
                "is_read": False
            }
            
            alerts.append(alert)
            return alert
        
        return None

anomaly_detector = AnomalyDetector()

def analyze_sentiment(text):
    """Analyze sentiment of text"""
    try:
        result = sentiment_analyzer(text[:512])[0]
        label = result['label'].lower()
        score = result['score'] if label == 'positive' else -result['score']
        return {
            "label": label,
            "score": score,
            "confidence": result['score']
        }
    except Exception as e:
        print(f"Sentiment analysis error: {e}")
        return {"label": "neutral", "score": 0.0, "confidence": 0.0}

def extract_keywords(stories, top_n=20):
    """Extract top keywords from story titles"""
    text = " ".join([story['title'] for story in stories])
    words = re.findall(r'\b[a-z]{4,}\b', text.lower())
    
    stop_words = {'that', 'this', 'with', 'from', 'have', 'more', 'what', 'about', 'your', 'been', 'were', 'their', 'there', 'when', 'make', 'just'}
    words = [w for w in words if w not in stop_words]
    
    word_counts = Counter(words)
    return [{"word": word, "count": count} for word, count in word_counts.most_common(top_n)]

async def fetch_stories(limit=50):
    """Fetch latest stories from Hacker News"""
    timeout = httpx.Timeout(30.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            response = await client.get("https://hacker-news.firebaseio.com/v0/topstories.json")
            story_ids = response.json()[:limit]
            
            stories = []
            for story_id in story_ids:
                if story_id in processed_story_ids:
                    continue
                    
                try:
                    story_response = await client.get(f"https://hacker-news.firebaseio.com/v0/item/{story_id}.json")
                    story = story_response.json()
                    
                    if story and story.get('title'):
                        sentiment = analyze_sentiment(story['title'])
                        
                        story_data = {
                            'id': story['id'],
                            'title': story['title'],
                            'url': story.get('url', f"https://news.ycombinator.com/item?id={story['id']}"),
                            'score': story.get('score', 0),
                            'author': story.get('by', 'unknown'),
                            'time': story.get('time', 0),
                            'comments': story.get('descendants', 0),
                            'sentiment': sentiment,
                            'fetched_at': datetime.utcnow().isoformat()
                        }
                        
                        stories.append(story_data)
                        all_stories.append(story_data)  # Store in history
                        processed_story_ids.add(story_id)
                        
                except Exception as e:
                    print(f"Error fetching story {story_id}: {e}")
                    continue
            
            return stories
        except Exception as e:
            print(f"Error in fetch_stories: {e}")
            return []

def calculate_stats(stories):
    """Calculate statistics from stories"""
    if not stories:
        return {
            "total": 0,
            "positive": 0,
            "negative": 0,
            "neutral": 0,
            "avg_sentiment": 0.0
        }
    
    sentiments = [s['sentiment']['label'] for s in stories]
    avg_sentiment = sum([s['sentiment']['score'] for s in stories]) / len(stories)
    
    # Update anomaly detector
    anomaly_detector.update_baseline(avg_sentiment)
    anomaly = anomaly_detector.detect_anomaly(avg_sentiment)
    
    # Store in sentiment history
    sentiment_history.append({
        "timestamp": datetime.utcnow().isoformat(),
        "avg_sentiment": avg_sentiment,
        "total_stories": len(stories)
    })
    
    # Keep only last 100 data points
    if len(sentiment_history) > 100:
        sentiment_history.pop(0)
    
    return {
        "total": len(stories),
        "positive": sentiments.count('positive'),
        "negative": sentiments.count('negative'),
        "neutral": sentiments.count('neutral'),
        "avg_sentiment": avg_sentiment,
        "anomaly": anomaly
    }

# Background task to fetch and broadcast new stories
async def story_fetcher_background():
    """Background task that fetches new stories and broadcasts them"""
    while True:
        try:
            await asyncio.sleep(120)  # Check every 2 minutes
            
            new_stories = await fetch_stories(limit=30)
            
            if new_stories:
                print(f"Found {len(new_stories)} new stories, broadcasting...")
                
                for story in new_stories:
                    await manager.broadcast({
                        "type": "new_story",
                        "data": story,
                        "timestamp": datetime.utcnow().isoformat()
                    })
                    await asyncio.sleep(0.5)
                    
        except Exception as e:
            print(f"Error in background fetcher: {e}")
            await asyncio.sleep(60)

@app.on_event("startup")
async def startup_event():
    """Start background tasks on startup"""
    asyncio.create_task(story_fetcher_background())
    print("Background story fetcher started!")

# --- API ENDPOINTS ---

@app.get("/api/status")
async def status():
    return {
        "status": "ok",
        "model": "distilbert-base-uncased-finetuned-sst-2-english",
        "active_connections": len(manager.active_connections),
        "total_stories": len(all_stories),
        "alerts_count": len([a for a in alerts if not a['is_read']])
    }

@app.get("/api/feed")
async def get_feed():
    """Get initial feed of stories"""
    stories = await fetch_stories(limit=30)
    stats = calculate_stats(all_stories[-50:] if len(all_stories) > 50 else all_stories)
    
    return {
        "stories": stories,
        "stats": stats
    }

@app.get("/api/sentiment-trends")
async def get_sentiment_trends():
    """Get sentiment trends over time"""
    # Return historical sentiment data
    if len(sentiment_history) > 0:
        return {"trends": sentiment_history}
    
    # Fallback: generate from recent stories
    stories = all_stories[-50:] if len(all_stories) > 50 else all_stories
    
    buckets = []
    bucket_size = 10
    for i in range(0, len(stories), bucket_size):
        bucket = stories[i:i+bucket_size]
        if bucket:
            avg_sentiment = sum([s['sentiment']['score'] for s in bucket]) / len(bucket)
            buckets.append({
                "timestamp": bucket[0]['fetched_at'],
                "sentiment": avg_sentiment,
                "count": len(bucket)
            })
    
    return {"trends": buckets}

@app.get("/api/keywords")
async def get_keywords():
    """Get trending keywords"""
    stories = all_stories[-100:] if len(all_stories) > 100 else all_stories
    keywords = extract_keywords(stories)
    return {"keywords": keywords}

# --- FEATURE B: ALERTS API ---
@app.get("/api/alerts")
async def get_alerts(unread_only: bool = False):
    """Get all alerts or only unread ones"""
    if unread_only:
        return {"alerts": [a for a in alerts if not a['is_read']]}
    return {"alerts": alerts}

@app.post("/api/alerts/{alert_id}/mark-read")
async def mark_alert_read(alert_id: int):
    """Mark an alert as read"""
    for alert in alerts:
        if alert['id'] == alert_id:
            alert['is_read'] = True
            return {"success": True}
    raise HTTPException(status_code=404, detail="Alert not found")

# --- FEATURE C: HISTORICAL DATA ---
@app.get("/api/history")
async def get_history(hours: int = 24):
    """Get historical stories from last N hours"""
    cutoff_time = datetime.utcnow() - timedelta(hours=hours)
    
    recent_stories = [
        s for s in all_stories
        if datetime.fromisoformat(s['fetched_at'].replace('Z', '+00:00')) > cutoff_time
    ]
    
    return {
        "stories": recent_stories,
        "count": len(recent_stories),
        "time_range": f"Last {hours} hours"
    }

# --- FEATURE A: ADVANCED ANALYTICS ---
@app.get("/api/analytics")
async def get_analytics():
    """Get advanced analytics"""
    if not all_stories:
        return {"error": "No data available yet"}
    
    recent_stories = all_stories[-100:]
    
    # Sentiment distribution
    sentiment_dist = {
        "positive": len([s for s in recent_stories if s['sentiment']['label'] == 'positive']),
        "negative": len([s for s in recent_stories if s['sentiment']['label'] == 'negative']),
        "neutral": len([s for s in recent_stories if s['sentiment']['label'] == 'neutral'])
    }
    
    # Top authors
    author_counts = Counter([s['author'] for s in recent_stories])
    top_authors = [{"author": author, "count": count} for author, count in author_counts.most_common(10)]
    
    # Average scores
    avg_story_score = sum([s['score'] for s in recent_stories]) / len(recent_stories)
    avg_comments = sum([s['comments'] for s in recent_stories]) / len(recent_stories)
    
    # Hourly breakdown
    hourly_data = defaultdict(list)
    for story in recent_stories:
        hour = datetime.fromtimestamp(story['time']).hour
        hourly_data[hour].append(story['sentiment']['score'])
    
    hourly_sentiment = [
        {"hour": hour, "avg_sentiment": sum(sentiments)/len(sentiments) if sentiments else 0}
        for hour, sentiments in sorted(hourly_data.items())
    ]
    
    return {
        "sentiment_distribution": sentiment_dist,
        "top_authors": top_authors,
        "avg_story_score": round(avg_story_score, 2),
        "avg_comments": round(avg_comments, 2),
        "hourly_sentiment": hourly_sentiment,
        "total_analyzed": len(all_stories)
    }

# --- FEATURE D: EXPORT DATA ---
@app.get("/api/export/csv")
async def export_csv():
    """Export stories as CSV"""
    if not all_stories:
        raise HTTPException(status_code=404, detail="No data to export")
    
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=['id', 'title', 'url', 'author', 'score', 'comments', 'sentiment_label', 'sentiment_score', 'time'])
    writer.writeheader()
    
    for story in all_stories[-1000:]:  # Last 1000 stories
        writer.writerow({
            'id': story['id'],
            'title': story['title'],
            'url': story['url'],
            'author': story['author'],
            'score': story['score'],
            'comments': story['comments'],
            'sentiment_label': story['sentiment']['label'],
            'sentiment_score': story['sentiment']['score'],
            'time': datetime.fromtimestamp(story['time']).isoformat()
        })
    
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=market_intelligence_data.csv"}
    )

@app.get("/api/export/json")
async def export_json():
    """Export stories as JSON"""
    if not all_stories:
        raise HTTPException(status_code=404, detail="No data to export")
    
    return {
        "export_date": datetime.utcnow().isoformat(),
        "total_stories": len(all_stories),
        "stories": all_stories[-1000:]  # Last 1000 stories
    }

# --- WebSocket Endpoint ---
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates"""
    await manager.connect(websocket)
    
    try:
        await websocket.send_json({
            "type": "connection",
            "message": "Connected to Market Intelligence Platform",
            "timestamp": datetime.utcnow().isoformat()
        })
        
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_json({"type": "pong"})
                
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        manager.disconnect(websocket)