import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import App from './App.jsx'
import './style.css'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <main>
      <div className="landscape">
        <div className="brand"><img src="/mori.svg" alt="" />Mori</div>
      </div>
      <div className="panel">
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </div>
    </main>
  </StrictMode>,
)
