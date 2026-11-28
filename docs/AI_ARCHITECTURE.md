# AI Interview Coach — adaptive architecture

## Implemented in this update

- The eight generated base questions remain the source of interview order.
- After each genuine candidate turn, a LangGraph state graph calls the configured Groq model to decide whether one focused probe is needed.
- A maximum of two follow-up probes is allowed for each base question.
- Follow-up responses are joined to the original answer and saved against the original question index, so the existing live evaluator and final PDF evaluator can assess the full evidence.
- Follow-up prompts are marked in the live question panel and shown under their base question in the in-browser question history.
- The optional phone visibility check uses the browser camera and TensorFlow.js COCO-SSD locally. Camera frames are not sent to the FastAPI backend, Groq, Pipecat or the report evaluator.

## System flow

```mermaid
flowchart TD
    A[Resume + job description upload] --> B[Document processing and retrieval]
    B --> C[Groq question generation]
    C --> D[(PostgreSQL interview session)]
    D --> E[React interview room]
    E <--> F[Pipecat + WebRTC voice pipeline]
    F --> G[Groq Whisper STT]
    G --> H[Groq interview model + voice tools]
    H --> I[LangGraph adaptive follow-up decision]
    I -->|Needs focused probe and below limit| J[Ask follow-up on same base question]
    J --> G
    I -->|Answer is clear or limit reached| K[Persist combined answer]
    K --> D
    K --> L[Provisional answer evaluator]
    L --> E
    D --> M[Final evaluation]
    M --> N[Saved report + PDF]
    N --> E

    subgraph Browser only — explicit opt-in
      P[Camera permission] --> Q[Video preview]
      Q --> R[TensorFlow.js COCO-SSD]
      R --> S[Possible phone visible notice]
    end
```

## Adaptive follow-up graph

The graph has a small state schema: target role, base question, question relevance note, accumulated candidate answer, follow-up count and maximum count.

1. **Assess candidate turn:** Groq judges whether a specific missing detail materially affects the evidence. Concise but adequate answers should advance without a probe.
2. **Route:** LangGraph routes to `ask_follow_up` or `advance`.
3. **Ask follow-up:** Pipecat speaks one concise probe. The base question index does not advance.
4. **Persist:** When the answer is sufficiently clear or two probes have been used, the initial answer and follow-up exchanges are saved as one answer record against the original base question.

The per-turn follow-up decision is conservative. If the adaptive model call fails, the system safely advances rather than trapping the candidate in a question loop.

### Current persistence limitation

The unsaved initial/follow-up answer buffer lives in the Pipecat worker's `app_resources`. If the voice worker process is terminated before the buffer is committed, the candidate may need to repeat that in-progress answer after reconnecting. A durable draft-answer table and explicit recovery path should be added before production deployment.

## Optional phone visibility check

- The user must explicitly press **Enable optional check** and grant browser camera permission.
- The local object detector looks for the COCO `cell phone` class in the visible camera frame.
- The UI reports **Possible phone visible**, not “candidate is cheating” or “phone use confirmed”. The model cannot know whether a person is actively using a phone, cannot see devices outside the camera frame and can produce false positives/negatives.
- Video is not recorded, uploaded, retained or included in the performance score. The camera stops when the user turns it off or the interview finishes.
- The model weights are downloaded the first time the feature is enabled; after that inference runs in the browser. The video frames remain local to the browser.

## Not included yet

This update does not fine-tune the hosted Groq model, add Langfuse, implement RAGAS, build hybrid retrieval/reranking, or expose an MCP server. These are follow-on engineering milestones, not claims about this release.
