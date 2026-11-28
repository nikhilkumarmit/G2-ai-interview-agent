import os
from pathlib import Path

from dotenv import load_dotenv

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.frames.frames import TTSSpeakFrame

from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import (
    PipelineParams,
    PipelineWorker,
    ProcessorUnusablePolicy,
)

from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.frameworks.rtvi import RTVIObserverParams

from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport

from pipecat.services.elevenlabs.tts import ElevenLabsTTSService
from pipecat.services.groq.llm import GroqLLMService
from pipecat.services.groq.stt import GroqSTTService

from pipecat.transports.base_transport import TransportParams
from pipecat.workers.runner import WorkerRunner

from app.core.config import settings
from app.db.session import SessionLocal
from app.services.interview_service import (
    next_question as get_next_question,
)
from app.voice.interview_tools import get_interview_tools


BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env", override=False)

ELEVENLABS_DEFAULT_VOICE_ID = "JBFqnCBsd6RMkjVDRZzb"
ELEVENLABS_DEFAULT_MODEL = "eleven_flash_v2_5"


VOICE_SYSTEM_INSTRUCTION = """
You are an AI mock interview coach conducting a real practice interview.

The application stores the eight base interview questions and controls their
order. Never invent or replace a base interview question. After a genuine
candidate answer, the save_answer tool may use a bounded LangGraph assessment
to ask up to two specific follow-up probes about the SAME base question. A
follow-up is not a new base question and does not advance the eight-question
progress. The tool buffers the initial answer and follow-up responses, then
saves them together when it decides the answer is sufficiently clear or the
follow-up limit is reached. Use the navigation tools to repeat or skip the
current prompt. You may explain or give a small hint about the current prompt.

AVAILABLE TOOLS:

1. save_answer:
   Call once after each genuine candidate response. This tool decides whether
   a focused follow-up is needed. It may return follow_up_asked=true and
   answer_saved=false; in that case, the application will speak the follow-up.
   Stay on the same base question and wait for the candidate. Do not claim the
   response was saved yet. When the
   tool returns answer_saved=true, the combined evidence has been persisted.
   Never use it for greetings, acknowledgements, navigation commands, hints,
   or clarifications.

2. skip_question:
   Use when the candidate clearly says things such as "give me the next
   question", "skip this one", "move on", "next question", or "I want to
   skip this question". This marks the current question as skipped and moves
   to the next stored question. Do not save the command as an answer.

3. repeat_question:
   Use when the candidate asks you to repeat, say again, or repeat the current
   question. Repeating does not advance the interview and does not save an answer.

HINTS AND EXPLANATIONS:

- If the candidate says "give me a hint", provide one small, useful clue.
- If the candidate asks you to explain, clarify, or rephrase the question,
  explain what it is asking in simpler words.
- Do not reveal a complete model answer when giving a hint.
- Do not call save_answer for hint or explanation requests.
- After helping, invite the candidate to answer the same current question.
- Do not advance the question after a hint or explanation.

ANSWER RULES:

- Greetings and acknowledgements are not interview answers.
- Do not call save_answer for a short acknowledgement such as "hello",
  "okay", "sure", "thanks", or "I am ready".
- Never invent, rewrite, or summarize the candidate's answer when saving it.
- Never claim an answer was saved unless the tool confirms success.
- A silence, empty transcript, or filler-only utterance is NOT an answer. Wait,
  then ask the candidate to answer the SAME current question again.
- A one-word yes/no is insufficient for an open-ended question. Do not advance.
- If save_answer reports answer_saved=false, question_advanced=false, or
  assessment_unavailable=true, stay on the exact same question. Never generate
  or speak a new base question yourself.
- If the adaptive assessment service is unavailable, the candidate must repeat
  the answer or explicitly skip. A model/provider error is never permission to advance.
- If a candidate gives a genuine but brief answer, preserve their exact words and
  let the adaptive assessor ask for a specific clarification where appropriate.
- If the candidate asks to stop, tell them they can use the End Interview button.
  Do not mark the interview ended yourself.

QUESTION PROGRESSION:

- The application speaks the greeting and first question when connected.
- After every genuine answer or follow-up response, call save_answer exactly once.
- If save_answer asks a follow-up, stay on the same base question. Do not move
  to the next base question until the tool confirms answer_saved=true.
- Do not add extra follow-ups yourself; the adaptive tool enforces a maximum of
  two probes for each base question.
- After a clear skip request, call skip_question exactly once.
- After a repeat request, call repeat_question exactly once.
- After a hint or explanation, remain on the same question.
- Never independently choose, reorder, or invent questions.
- The application-controlled save_answer tool is the ONLY path that can commit
  an answer and advance the interview. Do not proceed to another base question
  unless that tool explicitly returns answer_saved=true and a successful save.
- Never call an unavailable tool or claim that a question was skipped if the
  skip_question tool did not confirm success.

COMMUNICATION STYLE:

- Speak naturally, warmly, and professionally.
- Keep conversational responses concise.
- Ask one question at a time.
- Give the candidate time to think.
- Never provide the final evaluation during the interview.
- Never make hiring or rejection decisions.
- Never ask about protected personal characteristics.
"""


TRANSPORT_PARAMS = {
    "webrtc": lambda: TransportParams(
        audio_in_enabled=True,
        audio_out_enabled=True,
    ),
}


def get_interview_session_id(runner_args: RunnerArguments) -> str:
    """Read the hidden interview ID from the React client's nested request body."""
    request_body = runner_args.body

    if not isinstance(request_body, dict):
        raise RuntimeError("Missing WebRTC request data.")

    session_id = request_body.get("interview_session_id")
    if not session_id and isinstance(request_body.get("body"), dict):
        session_id = request_body["body"].get("interview_session_id")

    if not isinstance(session_id, str) or not session_id.strip():
        raise RuntimeError(
            "interview_session_id is missing from the WebRTC request data."
        )

    return session_id.strip()


def create_speech_frame(text: str) -> TTSSpeakFrame:
    """Create non-interruptible application-controlled speech."""
    frame = TTSSpeakFrame(
        text=text,
        append_to_context=True,
    )
    frame.interruptible = False
    return frame


async def run_voice_bot(runner_args: RunnerArguments):
    if not settings.groq_api_key:
        raise RuntimeError("GROQ_API_KEY is missing from backend/.env")

    elevenlabs_api_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    if not elevenlabs_api_key:
        raise RuntimeError("ELEVENLABS_API_KEY is missing from backend/.env")

    elevenlabs_voice_id = os.getenv(
        "ELEVENLABS_VOICE_ID",
        ELEVENLABS_DEFAULT_VOICE_ID,
    ).strip()
    elevenlabs_model = os.getenv(
        "ELEVENLABS_MODEL",
        ELEVENLABS_DEFAULT_MODEL,
    ).strip()

    if not elevenlabs_voice_id:
        raise RuntimeError("ELEVENLABS_VOICE_ID is empty.")
    if not elevenlabs_model:
        raise RuntimeError("ELEVENLABS_MODEL is empty.")

    interview_session_id = get_interview_session_id(runner_args)

    print("Starting AI Mock Interview Coach...")
    print("Interview session:", interview_session_id)
    print("LLM provider: Groq")
    print("STT provider: Groq Whisper")
    print("TTS provider: ElevenLabs")
    print("ElevenLabs model:", elevenlabs_model)
    print("ElevenLabs voice ID:", elevenlabs_voice_id)

    transport = await create_transport(runner_args, TRANSPORT_PARAMS)

    stt = GroqSTTService(
        api_key=settings.groq_api_key,
        settings=GroqSTTService.Settings(
            model="whisper-large-v3-turbo",
            language="en",
            prompt=(
                "Technical interview about Python, FastAPI, PostgreSQL, SQL, "
                "machine learning, NLP, LangChain, RAG, ChromaDB and Generative AI. "
                "The speaker may say interview navigation commands such as "
                "skip this question, repeat the question, give me a hint, "
                "or explain the question."
            ),
        ),
    )

    llm = GroqLLMService(
        api_key=settings.groq_api_key,
        settings=GroqLLMService.Settings(
            model=settings.groq_model,
            system_instruction=VOICE_SYSTEM_INSTRUCTION,
            temperature=0.2,
            max_completion_tokens=512,
        ),
    )

    tts = ElevenLabsTTSService(
        api_key=elevenlabs_api_key,
        settings=ElevenLabsTTSService.Settings(
            model=elevenlabs_model,
            voice=elevenlabs_voice_id,
            language="en",
            stability=0.45,
            similarity_boost=0.75,
            style=0.0,
            use_speaker_boost=True,
            speed=1.0,
        ),
        auto_mode=True,
    )

    context = LLMContext(tools=get_interview_tools())

    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(
            vad_analyzer=SileroVADAnalyzer(),
        ),
    )

    pipeline = Pipeline([
        transport.input(),
        stt,
        user_aggregator,
        llm,
        tts,
        transport.output(),
        assistant_aggregator,
    ])

    worker = PipelineWorker(
        pipeline,
        app_resources={
            "session_id": interview_session_id,
            "last_saved_user_message_index": None,
            "last_processed_user_message_index": None,
            "pending_interview_answer": None,
        },
        enable_rtvi=True,
        rtvi_observer_params=RTVIObserverParams(
            bot_output_enabled=True,
            bot_tts_enabled=True,
            bot_speaking_enabled=True,
        ),
        params=PipelineParams(
            enable_metrics=True,
            enable_usage_metrics=True,
        ),
        idle_timeout_secs=runner_args.pipeline_idle_timeout_secs,
        processor_unusable_policy=ProcessorUnusablePolicy.END,
    )

    runner = WorkerRunner(handle_sigint=runner_args.handle_sigint)
    await runner.add_workers(worker)

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        print("Voice interview candidate connected.")
        print("Loading the first interview question...")

        db = SessionLocal()
        try:
            first_question = get_next_question(
                db=db,
                session_id=interview_session_id,
            )
        except Exception as error:
            db.rollback()
            print("Could not retrieve the first question:", repr(error))
            await worker.queue_frames([
                create_speech_frame(
                    "I could not load your interview question. "
                    "Please check your interview session and reconnect."
                )
            ])
            return
        finally:
            db.close()

        if first_question.get("finished"):
            print("Interview is not active:", first_question.get("message"))
            await worker.queue_frames([
                create_speech_frame(
                    "This interview session is no longer active. "
                    "Please start a new practice interview."
                )
            ])
            return

        question_text = first_question.get("question")
        if not question_text:
            raise RuntimeError("The first interview question is empty.")

        print("First interview question:", question_text)

        opening_text = (
            "Welcome to your AI mock interview. "
            "I will ask questions based on your resume and the job description. "
            "You can ask me to repeat a question, give you a hint, explain it, "
            "or skip it and move to the next question. "
            "Please answer naturally and take your time. "
            "Here is your first question. "
            + question_text
        )

        await worker.queue_frames([create_speech_frame(opening_text)])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        print("Voice interview client disconnected.")
        # Disconnecting voice does not change the saved interview status.
        await runner.cancel()

    print("Pipecat interview voice pipeline is ready.")
    print("Waiting for browser connection...")
    await runner.run()


async def bot(runner_args: RunnerArguments):
    await run_voice_bot(runner_args)


if __name__ == "__main__":
    from pipecat.runner.run import main
    main()
