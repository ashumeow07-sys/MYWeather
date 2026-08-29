import os
import socket
import requests
from google.generativeai as genai
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import Optional

GEMINI_API_KEY = "AQ.Ab8RN6JmQuvzBbjMSlg4laZhAGbkq0C6FvGxJE4GXJWHWsqj0A"
NEWS_API_KEY = "d84487467ad8e62ced634e5c532e56f1"

client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY and GEMINI_API_KEY != "Yahan_Apni_Gemini_Key_Daalein" else None

app = FastAPI(title="WeatherGPT - Team DECiphers", version="3.9")

class ChatRequest(BaseModel):
    prompt: str
    language: str = "en"
    latitude: Optional[float] = None
    longitude: Optional[float] = None

class ChatResponse(BaseModel):
    response: str
    rain_alert: Optional[str] = None
    structured_report: Optional[str] = None
    news_feed: Optional[str] = None

@app.post("/api/chat", response_model=ChatResponse)
async def chat_with_weather_gpt(request: ChatRequest):
    try:
        loc_info = f"GPS Coordinates: ({request.latitude}, {request.longitude})" if request.latitude and request.longitude else "Location: General"
        system_instruction = (
            "You are WeatherGPT by Team DECiphers. "
            "Provide accurate weather forecasts, rain predictions, safety warnings, and major breaking weather news."
        )
        
        response_text = ""
        news_feed_text = None
        structured_report_text = None
        rain_alert = None

        if request.prompt.startswith("FETCH_WEATHER_NEWS") or "news" in request.prompt.lower():
            if NEWS_API_KEY and NEWS_API_KEY != "Yahan_Apni_News_Key_Daalein":
                try:
                    news_url = f"https://gnews.io/api/v4/search?q=weather+flood+storm+disaster&lang={request.language}&token={NEWS_API_KEY}&max=3"
                    news_res = requests.get(news_url).json()
                    articles = news_res.get("articles", [])
                    if articles:
                        news_lines = []
                        for art in articles:
                            title = art.get("title", "No Title")
                            desc = art.get("description", "")
                            url = art.get("url", "#")
                            news_lines.append(f"• **{title}**\n  {desc}\n  [Read More]({url})")
                        news_feed_text = "\n\n".join(news_lines)
                except Exception as e:
                    news_feed_text = "⚠️ Could not connect to news server."
            
            if not news_feed_text:
                news_feed_text = "• **Global Weather Update**\n  Live news feed requires a valid GNews API key, but system is fully operational."
            
            response_text = news_feed_text
            news_feed = news_feed_text

    
        elif request.prompt.startswith("AUTO_LOCATION_REPORT"):
            prompt_text = (
                f"Generate a comprehensive weather report for {loc_info} in language code '{request.language}'. "
                "Include: 1. Current condition summary, 2. Rain prediction & precipitation outlook, "
                "3. Severe weather warnings/advisories, 4. Historical weather context, "
                "5. Temperature trend summary. Keep it neatly formatted with bullet points."
            )
            if client:
                response = client.models.generate_content(
                    model='gemini-3.6-flash',
                    contents=prompt_text,
                )
                structured_report_text = response.text
            else:
                structured_report_text = "📊 Gemini API Key is missing. Please configure it to get live AI weather reports."
            
            response_text = structured_report_text
            rain_alert = "⚠️ Rain & Precipitation Advisory Active for your coordinates." if any(k in request.prompt.lower() for k in ["rain", "baarish", "storm", "precipitation"]) else None

        else:
            prompt_text = f"Context: {loc_info} | Language: {request.language} | User Query: {request.prompt}"
            if client:
                response = client.models.generate_content(
                    model='gemini-3.6-flash',
                    contents=[system_instruction, prompt_text]
                )
                response_text = response.text
            else:
                response_text = f"Hello! I am WeatherGPT by Team DECiphers. You asked: \"{request.prompt}\". (Note: Gemini API key is missing)"

            if any(k in request.prompt.lower() for k in ["rain", "baarish", "storm"]):
                rain_alert = "⚠️ Rain alert triggered based on your query terms."

        return ChatResponse(
            response=response_text, 
            rain_alert=rain_alert, 
            structured_report=structured_report_text,
            news_feed=news_feed_text
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>WeatherGPT | Team DECiphers</title>
        <script src="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4"></script>
        <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
        <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800;900&display=swap" rel="stylesheet">
        <style>
            body { font-family: 'Outfit', sans-serif; }
            ::-webkit-scrollbar { width: 6px; height: 6px; }
            ::-webkit-scrollbar-track { background: #07030f; }
            ::-webkit-scrollbar-thumb { background: #3b0764; border-radius: 4px; }
            ::-webkit-scrollbar-thumb-hover { background: #6b21a8; }
            .glass-panel { background: rgba(15, 8, 30, 0.85); backdrop-filter: blur(16px); border: 1px solid rgba(168, 85, 247, 0.2); }
            .modal-glass { background: rgba(10, 5, 22, 0.95); backdrop-filter: blur(20px); border: 1px solid rgba(34, 211, 238, 0.3); }
            .leaflet-container { background: #090314 !important; font-family: 'Outfit', sans-serif; z-index: 10; }
            .leaflet-control-layers { background: rgba(15, 8, 30, 0.95) !important; color: #fff !important; border: 1px solid rgba(168, 85, 247, 0.4) !important; border-radius: 12px !important; backdrop-filter: blur(10px); }
            .leaflet-control-layers label { color: #cbd5e1 !important; font-size: 11px; font-weight: 600; cursor: pointer; }
        </style>
    </head>
    <body class="bg-[#05020c] text-slate-100 h-screen flex flex-col justify-between selection:bg-purple-600 selection:text-white overflow-hidden">
        
        <!-- Weather Report Popup Modal -->
        <div id="weatherModal" class="hidden fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-md transition-opacity duration-300">
            <div class="modal-glass max-w-2xl w-full mx-4 rounded-3xl p-6 shadow-2xl border border-cyan-500/30 relative flex flex-col max-h-[85vh]">
                <div class="flex justify-between items-center pb-4 border-b border-purple-500/20">
                    <div class="flex items-center space-x-3">
                        <span class="text-2xl">📡</span>
                        <div>
                            <h3 class="text-base font-extrabold text-transparent bg-clip-text bg-gradient-to-r from-cyan-400 to-purple-400">Weather Report & Forecast</h3>
                            <p class="text-xs text-slate-400">Detailed forecast powered by Gemini</p>
                        </div>
                    </div>
                    <button onclick="closeModal()" class="text-slate-400 hover:text-white bg-purple-950/50 hover:bg-purple-900 px-3 py-1.5 rounded-xl text-xs font-bold transition cursor-pointer">✕ Close</button>
                </div>

                <div id="modalBody" class="py-5 overflow-y-auto space-y-4 text-sm text-slate-200 leading-relaxed">
                    <div class="flex items-center justify-center py-10 space-x-3 text-cyan-400">
                        <span class="animate-spin text-xl">⏳</span>
                        <span class="text-xs font-semibold animate-pulse">Loading report...</span>
                    </div>
                </div>

                <div class="mt-5 flex justify-end">
                    <button onclick="closeModal()" class="bg-gradient-to-r from-purple-600 to-cyan-500 hover:opacity-90 text-white font-bold px-6 py-2.5 rounded-xl text-xs shadow-lg cursor-pointer transition">Got it, Thanks!</button>
                </div>
            </div>
        </div>

        <!-- Recent News Popup Modal -->
        <div id="newsModal" class="hidden fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-md transition-opacity duration-300">
            <div class="modal-glass max-w-2xl w-full mx-4 rounded-3xl p-6 shadow-2xl border border-amber-500/30 relative flex flex-col max-h-[85vh]">
                <div class="flex justify-between items-center pb-4 border-b border-purple-500/20">
                    <div class="flex items-center space-x-3">
                        <span class="text-2xl">📰</span>
                        <div>
                            <h3 class="text-base font-extrabold text-transparent bg-clip-text bg-gradient-to-r from-amber-400 to-rose-400">Weather Disasters & Breaking News</h3>
                            <p class="text-xs text-slate-400">Live global headlines & severe alerts</p>
                        </div>
                    </div>
                    <button onclick="closeNewsModal()" class="text-slate-400 hover:text-white bg-purple-950/50 hover:bg-purple-900 px-3 py-1.5 rounded-xl text-xs font-bold transition cursor-pointer">✕ Close</button>
                </div>

                <div id="newsModalBody" class="py-5 overflow-y-auto space-y-4 text-sm text-slate-200 leading-relaxed">
                    <div class="flex items-center justify-center py-10 space-x-3 text-amber-400">
                        <span class="animate-spin text-xl">⏳</span>
                        <span class="text-xs font-semibold animate-pulse">Fetching live news headlines...</span>
                    </div>
                </div>

                <div class="mt-5 flex justify-end">
                    <button onclick="closeNewsModal()" class="bg-gradient-to-r from-amber-600 to-rose-600 hover:opacity-90 text-white font-bold px-6 py-2.5 rounded-xl text-xs shadow-lg cursor-pointer transition">Close Bulletin 🛡️</button>
                </div>
            </div>
        </div>

        <!-- Header -->
        <header class="glass-panel border-b border-purple-500/20 px-6 py-4 flex justify-between items-center z-20 shadow-2xl">
            <div class="flex items-center space-x-4">
                <div class="bg-gradient-to-tr from-purple-600 via-indigo-600 to-cyan-400 p-3 rounded-2xl shadow-lg shadow-purple-500/40 text-xl">🌦️</div>
                <div>
                    <div class="flex items-center gap-2.5">
                        <h1 class="text-xl font-extrabold tracking-wide bg-clip-text text-transparent bg-gradient-to-r from-purple-400 via-fuchsia-300 to-cyan-400">WeatherGPT</h1>
                    </div>
                    <p class="text-xs font-bold tracking-wider text-purple-300 uppercase mt-0.5">TEAM DECIPHERS</p>
                </div>
            </div>
            
            <div class="flex items-center space-x-3">
                <button onclick="openNewsModal()" class="glass-panel hover:bg-amber-950/40 text-amber-300 text-xs font-bold px-3.5 py-2 rounded-2xl border border-amber-500/30 cursor-pointer transition flex items-center gap-1.5 shadow-lg shadow-amber-500/10">📰 Recent News</button>
                <button onclick="openModal()" class="glass-panel hover:bg-purple-900/40 text-cyan-300 text-xs font-bold px-3.5 py-2 rounded-2xl border border-cyan-500/30 cursor-pointer transition flex items-center gap-1.5 shadow-lg shadow-cyan-500/10">📊 View Report</button>
                
                <div class="hidden xl:flex items-center gap-2 glass-panel px-3.5 py-2 rounded-2xl text-xs text-purple-300">
                    <span class="relative flex h-2 w-2">
                      <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-cyan-400 opacity-75"></span>
                      <span class="relative inline-flex rounded-full h-2 w-2 bg-cyan-500"></span>
                    </span>
                    📍 <span id="locText" class="font-medium text-slate-200">Detecting GPS...</span>
                </div>
                
                <select id="langSelect" class="glass-panel text-purple-200 text-xs font-semibold rounded-2xl px-3.5 py-2 focus:outline-none focus:border-cyan-400 cursor-pointer transition">
                    <option value="en">English</option>
                    <option value="hi">हिंदी (Hindi)</option>
                    <option value="kn">ಕನ್ನಡ (Kannada)</option>
                </select>
            </div>
        </header>

        <!-- Live Rain Alert Banner -->
        <div id="rainAlertBanner" class="hidden bg-gradient-to-r from-amber-600/90 via-rose-600/90 to-purple-700/90 px-6 py-2.5 text-xs text-white font-bold flex justify-center items-center gap-2 z-10 shadow-lg">
            <span>🌧️ Weather Alert:</span>
            <span id="rainAlertText" class="font-normal underline">Scanning atmospheric conditions...</span>
        </div>

        <!-- Main Split Workspace -->
        <main class="flex-1 max-w-[1600px] w-full mx-auto p-4 sm:p-6 grid grid-cols-1 lg:grid-cols-12 gap-6 overflow-hidden">
            
            <!-- Left Side: Chat Section -->
            <section class="lg:col-span-7 flex flex-col glass-panel rounded-3xl overflow-hidden shadow-2xl border border-purple-500/20">
                <div class="px-6 py-3.5 bg-[#0b0518]/60 border-b border-purple-500/15 flex justify-between items-center">
                    <span class="text-xs font-bold uppercase tracking-wider text-purple-300 flex items-center gap-2">💬 Assistant</span>
                    <span class="text-[10px] text-cyan-400 font-medium">Online</span>
                </div>

                <div id="chatWindow" class="flex-1 overflow-y-auto p-4 sm:p-6 space-y-4">
                    <div class="flex items-start space-x-3">
                        <div class="bg-gradient-to-tr from-purple-600 to-indigo-600 text-white rounded-2xl h-9 w-9 flex items-center justify-center font-bold text-xs shrink-0 shadow-lg shadow-purple-600/30">AI</div>
                        <div class="glass-panel p-4 rounded-2xl max-w-lg text-sm text-slate-200 leading-relaxed shadow-xl">
                            🚀 <b class="text-cyan-400">Hi, I am WeatherGPT!</b> Powered by <b class="text-purple-300">Team DECiphers</b> & Gemini. Let's explore! Tap <b class="text-amber-400">"📰 Recent News"</b> for live disaster updates or <b class="text-cyan-400">"📊 View Report"</b> for localized analytics. ⚡✨
                        </div>
                    </div>
                </div>

                <div class="px-4 py-2.5 bg-[#090314]/50 border-t border-purple-500/10 flex gap-2 overflow-x-auto no-scrollbar">
                    <button onclick="sendQuickQuery('Tell me about recent flood or heavy rain disaster news.')" class="chip">🌊 Flood News</button>
                    <button onclick="sendQuickQuery('Will it rain today at my location?')" class="chip">🌧️ Check Rain</button>
                    <button onclick="sendQuickQuery('Give me a severe weather storm warning alert.')" class="chip">⚠️ Storm Alert</button>
                </div>

                <div class="p-4 bg-[#090314]/80 border-t border-purple-500/20">
                    <form id="chatForm" class="flex gap-2.5 items-center">
                        <button type="button" id="micBtn" onclick="toggleVoiceInput()" class="glass-panel hover:bg-purple-900/40 text-purple-300 p-3 rounded-2xl text-sm cursor-pointer transition">🎙️</button>
                        <input type="text" id="userInput" placeholder="Ask about rain, climate or weather news..." autocomplete="off" class="flex-1 glass-panel rounded-2xl px-4 py-3 text-sm focus:outline-none focus:border-cyan-400 text-slate-100 placeholder-slate-500">
                        <button type="submit" id="sendBtn" class="bg-gradient-to-r from-purple-600 via-indigo-600 to-cyan-500 hover:opacity-90 text-white font-bold px-6 py-3 rounded-2xl text-sm cursor-pointer transition shadow-lg shadow-purple-600/30">Send</button>
                    </form>
                </div>
            </section>

            <!-- Right Side: Live Interactive Map Section -->
            <section class="lg:col-span-5 flex flex-col glass-panel rounded-3xl overflow-hidden shadow-2xl border border-purple-500/20">
                <div class="px-6 py-3.5 bg-[#0b0518]/60 border-b border-purple-500/15 flex justify-between items-center">
                    <span class="text-xs font-bold uppercase tracking-wider text-cyan-300 flex items-center gap-2">🗺️ Live Weather Map</span>
                    <span id="mapStatus" class="text-[10px] text-purple-400 font-semibold animate-pulse">Active</span>
                </div>
                
                <div class="flex-1 relative w-full h-[350px] lg:h-full min-h-[380px]">
                    <div id="map" class="absolute inset-0 w-full h-full"></div>
                </div>

                <div class="px-5 py-3 bg-[#090314]/80 border-t border-purple-500/15 text-[11px] text-slate-400 flex justify-between items-center">
                    <span>GPS Coordinates: <span id="modalCoords" class="text-cyan-400 font-semibold">Locking...</span></span>
                    <span>Live Map</span>
                </div>
            </section>

        </main>

        <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
        <script>
            const style = document.createElement('style');
            style.innerHTML = '.chip { background: rgba(15,8,30,0.8); border: 1px solid rgba(168,85,247,0.3); font-size: 11px; color: #c084fc; padding: 6px 14px; border-radius: 14px; white-space: nowrap; cursor: pointer; transition; font-weight: 500; } .chip:hover { border-color: #22d3ee; color: #22d3ee; background: rgba(34,211,238,0.1); }';
            document.head.appendChild(style);

            let lat = 20.5937, lon = 78.9629, map = null, marker = null, reportLoaded = false, newsLoaded = false;

            function closeModal() { document.getElementById('weatherModal').classList.add('hidden'); }
            function openModal() {
                document.getElementById('weatherModal').classList.remove('hidden');
                if (!reportLoaded) fetchAutoLocationReport(lat, lon);
            }

            function closeNewsModal() { document.getElementById('newsModal').classList.add('hidden'); }
            function openNewsModal() {
                document.getElementById('newsModal').classList.remove('hidden');
                if (!newsLoaded) fetchWeatherNews();
            }

            window.addEventListener('DOMContentLoaded', () => {
                const osmLayer = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '&copy; OpenStreetMap' });
                const hotLayer = L.tileLayer('https://tile.openstreetmap.hot/hot/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '&copy; HOT' });

                map = L.map('map', { center: [lat, lon], zoom: 5, layers: [osmLayer] });
                L.control.layers({ "Standard": osmLayer, "Terrain": hotLayer }, {}, { position: 'topright' }).addTo(map);
                marker = L.marker([lat, lon]).addTo(map).bindPopup("<b>Location Node</b>").openPopup();

                setTimeout(() => { map.invalidateSize(); }, 300);

                if ("geolocation" in navigator) {
                    navigator.geolocation.getCurrentPosition(p => {
                        lat = p.coords.latitude;
                        lon = p.coords.longitude;
                        document.getElementById('locText').innerText = `${lat.toFixed(2)}, ${lon.toFixed(2)}`;
                        document.getElementById('modalCoords').innerText = `${lat.toFixed(4)}, ${lon.toFixed(4)}`;
                        map.setView([lat, lon], 7);
                        marker.setLatLng([lat, lon]);
                        map.invalidateSize();
                    }, () => {
                        document.getElementById('locText').innerText = "GPS Offline";
                        document.getElementById('modalCoords').innerText = "Default Center";
                    });
                }
            });

            async function fetchAutoLocationReport(latitude, longitude) {
                const modalBody = document.getElementById('modalBody');
                try {
                    const res = await fetch('/api/chat', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ prompt: "AUTO_LOCATION_REPORT", latitude: latitude, longitude: longitude, language: document.getElementById('langSelect').value })
                    });
                    const data = await res.json();
                    if (res.ok) {
                        modalBody.innerHTML = `<div class="bg-purple-950/40 p-4 rounded-2xl border border-purple-500/20">${data.structured_report.replace(/\\*\\*(.*?)\\*\\*/g, '<b class="text-cyan-400 font-semibold">$1</b>').replace(/\\n/g, '<br>')}</div>`;
                        reportLoaded = true;
                        if(data.rain_alert) {
                            document.getElementById('rainAlertBanner').classList.remove('hidden');
                            document.getElementById('rainAlertText').innerText = data.rain_alert;
                        }
                    } else {
                        modalBody.innerHTML = `<p class="text-rose-400 text-xs">Could not fetch report: ${data.detail}</p>`;
                    }
                } catch(err) {
                    modalBody.innerHTML = `<p class="text-rose-400 text-xs">Network error connecting to server.</p>`;
                }
            }

            async function fetchWeatherNews() {
                const newsBody = document.getElementById('newsModalBody');
                try {
                    const res = await fetch('/api/chat', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ prompt: "FETCH_WEATHER_NEWS", language: document.getElementById('langSelect').value })
                    });
                    const data = await res.json();
                    if (res.ok) {
                        newsBody.innerHTML = `<div class="bg-amber-950/30 p-4 rounded-2xl border border-amber-500/20">${data.news_feed.replace(/\\*\\*(.*?)\\*\\*/g, '<b class="text-amber-400 font-semibold">$1</b>').replace(/\\n/g, '<br>')}</div>`;
                        newsLoaded = true;
                    } else {
                        newsBody.innerHTML = `<p class="text-rose-400 text-xs">Could not fetch news feed: ${data.detail}</p>`;
                    }
                } catch(err) {
                    newsBody.innerHTML = `<p class="text-rose-400 text-xs">Network error connecting to news database.</p>`;
                }
            }

            const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
            const rec = SpeechRec ? new SpeechRec() : null;
            if (rec) {
                rec.onresult = e => { 
                    document.getElementById('userInput').value = e.results[0][0].transcript; 
                    document.getElementById('chatForm').dispatchEvent(new Event('submit')); 
                };
            } else { document.getElementById('micBtn').style.display = 'none'; }

            function toggleVoiceInput() {
                if(!rec) return;
                rec.lang = {en: 'en-IN', hi: 'hi-IN', kn: 'kn-IN'}[document.getElementById('langSelect').value] || 'en-IN';
                try { rec.start(); } catch(e) { rec.stop(); }
            }

            function speakText(txt) {
                if ('speechSynthesis' in window) {
                    window.speechSynthesis.cancel();
                    const ut = new SpeechSynthesisUtterance(txt.replace(/<[^>]*>?/gm, ''));
                    ut.lang = {en: 'en-US', hi: 'hi-IN', kn: 'kn-IN'}[document.getElementById('langSelect').value] || 'en-US';
                    window.speechSynthesis.speak(ut);
                }
            }

            function sendQuickQuery(q) { 
                document.getElementById('userInput').value = q; 
                document.getElementById('chatForm').dispatchEvent(new Event('submit')); 
            }

            document.getElementById('chatForm').addEventListener('submit', async e => {
                e.preventDefault();
                const input = document.getElementById('userInput'), text = input.value.trim(), lang = document.getElementById('langSelect').value;
                if (!text) return;

                const win = document.getElementById('chatWindow');
                win.innerHTML += `<div class="flex justify-end"><div class="bg-gradient-to-r from-purple-600 to-indigo-600 p-3.5 rounded-2xl max-w-md text-xs sm:text-sm text-white shadow-xl font-medium">${text}</div></div>`;
                input.value = ''; input.disabled = true;

                const loadId = 'load-' + Date.now();
                win.innerHTML += `<div id="${loadId}" class="flex items-start space-x-3"><div class="bg-purple-600 text-white rounded-2xl h-9 w-9 flex items-center justify-center font-bold text-xs shrink-0">AI</div><div class="glass-panel p-3.5 rounded-2xl text-xs text-purple-300 animate-pulse">✨ Gemini is thinking...</div></div>`;
                win.scrollTop = win.scrollHeight;

                try {
                    const res = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ prompt: text, language: lang, latitude: lat, longitude: lon }) });
                    const data = await res.json();
                    document.getElementById(loadId).remove();

                    if (res.ok) {
                        win.innerHTML += `<div class="flex items-center space-x-3"><div class="bg-gradient-to-tr from-purple-600 to-indigo-600 text-white rounded-2xl h-9 w-9 flex items-center justify-center font-bold text-xs shrink-0 shadow-lg">AI</div><div class="glass-panel p-4 rounded-2xl max-w-lg text-xs sm:text-sm text-slate-100 shadow-2xl leading-relaxed"><div class="mb-3">${data.response.replace(/\\*\\*(.*?)\\*\\*/g, '<b class="text-cyan-400 font-semibold">$1</b>').replace(/\\n/g, '<br>')}</div><button onclick="speakText(this.dataset.ans)" data-ans="${data.response.replace(/"/g, '&quot;')}" class="text-[10px] bg-purple-950/60 hover:bg-purple-900 text-cyan-300 border border-purple-500/30 px-3 py-1.5 rounded-xl cursor-pointer font-medium transition flex items-center gap-1.5 w-fit">🔊 Read Aloud</button></div></div>`;
                        if(data.rain_alert) { 
                            document.getElementById('rainAlertBanner').classList.remove('hidden'); 
                            document.getElementById('rainAlertText').innerText = data.rain_alert; 
                        }
                    } else {
                        win.innerHTML += `<div class="text-xs text-rose-400 p-2">Error: ${data.detail || 'Failed'}</div>`;
                    }
                } catch(err) {
                    document.getElementById(loadId).remove();
                    win.innerHTML += `<div class="text-xs text-rose-400 p-2">Network connection error.</div>`;
                } finally { 
                    input.disabled = false; 
                    input.focus(); 
                    win.scrollTop = win.scrollHeight; 
                }
            });
        </script>
    </body>
    </html>
    """

def find_available_port(starting_port=8001, max_port=8020):
    for port in range(starting_port, max_port):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return 8080

if __name__ == "__main__":
    port = find_available_port()
    import uvicorn
    print(f"WeatherGPT running smoothly on: http://127.0.0.1:{port}")
    uvicorn.run(app, host="127.0.0.1", port=port)
