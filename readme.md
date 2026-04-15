# 🤖 Opinion.io | YouTube Sentiment Analyzer

Opinion.io is a full-stack app that analyzes YouTube comments for any topic and breaks down public sentiment into clear, usable insights. It fetches real comments, filters noise, and uses Gemini AI to generate sentiment scores, summaries, and an overall mood.

---

## 📂 Project Structure

```text
opinion-io/
├── frontend/        # React app (UI)
└── backend/         # Flask API (data + AI)
```

---

## 🚀 Quick Start

### Prerequisites

- Node.js (v16+)
- Python 3.9+
- YouTube Data API v3 key
- Google Gemini API key

---

## 🔧 Backend Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Copy the example env file and add your keys:

```bash
cp .env.example .env   # Windows: copy .env.example .env
```

Then update `.env` with your API keys:

```env
YOUTUBE_API_KEY=your_youtube_api_key
GEMINI_API_KEY=your_gemini_api_key
```

Run the server:

```bash
python app.py
# http://localhost:5000
```

---

## 💻 Frontend Setup

```bash
cd frontend
npm install
npm start
# http://localhost:3000
```

---

## 🧠 How It Works

1. Takes a topic as input
2. Fetches top YouTube videos
3. Extracts and cleans comments
4. Sends them to Gemini for sentiment analysis
5. Returns:
   - % Positive / Negative / Neutral
   - Summary of opinions
   - Overall mood

---

## 🛠 Tech Stack

- Frontend: React (CRA)
- Backend: Flask (Python)
- APIs:
  - YouTube Data API
  - Google Gemini (1.5 / 2.5 Flash)

---

## ⚠️ Limitations

- Depends on YouTube API quota
- Some videos may have comments disabled
- Sentiment may miss sarcasm or mixed-language context

---

## 📌 Future Improvements

- Better UI + charts
- Faster processing
- Save search history
- Multi-language support

---

## 👥 Authors

- Parth Dudani
- Samihan Joshi

---

Built as a side project to explore AI + real-world sentiment analysis 🚀
