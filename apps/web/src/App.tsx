import { useState, useEffect } from 'react'
import './App.css'

// API endpoint from deployed SAM stack
const API_BASE_URL = 'https://dd10zea9d4.execute-api.us-east-2.amazonaws.com/dev'

interface HealthResponse {
  status: string
  message: string
}

function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetch(`${API_BASE_URL}/health`)
      .then(response => response.json())
      .then((data: HealthResponse) => {
        setHealth(data)
        setLoading(false)
      })
      .catch(err => {
        setError(err.message)
        setLoading(false)
      })
  }, [])

  return (
    <div className="App">
      <header className="App-header">
        <h1>MapsModes</h1>
        <p>Urban Planning & Transportation Data Platform</p>
        
        <div className="api-status">
          <h3>API Status</h3>
          {loading && <p>Checking API...</p>}
          {error && <p style={{color: 'red'}}>Error: {error}</p>}
          {health && (
            <div style={{color: 'green'}}>
              <p>✅ {health.status}</p>
              <p>{health.message}</p>
            </div>
          )}
        </div>

        <div className="endpoints">
          <h3>Available Endpoints</h3>
          <ul>
            <li><a href={`${API_BASE_URL}/docs`} target="_blank">API Documentation</a></li>
            <li><a href={`${API_BASE_URL}/health`} target="_blank">Health Check</a></li>
            <li><a href={`${API_BASE_URL}/tracts/summary`} target="_blank">Census Tracts</a></li>
          </ul>
        </div>
      </header>
    </div>
  )
}

export default App
