# AI Mock Interview Coach

A voice-first AI interview practice platform that helps candidates prepare for placement and technical interviews through resume-aware questions, adaptive follow-ups, live conversation, and actionable post-interview feedback.

The application combines a React interview experience with a FastAPI backend, retrieval-augmented context, conversational AI, and real-time voice processing.

## Overview

Candidates can provide a resume and a target job description, then practise an interview in a guided session. The interviewer uses the candidate's background and target role to shape questions, asks follow-up questions when an answer needs clarification, and produces a structured feedback report at the end.

**The platform is intended for practice and learning.** Its feedback is not a hiring decision, candidate ranking, or guarantee of interview performance.

## Key Features

- **Resume- and role-aware preparation** — upload candidate documents and a job description to provide context for the interview.
- **Voice-based interview experience** — speak with the AI interviewer through a browser-based real-time audio session.
- **Structured interview stages** — practise introductions, resume and project questions, behavioural questions, role-specific questions, candidate questions, and closing.
- **Adaptive follow-up questions** — ask relevant follow-ups based on the candidate's previous answer, with bounded follow-up turns.
- **Answer validation** — avoid advancing on empty or filler-only input; preserve meaningful short answers where appropriate.
- **Live interview workspace** — view the current question, transcript, session controls, and question history.
- **Post-interview feedback** — receive an evaluation report with strengths and areas to improve, plus a downloadable PDF report where enabled.
- **Optional local camera check** — a browser-side phone-like-object check can display candidate reminders. It is an experimental practice aid, can produce false positives or miss detections, and must not be treated as proof of misconduct.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, Vite, JavaScript, CSS |
| API backend | Python, FastAPI, SQLAlchemy |
| Relational data | PostgreSQL |
| Retrieval and document context | LangChain, ChromaDB, embeddings |
| Conversational workflow | Groq-hosted language models, LangGraph-based adaptive follow-up workflow |
| Real-time voice | Pipecat, SmallWebRTC, Silero VAD, speech-to-text, text-to-speech |
| Speech services | Groq Whisper for speech recognition and ElevenLabs for speech generation (configured by API credentials) |
| Optional camera check | TensorFlow.js and COCO-SSD in the browser |

> Exact model availability and service behaviour depend on the API credentials and model names configured in the environment files.

## Architecture

```text
                         Candidate
                             |
                    React + Vite interface
                             |
               -----------------------------
               |                           |
        FastAPI application          Real-time voice session
               |                       Pipecat + WebRTC
       -------------------                   |
       |        |        |              Speech pipeline
   PostgreSQL ChromaDB  AI services    VAD → STT → LLM/tools → TTS
                |        |
         Resume/JD     Interview flow
         retrieval     and evaluation
               \         /
                Feedback report
```

The browser provides the interview interface and optional camera check. The backend coordinates document processing, retrieval, interview state, answer handling, and evaluation. PostgreSQL stores application records; ChromaDB supports retrieval of relevant document context.

## Repository Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── api/              # API routes
│   │   ├── core/             # Application configuration
│   │   ├── db/               # Database setup and sessions
│   │   ├── models/           # Database models
│   │   ├── rag/              # Retrieval components
│   │   ├── services/         # Interview, documents, evaluation, reports
│   │   ├── tools/            # AI workflow tools
│   │   └── voice/            # Real-time voice bot and interview tools
│   ├── tests/                # Backend tests
│   ├── uploads/              # Runtime document uploads (not committed)
│   └── requirements.txt
├── docs/                     # Architecture and quality documentation
├── frontend/
│   ├── public/
│   └── src/                  # React application source
├── docker-compose.yml        # Local infrastructure services
└── README.md
```

## Getting Started

### Prerequisites

Install the following before starting the application:

- Python 3.12 or a compatible version supported by the backend dependencies
- Node.js and npm
- Docker Desktop with Docker Compose
- API credentials for the external AI and voice services enabled in your configuration

### 1. Clone the repository

```bash
git clone https://github.com/nikhilkumarmit/G2-ai-interview-agent.git
cd G2-ai-interview-agent
```

### 2. Configure environment variables

The project uses local environment files for service configuration and credentials.

- Review `backend/.env.example` for the backend environment variable names.
- Configure `backend/.env` with the values required by the backend.
- Configure the root `.env` with any variables referenced by `docker-compose.yml`.

Add your own API credentials locally. **Never commit `.env` files, API keys, database passwords, tokens, or private certificates.** Keep the committed example file free of real credentials.

### 3. Start infrastructure services

From the repository root:

```bash
docker compose up -d
docker compose ps
```

This starts the services defined in `docker-compose.yml`, such as the database and vector store.

### 4. Set up and start the backend API

In a new terminal:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
```

The API is available at `http://localhost:8001`. When enabled by the application, interactive API documentation is available at `http://localhost:8001/docs`.

### 5. Start the real-time voice service

In another terminal, from the repository root:

```bash
cd backend
source .venv/bin/activate
python -m app.voice.bot -t webrtc
```

The voice service requires the configured speech and LLM credentials, and access to the infrastructure services it uses.

### 6. Set up and start the frontend

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the local Vite URL printed in the terminal (typically `http://localhost:5173`).

## Running Tests

Run the backend test suite from the backend directory with the project environment activated:

```bash
cd backend
source .venv/bin/activate
pytest -q
```

Build the frontend to verify the production bundle:

```bash
cd frontend
npm run build
```

## Privacy and Safety

- Keep API credentials and local environment files out of version control.
- Do not commit uploaded resumes, job descriptions, interview transcripts, or other personal candidate documents.
- Camera-based phone-like-object detection is an optional local practice feature. It can be inaccurate and should not be used as a proctoring verdict or hiring criterion.
- Interview feedback is intended to help candidates improve; it should not automatically determine selection or rejection.
- Before deploying beyond local development, review authentication, authorization, upload validation, data retention, logging, rate limits, and the security of all third-party service integrations.

## Development Notes

- Start Docker services before starting the backend components that depend on them.
- Keep the API, voice service, and frontend running in separate terminal sessions during local development.
- Do not use `docker compose down --volumes` unless you intentionally want to remove persistent Docker volumes and the data stored in them.
- Add new tests when changing answer validation, interview routing, or adaptive follow-up behaviour.

## Project Status

This project is under active development. Setup details, model configuration, and feature availability may evolve as the application is improved.
