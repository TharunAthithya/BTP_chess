# Chess Coach AI - BTP Academic Prototype

An interactive chess coaching prototype that integrates Stockfish analysis with Gemini AI natural-language explanations.

## Quick Start Instructions

### Prerequisites
- Python 3.10+
- Node.js 18+ (with npm)
- Gemini API Key

---

### Backend Setup

1. **Navigate to backend and activate the virtual environment:**
   ```bash
   
   # Windows:
  
   ```

2. **Configure your Environment Variables:**
   Create a `backend/.env` file with your Gemini API key:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-3.5-flash
   ```

3. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Start the FastAPI Server:**
   ```bash
   uvicorn api.main:app --reload
   ```
   The backend server will start at `http://127.0.0.1:8000`.

---

### Frontend Setup

1. **Navigate to the frontend directory:**
   ```bash
   cd frontend
   ```

2. **Install Dependencies:**
   ```bash
   npm install
   ```

3. **Configure Environment Variables:**
   A `.env` file has been created targeting `http://localhost:8000`. If you need to customize it:
   ```env
   VITE_API_BASE_URL=http://localhost:8000
   ```

4. **Run the Development Server:**
   ```bash
   npm run dev
   ```
   Open your browser and navigate to `http://localhost:5173`.



------------------------------------
cd backend

# Activate virtual environment (if using Git Bash)
source venv/Scripts/activate

# Or run uvicorn using python from venv:
python -m uvicorn api.main:app --reload
----------------