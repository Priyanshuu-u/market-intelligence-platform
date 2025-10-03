import { useState, useEffect, useRef } from 'react'
import './App.css'

interface Sentiment {
  label: string
  score: number
}

interface Story {
  id: number
  title: string
  url: string
  score: number
  author: string
  time: number
  comments: number
  sentiment: Sentiment
}

interface Stats {
  total: number
  positive: number
  negative: number
  neutral: number
  avg_sentiment: number
}

interface Trend {
  bucket: number
  sentiment: number
  count: number
}

interface Keyword {
  word: string
  count: number
}

function App() {
  const [backendStatus, setBackendStatus] = useState('checking...')
  const [feed, setFeed] = useState<Story[]>([])
  const [stats, setStats] = useState<Stats | null>(null)
  const [trends, setTrends] = useState<Trend[]>([])
  const [keywords, setKeywords] = useState<Keyword[]>([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState('all')
  const [searchTerm, setSearchTerm] = useState('')
  const [wsStatus, setWsStatus] = useState('disconnected')
  const [newStoryCount, setNewStoryCount] = useState(0)
  const [alerts, setAlerts] = useState<any[]>([])
const [analytics, setAnalytics] = useState<any>(null)
const [showAnalytics, setShowAnalytics] = useState(false)
const [showAlerts, setShowAlerts] = useState(false)
  const ws = useRef<WebSocket | null>(null)

  // Check backend status
  useEffect(() => {
    fetch('http://localhost:8000/api/status')
      .then(res => res.json())
      .then(() => {
        setBackendStatus('Backend is working!')
      })
      .catch(() => {
        setBackendStatus('Backend is offline')
      })
  }, [])

  // WebSocket connection
  useEffect(() => {
    connectWebSocket()
    
    return () => {
      if (ws.current) {
        ws.current.close()
      }
    }
  }, [])
// Fetch alerts
useEffect(() => {
  const fetchAlerts = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/alerts?unread_only=true')
      const data = await res.json()
      setAlerts(data.alerts)
    } catch (err) {
      console.error('Error fetching alerts:', err)
    }
  }
  
  fetchAlerts()
  const interval = setInterval(fetchAlerts, 30000) // Check every 30 seconds
  return () => clearInterval(interval)
}, [])

// Fetch analytics
const fetchAnalytics = async () => {
  try {
    const res = await fetch('http://localhost:8000/api/analytics')
    const data = await res.json()
    setAnalytics(data)
    setShowAnalytics(true)
  } catch (err) {
    console.error('Error fetching analytics:', err)
  }
}
  const connectWebSocket = () => {
    ws.current = new WebSocket('ws://localhost:8000/ws')
    
    ws.current.onopen = () => {
      console.log('WebSocket connected!')
      setWsStatus('connected')
      
      // Send ping every 30 seconds to keep connection alive
      const pingInterval = setInterval(() => {
        if (ws.current?.readyState === WebSocket.OPEN) {
          ws.current.send('ping')
        }
      }, 30000)
      
      // Store interval ID to clear it later
      if (ws.current) {
        (ws.current as any).pingInterval = pingInterval
      }
    }
    
    ws.current.onmessage = (event) => {
      const message = JSON.parse(event.data)
      
      if (message.type === 'connection') {
        console.log('Server message:', message.message)
      } else if (message.type === 'new_story') {
        // Add new story to the beginning of the feed
        setFeed(prevFeed => {
          // Check if story already exists
          if (prevFeed.some(s => s.id === message.data.id)) {
            return prevFeed
          }
          return [message.data, ...prevFeed]
        })
        
        // Update stats
        setStats(prevStats => {
          if (!prevStats) return null
          const newStats = { ...prevStats }
          newStats.total += 1
          if (message.data.sentiment.label === 'positive') newStats.positive += 1
          else if (message.data.sentiment.label === 'negative') newStats.negative += 1
          else newStats.neutral += 1
          
          // Recalculate average
          newStats.avg_sentiment = (prevStats.avg_sentiment * prevStats.total + message.data.sentiment.score) / newStats.total
          
          return newStats
        })
        
        // Increment new story counter
        setNewStoryCount(prev => prev + 1)
        
        // Show notification
        showNotification(message.data.title, message.data.sentiment.label)
      }
    }
    
    ws.current.onerror = (error) => {
      console.error('WebSocket error:', error)
      setWsStatus('error')
    }
    
    ws.current.onclose = () => {
      console.log('WebSocket disconnected')
      setWsStatus('disconnected')
      
      // Clear ping interval
      if (ws.current && (ws.current as any).pingInterval) {
        clearInterval((ws.current as any).pingInterval)
      }
      
      // Try to reconnect after 5 seconds
      setTimeout(() => {
        console.log('Attempting to reconnect...')
        connectWebSocket()
      }, 5000)
    }
  }

  const showNotification = (title: string, sentiment: string) => {
    if ('Notification' in window && Notification.permission === 'granted') {
      new Notification('New Story Detected!', {
        body: `${sentiment.toUpperCase()}: ${title.substring(0, 100)}...`,
        icon: sentiment === 'positive' ? '😊' : sentiment === 'negative' ? '😟' : '😐'
      })
    }
  }

  // Request notification permission
  useEffect(() => {
    if ('Notification' in window && Notification.permission === 'default') {
      Notification.requestPermission()
    }
  }, [])

  // Fetch initial data
  useEffect(() => {
    fetchAllData()
  }, [])

  const fetchAllData = async () => {
    setLoading(true)
    try {
      const [feedRes, trendsRes, keywordsRes] = await Promise.all([
        fetch('http://localhost:8000/api/feed'),
        fetch('http://localhost:8000/api/sentiment-trends'),
        fetch('http://localhost:8000/api/keywords')
      ])

      const feedData = await feedRes.json()
      setFeed(feedData.stories)
      setStats(feedData.stats)

      const trendsData = await trendsRes.json()
      setTrends(trendsData.trends)

      const keywordsData = await keywordsRes.json()
      setKeywords(keywordsData.keywords)

    } catch (error) {
      console.error('Error fetching data:', error)
    } finally {
      setLoading(false)
    }
  }

  const filteredStories = feed.filter(story => {
    const matchesFilter = filter === 'all' || story.sentiment.label === filter
    const matchesSearch = story.title.toLowerCase().includes(searchTerm.toLowerCase())
    return matchesFilter && matchesSearch
  })

  const getSentimentColor = (label: string) => {
    switch(label) {
      case 'positive': return '#10b981'
      case 'negative': return '#ef4444'
      default: return '#6b7280'
    }
  }

  const getSentimentEmoji = (label: string) => {
    switch(label) {
      case 'positive': return '😊'
      case 'negative': return '😟'
      default: return '😐'
    }
  }

  return (
    <div className="App">
      <header className="header">
        <h1>📊 Market Intelligence Platform</h1>
        <p className="subtitle">Real-time sentiment analysis and trend monitoring</p>
        <div className="status-bar">
          <div className="status">
            <span className={backendStatus.includes('working') ? 'status-dot active' : 'status-dot'}></span>
            {backendStatus}
          </div>
          <div className="status">
            <span className={wsStatus === 'connected' ? 'status-dot active' : 'status-dot'}></span>
            WebSocket: {wsStatus}
          </div>
          {newStoryCount > 0 && (
            <div className="new-stories-badge" onClick={() => {
              setNewStoryCount(0)
              window.scrollTo({ top: 0, behavior: 'smooth' })
            }}>
              {newStoryCount} new {newStoryCount === 1 ? 'story' : 'stories'}! Click to scroll up
            </div>
          )}
        </div>
      </header>
{/* Alert Banner */}
{alerts.length > 0 && (
  <div className="alert-banner" onClick={() => setShowAlerts(!showAlerts)}>
    🚨 {alerts.length} New Alert{alerts.length !== 1 ? 's' : ''}! Click to view
  </div>
)}

{/* Alerts Modal */}
{showAlerts && alerts.length > 0 && (
  <div className="modal-overlay" onClick={() => setShowAlerts(false)}>
    <div className="modal-content" onClick={(e) => e.stopPropagation()}>
      <h2>🚨 Active Alerts</h2>
      {alerts.map(alert => (
        <div key={alert.id} className={`alert-item ${alert.severity}`}>
          <h3>{alert.type.replace('_', ' ').toUpperCase()}</h3>
          <p>{alert.message}</p>
          <small>{new Date(alert.timestamp).toLocaleString()}</small>
        </div>
      ))}
      <button onClick={() => setShowAlerts(false)}>Close</button>
    </div>
  </div>
)}

{/* Analytics Dashboard Button */}
<button className="analytics-btn" onClick={fetchAnalytics}>
  📊 View Advanced Analytics
</button>

{/* Analytics Modal */}
{showAnalytics && analytics && (
  <div className="modal-overlay" onClick={() => setShowAnalytics(false)}>
    <div className="modal-content large" onClick={(e) => e.stopPropagation()}>
      <h2>📊 Advanced Analytics</h2>
      
      <div className="analytics-grid">
        <div className="analytics-card">
          <h3>Total Analyzed</h3>
          <p className="big-number">{analytics.total_analyzed}</p>
        </div>
        
        <div className="analytics-card">
          <h3>Avg Story Score</h3>
          <p className="big-number">{analytics.avg_story_score}</p>
        </div>
        
        <div className="analytics-card">
          <h3>Avg Comments</h3>
          <p className="big-number">{analytics.avg_comments}</p>
        </div>
      </div>
      
      <div className="export-section">
        <h3>Export Data</h3>
        <a href="http://localhost:8000/api/export/csv" download className="export-btn">
          📥 Download CSV
        </a>
        <a href="http://localhost:8000/api/export/json" download className="export-btn">
          📥 Download JSON
        </a>
      </div>
      
      <button onClick={() => setShowAnalytics(false)}>Close</button>
    </div>
  </div>
)}
      {loading ? (
        <div className="loading">Loading initial data...</div>
      ) : (
        <div className="container">
          
          {stats && (
            <div className="stats-grid">
              <div className="stat-card">
                <h3>Total Stories</h3>
                <p className="stat-number">{stats.total}</p>
              </div>
              <div className="stat-card positive">
                <h3>😊 Positive</h3>
                <p className="stat-number">{stats.positive}</p>
              </div>
              <div className="stat-card negative">
                <h3>😟 Negative</h3>
                <p className="stat-number">{stats.negative}</p>
              </div>
              <div className="stat-card neutral">
                <h3>😐 Neutral</h3>
                <p className="stat-number">{stats.neutral}</p>
              </div>
              <div className="stat-card">
                <h3>Avg Sentiment</h3>
                <p className="stat-number">{stats.avg_sentiment.toFixed(2)}</p>
              </div>
            </div>
          )}

         

{/* Sentiment Trend Chart */}
{trends.length > 1 && (  // Changed from > 0 to > 1
  <div className="chart-card">
    <h2>📈 Sentiment Trend</h2>
    <div className="chart">
      <svg width="100%" height="200" style={{overflow: 'visible'}}>
        <line x1="0" y1="100" x2="100%" y2="100" stroke="#333" strokeWidth="1" />
        <line x1="0" y1="50" x2="100%" y2="50" stroke="#333" strokeWidth="0.5" strokeDasharray="5,5" />
        <line x1="0" y1="150" x2="100%" y2="150" stroke="#333" strokeWidth="0.5" strokeDasharray="5,5" />
        
        {trends.length > 1 && (
          <>
            <polyline
              fill="none"
              stroke="#3b82f6"
              strokeWidth="3"
              points={trends.map((t, i) => {
                const x = trends.length === 1 ? 50 : (i / (trends.length - 1)) * 90 + 5
                const y = 100 - (Math.max(-1, Math.min(1, t.sentiment)) * 100)
                return `${x},${y}`
              }).join(' ')}
            />
            
            {trends.map((t, i) => {
              const x = trends.length === 1 ? 50 : (i / (trends.length - 1)) * 90 + 5
              const y = 100 - (Math.max(-1, Math.min(1, t.sentiment)) * 100)
              return (
                <circle
                  key={i}
                  cx={x}
                  cy={y}
                  r="5"
                  fill="#3b82f6"
                />
              )
            })}
          </>
        )}
      </svg>
    </div>
  </div>
)}


          {keywords.length > 0 && (
            <div className="keywords-card">
              <h2>🔥 Trending Keywords</h2>
              <div className="keywords-grid">
                {keywords.slice(0, 15).map((kw, i) => (
                  <div key={i} className="keyword-tag" style={{fontSize: `${12 + kw.count}px`}}>
                    {kw.word} <span className="keyword-count">({kw.count})</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="filters">
            <input
              type="text"
              placeholder="🔍 Search stories..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="search-input"
            />
            <div className="filter-buttons">
              <button 
                className={filter === 'all' ? 'filter-btn active' : 'filter-btn'}
                onClick={() => setFilter('all')}
              >
                All ({feed.length})
              </button>
              <button 
                className={filter === 'positive' ? 'filter-btn active' : 'filter-btn'}
                onClick={() => setFilter('positive')}
              >
                😊 Positive ({stats?.positive || 0})
              </button>
              <button 
                className={filter === 'neutral' ? 'filter-btn active' : 'filter-btn'}
                onClick={() => setFilter('neutral')}
              >
                😐 Neutral ({stats?.neutral || 0})
              </button>
              <button 
                className={filter === 'negative' ? 'filter-btn active' : 'filter-btn'}
                onClick={() => setFilter('negative')}
              >
                😟 Negative ({stats?.negative || 0})
              </button>
            </div>
          </div>

          <div className="feed">
            <h2>📰 Live News Feed ({filteredStories.length})</h2>
            {filteredStories.length === 0 ? (
              <p>No stories match your filters</p>
            ) : (
              <div className="stories-grid">
                {filteredStories.map(story => (
                  <div key={story.id} className="story-card">
                    <div className="story-header">
                      <span 
                        className="sentiment-badge"
                        style={{backgroundColor: getSentimentColor(story.sentiment.label)}}
                      >
                        {getSentimentEmoji(story.sentiment.label)} {story.sentiment.label}
                      </span>
                      <span className="story-score">⬆ {story.score}</span>
                    </div>
                    <h3 className="story-title">
                      <a href={story.url} target="_blank" rel="noopener noreferrer">
                        {story.title}
                      </a>
                    </h3>
                    <div className="story-meta">
                      <span>👤 {story.author}</span>
                      <span>💬 {story.comments} comments</span>
                      <span>📅 {new Date(story.time * 1000).toLocaleDateString()}</span>
                    </div>
                    <div className="sentiment-bar">
                      <div 
                        className="sentiment-fill"
                        style={{
                          width: `${Math.abs(story.sentiment.score) * 100}%`,
                          backgroundColor: getSentimentColor(story.sentiment.label)
                        }}
                      ></div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <button className="refresh-btn" onClick={fetchAllData}>
            🔄 Refresh Data
          </button>

        </div>
      )}
    </div>
  )
}

export default App