import { useEffect, useRef, useState } from "react";
import "./App.css";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8001";

const PIPECAT_START_URL =
  import.meta.env.VITE_PIPECAT_START_URL || "http://localhost:7860/start";

const MAX_FILE_SIZE = 10 * 1024 * 1024;

// A small collection of sample questions used only for the opening animation.
// They are decorative and are not sent to the interview backend.
const QUESTION_RAIN_BANK = [
  "Tell me about yourself.",
  "Why are you interested in this role?",
  "Walk me through your strongest project.",
  "What is your biggest technical strength?",
  "Tell me about a challenge you solved.",
  "How do you handle constructive feedback?",
  "Why should we hire you?",
  "Describe a time you worked under pressure.",
  "How do you debug a difficult issue?",
  "What did you learn from a failure?",
  "Where do you see yourself in five years?",
  "How would you explain your project to a beginner?",
  "What makes you a good fit for this team?",
  "Tell me about a time you took initiative.",
  "How do you prioritize competing tasks?",
  "What would you improve in your last project?",
  "How do you approach an unfamiliar problem?",
  "What motivates you to do your best work?",
];

function App() {
  const clientRef = useRef(null);
  const botAudioRef = useRef(null);
  const lastBotSegmentRef = useRef(null);
  const botSubtitleRef = useRef("");
  const pendingSubtitleRef = useRef("");
  const subtitleFrameRef = useRef(null);
  const lastCountedQuestionRef = useRef("");
  const sessionResetRef = useRef(false);
  const cursorTrackerRef = useRef(null);
  const encouragementTimerRef = useRef(null);
  const audioContextRef = useRef(null);
  const audioAnalyserRef = useRef(null);
  const audioSourceRef = useRef(null);
  const voiceFrameRef = useRef(null);
  const lastLiveEvaluationCountRef = useRef(0);
  const liveEvaluationInFlightRef = useRef(false);
  const finalEvaluationInFlightRef = useRef(false);
  const finalReportReadyRef = useRef(false);
  const autoDownloadAttemptedRef = useRef(false);
  const activeSessionIdRef = useRef(null);
  const phoneVideoRef = useRef(null);
  const phoneStreamRef = useRef(null);
  const phoneDetectorRef = useRef(null);
  const phoneDetectionFrameRef = useRef(null);
  const phoneDetectionActiveRef = useRef(false);
  const phoneDetectionBusyRef = useRef(false);
  const phoneLastDetectionAtRef = useRef(0);
  const phoneHitCountRef = useRef(0);
  const phoneClearCountRef = useRef(0);
  const phonePauseTriggeredRef = useRef(false);
  const phoneWarningCountRef = useRef(0);
  const phoneNextWarningAtRef = useRef(0);
  const phoneEnforcementPausedRef = useRef(false);
  const phoneWarningTimerRef = useRef(null);

  const [activeSection, setActiveSection] = useState("home");
  const [showEncouragement, setShowEncouragement] = useState(false);

  const [targetRole, setTargetRole] = useState("");
  const [resumeFile, setResumeFile] = useState(null);
  const [jobDescriptionFile, setJobDescriptionFile] = useState(null);
  const [resumeDocumentId, setResumeDocumentId] = useState(null);
  const [jobDescriptionDocumentId, setJobDescriptionDocumentId] =
    useState(null);

  // The session ID is stored internally and never displayed.
  const [currentSessionId, setCurrentSessionId] = useState(null);

  const [status, setStatus] = useState("Ready to begin");
  const [error, setError] = useState("");
  const [isBusy, setIsBusy] = useState(false);
  const [isConnected, setIsConnected] = useState(false);
  const [isBotSpeaking, setIsBotSpeaking] = useState(false);
  const [botSubtitle, setBotSubtitle] = useState("");
  const [isTranscriptExpanded, setIsTranscriptExpanded] = useState(false);
  const [currentQuestion, setCurrentQuestion] = useState("");
  const [questionCount, setQuestionCount] = useState(0);
  const currentQuestionRef = useRef("");
  const [isInterviewCompleted, setIsInterviewCompleted] = useState(false);
  const [isInterviewEnded, setIsInterviewEnded] = useState(false);
  const [progress, setProgress] = useState(0);
  const [interviewSnapshot, setInterviewSnapshot] = useState(null);
  const [liveReport, setLiveReport] = useState(null);
  const [finalReport, setFinalReport] = useState(null);
  const [reportStatus, setReportStatus] = useState("waiting");
  const [reportError, setReportError] = useState("");
  const [isDownloadingReport, setIsDownloadingReport] = useState(false);
  const [currentQuestionIsFollowUp, setCurrentQuestionIsFollowUp] = useState(false);
  const [followUpQuestions, setFollowUpQuestions] = useState([]);
  const lastFollowUpQuestionRef = useRef("");
  const [phoneCheckStatus, setPhoneCheckStatus] = useState("off");
  const [phoneCheckMessage, setPhoneCheckMessage] = useState("Optional local check. Camera access is off until you enable it.");
  const [phoneConfidence, setPhoneConfidence] = useState(null);
  const [phoneDetectionSummary, setPhoneDetectionSummary] = useState("No model scan has run yet.");
  const [phoneWarningCount, setPhoneWarningCount] = useState(0);
  const [phoneWarningNotice, setPhoneWarningNotice] = useState(null);
  const [phoneEnforcementPaused, setPhoneEnforcementPaused] = useState(false);

  // Pick a different question sequence and falling path on each page load.
  const [questionRainItems] = useState(() => {
    const shuffledQuestions = [...QUESTION_RAIN_BANK];

    for (let index = shuffledQuestions.length - 1; index > 0; index -= 1) {
      const randomIndex = Math.floor(Math.random() * (index + 1));
      [shuffledQuestions[index], shuffledQuestions[randomIndex]] = [
        shuffledQuestions[randomIndex],
        shuffledQuestions[index],
      ];
    }

    return shuffledQuestions.slice(0, 14).map((text, index) => ({
      id: `${index}-${text}`,
      text,
      left: `${2 + Math.random() * 87}%`,
      delay: `${(Math.random() * 1.35).toFixed(2)}s`,
      duration: `${(4.5 + Math.random() * 1.25).toFixed(2)}s`,
      drift: `${Math.round(Math.random() * 110 - 55)}px`,
      tilt: `${Math.round(Math.random() * 12 - 6)}deg`,
      tone: ["dark", "yellow", "red"][index % 3],
    }));
  });
  const [showQuestionRain, setShowQuestionRain] = useState(true);

  // Remove the decorative rain after its final question has fallen away.
  useEffect(() => {
    const rainTimer = window.setTimeout(() => {
      setShowQuestionRain(false);
    }, 7200);

    return () => window.clearTimeout(rainTimer);
  }, []);

  // Desktop pointer choreography: a soft cursor tracker, local card tilt and
  // small magnetic movement on the primary interactive elements. This is
  // isolated from interview state and is disabled for touch/reduced-motion.
  useEffect(() => {
    const finePointer = window.matchMedia?.("(hover: hover) and (pointer: fine)");
    const reducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)");

    if (!finePointer?.matches || reducedMotion?.matches) return;

    const root = document.documentElement;
    const tracker = cursorTrackerRef.current;
    const tiltSelector =
      ".hero-art, .workspace-card, .yellow-aside-card, .how-card, .live-control-card, .live-note-card, .ladder-story-card, .motivation-quote";
    const magneticSelector =
      ".primary-button:not(:disabled), .disconnect-button:not(:disabled), .end-interview-button:not(:disabled), .brand, .file-upload";

    let latestPoint = null;
    let animationFrame = 0;
    let activeTiltTarget = null;
    let activeMagneticTarget = null;

    const clearTilt = (element) => {
      if (!element) return;
      element.classList.remove("cursor-tilting");
      element.style.removeProperty("--cursor-tilt-x");
      element.style.removeProperty("--cursor-tilt-y");
      element.style.removeProperty("--art-pointer-x");
      element.style.removeProperty("--art-pointer-y");
    };

    const clearMagnetic = (element) => {
      if (!element) return;
      element.classList.remove("cursor-magnetic");
      element.classList.remove("cursor-hovering");
      element.style.removeProperty("--magnetic-x");
      element.style.removeProperty("--magnetic-y");
    };

    const updatePointerEffects = () => {
      animationFrame = 0;
      if (!latestPoint) return;

      const { x, y } = latestPoint;
      root.classList.add("has-pointer");
      root.style.setProperty("--pointer-x", `${x}px`);
      root.style.setProperty("--pointer-y", `${y}px`);

      if (tracker) {
        tracker.style.transform = `translate3d(${x}px, ${y}px, 0) translate(-50%, -50%)`;
      }

      const pointedElement = document.elementFromPoint(x, y);
      const nextTiltTarget = pointedElement?.closest(tiltSelector) || null;

      if (nextTiltTarget !== activeTiltTarget) {
        clearTilt(activeTiltTarget);
        activeTiltTarget = nextTiltTarget;
      }

      if (activeTiltTarget) {
        const bounds = activeTiltTarget.getBoundingClientRect();
        if (bounds.width > 0 && bounds.height > 0) {
          const horizontal = Math.max(0, Math.min(1, (x - bounds.left) / bounds.width));
          const vertical = Math.max(0, Math.min(1, (y - bounds.top) / bounds.height));
          const tiltX = (0.5 - vertical) * 5.2;
          const tiltY = (horizontal - 0.5) * 6.5;

          activeTiltTarget.style.setProperty("--cursor-tilt-x", `${tiltX.toFixed(2)}deg`);
          activeTiltTarget.style.setProperty("--cursor-tilt-y", `${tiltY.toFixed(2)}deg`);
          activeTiltTarget.classList.add("cursor-tilting");

          if (activeTiltTarget.classList.contains("hero-art")) {
            activeTiltTarget.style.setProperty("--art-pointer-x", `${(horizontal * 100).toFixed(1)}%`);
            activeTiltTarget.style.setProperty("--art-pointer-y", `${(vertical * 100).toFixed(1)}%`);
          }
        }
      }

      const nextMagneticTarget = pointedElement?.closest(magneticSelector) || null;
      if (tracker) tracker.classList.toggle("cursor-hovering", Boolean(nextMagneticTarget));
      if (nextMagneticTarget !== activeMagneticTarget) {
        clearMagnetic(activeMagneticTarget);
        activeMagneticTarget = nextMagneticTarget;
      }

      if (activeMagneticTarget) {
        const bounds = activeMagneticTarget.getBoundingClientRect();
        if (bounds.width > 0 && bounds.height > 0) {
          const horizontal = (x - bounds.left) / bounds.width - 0.5;
          const vertical = (y - bounds.top) / bounds.height - 0.5;
          activeMagneticTarget.style.setProperty("--magnetic-x", `${(horizontal * 8).toFixed(2)}px`);
          activeMagneticTarget.style.setProperty("--magnetic-y", `${(vertical * 6).toFixed(2)}px`);
          activeMagneticTarget.classList.add("cursor-magnetic", "cursor-hovering");
        }
      }
    };

    const handlePointerMove = (event) => {
      if (event.pointerType === "touch") return;
      latestPoint = { x: event.clientX, y: event.clientY };
      if (!animationFrame) animationFrame = window.requestAnimationFrame(updatePointerEffects);
    };

    const resetPointerEffects = () => {
      latestPoint = null;
      root.classList.remove("has-pointer");
      if (tracker) tracker.classList.remove("cursor-hovering");
      clearTilt(activeTiltTarget);
      clearMagnetic(activeMagneticTarget);
      activeTiltTarget = null;
      activeMagneticTarget = null;
      if (animationFrame) {
        window.cancelAnimationFrame(animationFrame);
        animationFrame = 0;
      }
    };

    window.addEventListener("pointermove", handlePointerMove, { passive: true });
    window.addEventListener("pointerleave", resetPointerEffects);
    window.addEventListener("blur", resetPointerEffects);

    return () => {
      window.removeEventListener("pointermove", handlePointerMove);
      window.removeEventListener("pointerleave", resetPointerEffects);
      window.removeEventListener("blur", resetPointerEffects);
      resetPointerEffects();
    };
  }, []);

  // Reveal content as it enters the viewport. This is purely visual and
  // does not alter the interview state or network requests.
  useEffect(() => {
    const reduceMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (reduceMotion || !("IntersectionObserver" in window)) return;

    const root = document.documentElement;
    root.classList.add("motion-enhanced");

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -44px 0px" }
    );

    document.querySelectorAll(".reveal-on-scroll:not(.is-visible)").forEach((element, index) => {
      element.style.setProperty("--reveal-delay", `${(index % 3) * 85}ms`);
      observer.observe(element);
    });

    return () => {
      observer.disconnect();
      root.classList.remove("motion-enhanced");
    };
  }, [currentSessionId]);


  // Keep the small navigation underline in sync with the section currently in view.
  useEffect(() => {
    if (!("IntersectionObserver" in window)) return;

    const sections = Array.from(document.querySelectorAll("[data-page-section]"));
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
        if (visible?.target?.id) setActiveSection(visible.target.id);
      },
      { rootMargin: "-24% 0px -58% 0px", threshold: [0, 0.15, 0.35, 0.6] }
    );

    sections.forEach((section) => observer.observe(section));
    return () => observer.disconnect();
  }, [currentSessionId]);

  useEffect(() => {
    return () => {
      const client = clientRef.current;
      if (client) {
        client.disconnect().catch(console.error);
        clientRef.current = null;
      }
      if (encouragementTimerRef.current) {
        window.clearTimeout(encouragementTimerRef.current);
      }
      if (phoneWarningTimerRef.current) {
        window.clearTimeout(phoneWarningTimerRef.current);
      }
      if (subtitleFrameRef.current !== null) {
        window.cancelAnimationFrame(subtitleFrameRef.current);
        subtitleFrameRef.current = null;
      }
      stopVoiceVisualizer();
      stopPhoneCheck(true);
    };
  }, []);

  useEffect(() => {
    if (!currentSessionId || isInterviewCompleted || isInterviewEnded) {
      return;
    }

    let active = true;

    async function checkInterviewStatus() {
      try {
        const response = await fetch(
          `${API_BASE_URL}/interviews/${currentSessionId}`
        );
        if (!response.ok) return;

        const data = await response.json();
        if (!active) return;

        setInterviewSnapshot(data);
        const answeredCount = Number(data.answers_saved || 0);
        const terminal = data.status === "completed" || data.status === "ended";

        if (data.status === "completed") {
          setIsInterviewCompleted(true);
          setProgress(100);
          setStatus("Your interview is complete!");
        } else if (data.status === "ended") {
          setIsInterviewEnded(true);
          setStatus("This interview has ended.");
        }

        if (terminal) {
          stopPhoneCheck();
          setReportStatus("generating-final");
          ensureFinalEvaluation(currentSessionId);
          return;
        }

        // Run one provisional evaluation each time a new non-empty answer is
        // persisted. Skipped questions do not trigger an AI score.
        if (
          answeredCount > lastLiveEvaluationCountRef.current &&
          !liveEvaluationInFlightRef.current
        ) {
          generateLiveEvaluation(currentSessionId, answeredCount);
        }
      } catch (err) {
        console.error("Interview status check failed:", err);
      }
    }

    checkInterviewStatus();
    const interval = window.setInterval(checkInterviewStatus, 4000);

    return () => {
      active = false;
      window.clearInterval(interval);
    };
  }, [currentSessionId, isInterviewCompleted, isInterviewEnded]);

  function stopVoiceVisualizer(preserveAudioContext = false) {
    if (voiceFrameRef.current !== null) {
      window.cancelAnimationFrame(voiceFrameRef.current);
      voiceFrameRef.current = null;
    }
    try {
      audioSourceRef.current?.disconnect();
      audioAnalyserRef.current?.disconnect();
    } catch (visualizerError) {
      console.debug("Voice visualizer cleanup:", visualizerError);
    }
    audioSourceRef.current = null;
    audioAnalyserRef.current = null;
    const context = audioContextRef.current;
    if (!preserveAudioContext) {
      audioContextRef.current = null;
      if (context && context.state !== "closed") {
        context.close().catch(() => {});
      }
    }
    document.querySelectorAll(".premium-voice-stage").forEach((stage) => {
      stage.classList.remove("audio-reactive");
      stage.style.removeProperty("--audio-level");
    });
    document.querySelectorAll(".premium-voice-stage .voice-bars i").forEach((bar) => {
      bar.style.removeProperty("height");
      bar.style.removeProperty("transform");
      bar.style.removeProperty("opacity");
    });
  }

  async function primeVoiceAudioContext() {
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextClass) return;
    try {
      if (!audioContextRef.current || audioContextRef.current.state === "closed") {
        audioContextRef.current = new AudioContextClass();
      }
      // Called directly from the Start Interview click, before document uploads
      // and network requests, so browsers can grant Web Audio user activation.
      await audioContextRef.current.resume().catch(() => {});
    } catch (audioError) {
      console.debug("Audio visualizer could not be primed:", audioError);
    }
  }

  async function startVoiceVisualizer(track) {
    stopVoiceVisualizer(true);
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextClass || !track) return;

    try {
      const context =
        audioContextRef.current && audioContextRef.current.state !== "closed"
          ? audioContextRef.current
          : new AudioContextClass();
      const analyser = context.createAnalyser();
      analyser.fftSize = 64;
      analyser.smoothingTimeConstant = 0.82;
      const stream = new MediaStream([track]);
      const source = context.createMediaStreamSource(stream);
      source.connect(analyser);
      audioContextRef.current = context;
      audioAnalyserRef.current = analyser;
      audioSourceRef.current = source;
      await context.resume().catch(() => {});

      const frequencyData = new Uint8Array(analyser.frequencyBinCount);
      const bars = Array.from(
        document.querySelectorAll(".premium-voice-stage .voice-bars i")
      );
      const stage = document.querySelector(".premium-voice-stage");

      const draw = () => {
        if (audioAnalyserRef.current !== analyser) return;
        analyser.getByteFrequencyData(frequencyData);
        const levels = bars.map((_, index) => {
          const bin = Math.min(frequencyData.length - 1, 1 + Math.floor(index * frequencyData.length / Math.max(1, bars.length)));
          return frequencyData[bin] / 255;
        });
        const average = levels.reduce((sum, value) => sum + value, 0) / Math.max(1, levels.length);

        bars.forEach((bar, index) => {
          const level = levels[index] ?? average;
          const neighbour = levels[Math.max(0, index - 1)] ?? level;
          const height = 4 + Math.round(Math.max(level, neighbour * 0.72) * 38);
          bar.style.height = `${height}px`;
          bar.style.transform = `scaleY(${0.7 + level * 0.75})`;
          bar.style.opacity = `${0.38 + level * 0.62}`;
        });
        if (stage) {
          stage.classList.add("audio-reactive");
          stage.style.setProperty("--audio-level", average.toFixed(3));
        }
        voiceFrameRef.current = window.requestAnimationFrame(draw);
      };

      draw();
    } catch (visualizerError) {
      console.warn("Audio-reactive visualizer unavailable; using speaking animation.", visualizerError);
      stopVoiceVisualizer();
    }
  }

  function clearBotAudio(preserveAudioContext = false) {
    stopVoiceVisualizer(preserveAudioContext);
    const audio = botAudioRef.current;
    if (audio) {
      audio.pause();
      audio.srcObject = null;
    }
  }

  function stopPhoneCheck(silent = false) {
    phoneDetectionActiveRef.current = false;
    if (phoneDetectionFrameRef.current !== null) {
      window.cancelAnimationFrame(phoneDetectionFrameRef.current);
      phoneDetectionFrameRef.current = null;
    }
    phoneDetectionBusyRef.current = false;
    phoneHitCountRef.current = 0;
    phoneClearCountRef.current = 0;

    const stream = phoneStreamRef.current;
    if (stream) {
      stream.getTracks().forEach((track) => track.stop());
      phoneStreamRef.current = null;
    }
    const video = phoneVideoRef.current;
    if (video) {
      video.pause();
      video.srcObject = null;
    }

    const detector = phoneDetectorRef.current;
    phoneDetectorRef.current = null;
    detector?.dispose?.();
    if (!silent) {
      setPhoneConfidence(null);
      setPhoneDetectionSummary("Camera check is off.");
      setPhoneCheckStatus("off");
      setPhoneCheckMessage("Camera check is off. No video was saved or uploaded.");
    }
  }

  function dismissPhoneWarning() {
    setPhoneWarningNotice(null);
    if (phoneWarningTimerRef.current) {
      window.clearTimeout(phoneWarningTimerRef.current);
      phoneWarningTimerRef.current = null;
    }
  }

  function resetPhoneWarnings() {
    phoneWarningCountRef.current = 0;
    phoneNextWarningAtRef.current = 0;
    phoneEnforcementPausedRef.current = false;
    phonePauseTriggeredRef.current = false;
    setPhoneWarningCount(0);
    setPhoneWarningNotice(null);
    setPhoneEnforcementPaused(false);
    if (phoneWarningTimerRef.current) {
      window.clearTimeout(phoneWarningTimerRef.current);
      phoneWarningTimerRef.current = null;
    }
  }

  function issuePhoneWarning(timestamp) {
    const nextCount = Math.min(phoneWarningCountRef.current + 1, 3);
    phoneWarningCountRef.current = nextCount;
    setPhoneWarningCount(nextCount);
    phoneNextWarningAtRef.current = timestamp + 5200;

    const isFinalWarning = nextCount >= 3;
    const noticeId = `${Date.now()}-${nextCount}`;
    setPhoneWarningNotice({
      id: noticeId,
      count: nextCount,
      final: isFinalWarning,
      title: isFinalWarning ? "Interview temporarily paused" : "Please put your phone away",
      message: isFinalWarning
        ? "This is warning 3 of 3. The voice interview has been paused. Put your phone away and wait until the camera view is clear before reconnecting. Your saved interview answers are safe."
        : `Please do not use your phone during the interview. Put it away and keep your hands free. Warning ${nextCount} of 3.`,
    });

    if (phoneWarningTimerRef.current) {
      window.clearTimeout(phoneWarningTimerRef.current);
      phoneWarningTimerRef.current = null;
    }

    if (isFinalWarning) {
      phoneEnforcementPausedRef.current = true;
      setPhoneEnforcementPaused(true);
      setPhoneCheckMessage("Three phone-visibility warnings reached. Voice is paused until the camera view is clear.");
      void pauseVoiceAfterPhoneDetection();
    } else {
      // The popup is shown only in this candidate's browser; it is never sent
      // to Pipecat, Groq, the transcript, or the evaluation service.
      phoneWarningTimerRef.current = window.setTimeout(() => {
        setPhoneWarningNotice((current) => current?.id === noticeId ? null : current);
        phoneWarningTimerRef.current = null;
      }, 4600);
      setPhoneCheckMessage(`Warning ${nextCount} of 3 shown. A third warning pauses the voice interview.`);
    }
  }

  async function pauseVoiceAfterPhoneDetection() {
    if (phonePauseTriggeredRef.current) return;
    phonePauseTriggeredRef.current = true;
    phoneEnforcementPausedRef.current = true;
    setPhoneEnforcementPaused(true);

    const client = clientRef.current;
    if (!client) {
      setStatus("Voice paused after three phone-visibility warnings. Wait for a clear camera view before reconnecting.");
      return;
    }

    setStatus("Pausing voice after three phone-visibility warnings...");
    try {
      await client.disconnect();
    } catch (disconnectError) {
      console.warn("Could not pause the voice connection:", disconnectError);
    } finally {
      if (clientRef.current === client) clientRef.current = null;
      clearBotAudio();
      setIsConnected(false);
      setIsBotSpeaking(false);
      setStatus("Voice paused after three phone-visibility warnings. Remove the phone and wait for a clear camera scan before reconnecting.");
    }
  }

  async function startPhoneCheck() {
    if (phoneDetectionActiveRef.current || phoneCheckStatus === "loading") return;
    if (!navigator.mediaDevices?.getUserMedia) {
      setPhoneCheckStatus("error");
      setPhoneCheckMessage("Camera access is unavailable in this browser or context.");
      return;
    }

    setPhoneCheckStatus("requesting");
    setPhoneConfidence(null);
    setPhoneDetectionSummary("Camera is preparing the local scan...");
    setPhoneCheckMessage("Waiting for your camera permission...");

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: {
          facingMode: "user",
          width: { ideal: 640 },
          height: { ideal: 480 },
        },
      });
      phoneStreamRef.current = stream;

      const video = phoneVideoRef.current;
      if (!video) throw new Error("The camera preview is not available.");
      video.srcObject = stream;
      await video.play();

      setPhoneCheckStatus("loading");
      setPhoneCheckMessage("Loading the on-device object detector...");

      // TensorFlow.js runs inference in this browser tab. Video frames are not
      // sent to FastAPI, Groq, Pipecat or any remote service.
      const tf = await import("@tensorflow/tfjs");
      await import("@tensorflow/tfjs-backend-webgl");
      await import("@tensorflow/tfjs-backend-cpu");
      const webglReady = await tf.setBackend("webgl").catch(() => false);
      if (!webglReady) await tf.setBackend("cpu");
      await tf.ready();
      const cocoModule = await import("@tensorflow-models/coco-ssd");
      const cocoSsd = cocoModule.default || cocoModule;
      // Use the more accurate MobileNet V1 backbone instead of the tiny Lite
      // model. This costs more browser compute but is better suited to small
      // objects such as a phone held at arm's length.
      const model = await cocoSsd.load({ base: "mobilenet_v1" });

      if (!phoneStreamRef.current) {
        model.dispose?.();
        return;
      }

      phoneDetectorRef.current = model;
      phoneDetectionActiveRef.current = true;
      phoneLastDetectionAtRef.current = 0;
      phoneHitCountRef.current = 0;
      phoneClearCountRef.current = 0;
      setPhoneCheckStatus("monitoring");
      setPhoneDetectionSummary("Local camera scan active.");
      setPhoneCheckMessage("Camera check is active on this device. Three repeated phone alerts pause the voice interview.");

      const detectFrame = async (timestamp) => {
        if (!phoneDetectionActiveRef.current) return;
        const currentVideo = phoneVideoRef.current;
        const currentModel = phoneDetectorRef.current;

        if (
          currentVideo && currentModel &&
          currentVideo.readyState >= 2 &&
          currentVideo.videoWidth > 0 && currentVideo.videoHeight > 0 &&
          !phoneDetectionBusyRef.current &&
          timestamp - phoneLastDetectionAtRef.current >= 650
        ) {
          phoneLastDetectionAtRef.current = timestamp;
          phoneDetectionBusyRef.current = true;
          try {
            // Lower the proposal threshold so small/partially occluded phones
            // are surfaced for UI review. A repeated-frame gate limits noise.
            const predictions = await currentModel.detect(currentVideo, 20, 0.20);
            const phonePrediction = predictions
              .filter((item) => item.class.toLowerCase() === "cell phone")
              .sort((a, b) => b.score - a.score)[0];

            if (phonePrediction && phonePrediction.score >= 0.32) {
              phoneHitCountRef.current += 1;
              phoneClearCountRef.current = 0;
              setPhoneConfidence(Math.round(phonePrediction.score * 100));

              // Count a warning only after repeated frame detections. Warnings
              // are separated by a cooldown, not counted on every video frame.
              if (phoneHitCountRef.current >= 2) {
                setPhoneCheckStatus("possible");
                if (phoneWarningCountRef.current < 3) {
                  if (timestamp >= phoneNextWarningAtRef.current) {
                    issuePhoneWarning(timestamp);
                  }
                } else if (!phoneEnforcementPausedRef.current) {
                  // Once the three-warning limit has been reached, another
                  // detected phone pauses voice again until the view is clear.
                  phoneEnforcementPausedRef.current = true;
                  setPhoneEnforcementPaused(true);
                  setPhoneWarningNotice({
                    id: `${Date.now()}-repeat`,
                    count: 3,
                    final: true,
                    title: "Phone detected again",
                    message: "The voice interview has been paused again. Remove the phone from view and wait for a clear camera scan before reconnecting.",
                  });
                  void pauseVoiceAfterPhoneDetection();
                }
              }
            } else {
              phoneClearCountRef.current += 1;
              phoneHitCountRef.current = Math.max(0, phoneHitCountRef.current - 1);
              if (phoneClearCountRef.current >= 3) {
                setPhoneConfidence(null);
                setPhoneCheckStatus("monitoring");
                phonePauseTriggeredRef.current = false;
                if (phoneEnforcementPausedRef.current) {
                  phoneEnforcementPausedRef.current = false;
                  setPhoneEnforcementPaused(false);
                  setPhoneCheckMessage("Camera view is clear. You may reconnect to continue your saved interview.");
                } else {
                  setPhoneCheckMessage("No phone-like object detected in the latest camera frames. This check can still miss phones or produce false positives.");
                }
              }
            }
          } catch (detectionError) {
            console.warn("Local phone object detection failed:", detectionError);
            setPhoneCheckStatus("error");
            setPhoneCheckMessage("The local detector stopped. You can turn the camera check off and continue the interview.");
            stopPhoneCheck(true);
            setPhoneCheckStatus("error");
            return;
          } finally {
            phoneDetectionBusyRef.current = false;
          }
        } else if (currentVideo && currentVideo.readyState >= 2 && !currentVideo.videoWidth) {
          setPhoneDetectionSummary("Camera is streaming but has no decoded video frame yet.");
        }

        if (phoneDetectionActiveRef.current) {
          phoneDetectionFrameRef.current = window.requestAnimationFrame(detectFrame);
        }
      };

      phoneDetectionFrameRef.current = window.requestAnimationFrame(detectFrame);
    } catch (cameraError) {
      console.error("Optional phone check could not start:", cameraError);
      stopPhoneCheck(true);
      setPhoneCheckStatus("error");
      setPhoneCheckMessage(
        cameraError?.name === "NotAllowedError"
          ? "Camera permission was not granted. The interview can continue without this optional check."
          : getReadableError(cameraError)
      );
    }
  }

  async function generateLiveEvaluation(sessionId, answeredCount) {
    if (liveEvaluationInFlightRef.current || !sessionId) return;
    liveEvaluationInFlightRef.current = true;
    setReportStatus("updating-live");
    setReportError("");

    try {
      const response = await fetch(
        `${API_BASE_URL}/interviews/${sessionId}/live-evaluation`,
        { method: "POST" }
      );
      const data = await readResponse(response, "Updating live performance report");
      if (
        sessionId !== activeSessionIdRef.current ||
        finalEvaluationInFlightRef.current ||
        finalReportReadyRef.current
      ) return;
      setLiveReport(data.report || null);
      lastLiveEvaluationCountRef.current = Number(data.questions_answered || answeredCount);
      setReportStatus("live-ready");
    } catch (err) {
      const message = getReadableError(err);
      // A just-saved response may not be visible in the next poll yet; do not
      // surface a scary error for that short race. The next poll can retry.
      console.warn("Live evaluation update failed:", message);
      // Avoid retrying the same failed model evaluation every four-second
      // status poll. A later saved answer will trigger the next live snapshot.
      lastLiveEvaluationCountRef.current = Math.max(
        lastLiveEvaluationCountRef.current,
        Number(answeredCount || 0)
      );
      setReportError(message);
      setReportStatus("live-unavailable");
    } finally {
      if (activeSessionIdRef.current === sessionId) {
        liveEvaluationInFlightRef.current = false;
      }
    }
  }

  async function downloadFinalReport(sessionId = currentSessionId) {
    if (!sessionId || isDownloadingReport) return;
    setIsDownloadingReport(true);
    setReportError("");

    try {
      const response = await fetch(`${API_BASE_URL}/interviews/${sessionId}/report.pdf`);
      if (!response.ok) {
        const text = await response.text();
        let detail = text;
        try { detail = JSON.parse(text).detail || text; } catch { /* keep raw response */ }
        throw new Error(detail || `Report download failed (${response.status}).`);
      }

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `interview-coach-report-${new Date().toISOString().slice(0, 10)}.pdf`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 5000);
    } catch (err) {
      setReportError(getReadableError(err));
    } finally {
      setIsDownloadingReport(false);
    }
  }

  async function ensureFinalEvaluation(sessionId) {
    if (!sessionId || finalEvaluationInFlightRef.current || finalReportReadyRef.current) return;
    finalEvaluationInFlightRef.current = true;
    setReportStatus("generating-final");
    setReportError("");

    try {
      const response = await fetch(`${API_BASE_URL}/interviews/${sessionId}/evaluate`, {
        method: "POST",
      });
      const data = await readResponse(response, "Generating final interview report");
      if (sessionId !== activeSessionIdRef.current) return;
      setFinalReport(data.report || null);
      setLiveReport(data.report || null);
      setReportStatus("final-ready");
      finalReportReadyRef.current = true;

      // Try automatic delivery once; the visible download button remains as
      // a reliable fallback if the browser blocks a background download.
      if (!autoDownloadAttemptedRef.current) {
        autoDownloadAttemptedRef.current = true;
        await downloadFinalReport(sessionId);
      }
    } catch (err) {
      const message = getReadableError(err);
      setReportError(message);
      setReportStatus("final-unavailable");
      console.error("Final interview evaluation failed:", message);
    } finally {
      if (activeSessionIdRef.current === sessionId) {
        finalEvaluationInFlightRef.current = false;
      }
    }
  }

  // Coalesce rapid word/token events into one visual update per animation frame.
  // This keeps the transcript smooth without delaying the actual voice pipeline.
  function queueSubtitleRender(nextText) {
    pendingSubtitleRef.current = nextText;
    if (subtitleFrameRef.current !== null) return;

    subtitleFrameRef.current = window.requestAnimationFrame(() => {
      subtitleFrameRef.current = null;
      const latestText = pendingSubtitleRef.current;
      setBotSubtitle((currentText) =>
        currentText === latestText ? currentText : latestText
      );
    });
  }

  function resetBotSpeechState() {
    if (subtitleFrameRef.current !== null) {
      window.cancelAnimationFrame(subtitleFrameRef.current);
      subtitleFrameRef.current = null;
    }

    pendingSubtitleRef.current = "";
    botSubtitleRef.current = "";
    setBotSubtitle("");
    setIsTranscriptExpanded(false);
    setCurrentQuestion("");
    setCurrentQuestionIsFollowUp(false);
    setFollowUpQuestions([]);
    lastFollowUpQuestionRef.current = "";
    currentQuestionRef.current = "";
    lastCountedQuestionRef.current = "";
    setQuestionCount(0);
    lastBotSegmentRef.current = null;
  }

  function getReadableError(message) {
    if (message instanceof Error) return message.message;
    if (typeof message === "string") return message;
    if (message && typeof message === "object") {
      return (
        message.message ||
        message.error?.message ||
        message.detail ||
        JSON.stringify(message)
      );
    }
    return "An unexpected error occurred.";
  }


  function rememberQuestionFromSpeech(spokenText, allowSentenceFallback = false) {
    if (typeof spokenText !== "string") return;
    const cleaned = spokenText.replace(/\s+/g, " ").trim();
    if (!cleaned) return;

    // Only promote a question once its sentence-ending question mark arrives.
    // Token-by-token partial phrases are kept in the transcript, not repeatedly
    // animated/replaced in the large question panel.
    const punctuatedQuestions = cleaned.match(/[^.!?]{5,280}\?/g) || [];
    let candidate = punctuatedQuestions.length
      ? punctuatedQuestions[punctuatedQuestions.length - 1].trim()
      : "";

    // Some speech segments omit punctuation. Use their final sentence as a
    // fallback only for sentence-level/final output events, never for each token.
    if (!candidate && allowSentenceFallback) {
      const lastSentence =
        cleaned.split(/[.!?]\s+/).filter(Boolean).pop()?.trim() || "";
      const soundsLikeQuestion =
        /^(tell me|walk me|describe|explain|what|why|how|when|where|which|who|can you|could you|would you|have you|do you|share|give me an example)/i.test(
          lastSentence
        );
      if (soundsLikeQuestion && lastSentence.length >= 12) {
        candidate = lastSentence;
      }
    }

    candidate = candidate.replace(/^[-–—\s]+/, "").trim();
    if (candidate.length > 280) {
      candidate = `${candidate.slice(0, 277).trimEnd()}…`;
    }

    if (!candidate || candidate === currentQuestionRef.current) return;

    const isFollowUpPrompt = /\bfollow[- ]?up\b/i.test(cleaned);
    candidate = candidate.replace(/^follow[- ]?up question[:.\s-]*/i, "").trim();
    if (!candidate) return;

    currentQuestionRef.current = candidate;
    setCurrentQuestion(candidate);
    setCurrentQuestionIsFollowUp(isFollowUpPrompt);
    if (isFollowUpPrompt && candidate !== lastFollowUpQuestionRef.current) {
      lastFollowUpQuestionRef.current = candidate;
      setFollowUpQuestions((items) => [
        ...items,
        { question: candidate, question_number: Math.max(1, questionCount) },
      ]);
    }

    // Follow-up probes deepen the current base question; they do not consume
    // one of the eight planned interview slots.
    if (!isFollowUpPrompt && candidate !== lastCountedQuestionRef.current) {
      lastCountedQuestionRef.current = candidate;
      setQuestionCount((count) => Math.min(count + 1, 8));
    }
  }

  function handleBotOutput(data) {
    if (!data || typeof data !== "object") return;

    const willBeSpoken =
      data.will_be_spoken ?? data.willBeSpoken ?? data.spoken;
    if (willBeSpoken === false) return;

    const text = typeof data.text === "string" ? data.text.trim() : "";
    const outputType =
      data.output_type ||
      data.outputType ||
      data.text_type ||
      data.textType ||
      data.aggregated_by ||
      data.aggregatedBy ||
      "";

    const spokenProgress = data.spoken_progress || data.spokenProgress || {};
    const accumulatedText =
      spokenProgress.accumulated_text ?? spokenProgress.accumulatedText;
    const segmentId = data.segment_id ?? data.segmentId;

    if (typeof accumulatedText === "string" && accumulatedText.trim()) {
      if (segmentId !== undefined && segmentId !== null) {
        lastBotSegmentRef.current = segmentId;
      }
      const nextSubtitle = accumulatedText.trim();
      botSubtitleRef.current = nextSubtitle;
      queueSubtitleRender(nextSubtitle);
      rememberQuestionFromSpeech(nextSubtitle, false);
      return;
    }

    if (outputType === "word" || outputType === "token") {
      if (!text) return;

      const isNewSegment =
        segmentId !== undefined &&
        segmentId !== null &&
        segmentId !== lastBotSegmentRef.current;
      let nextSubtitle;

      if (isNewSegment) {
        lastBotSegmentRef.current = segmentId;
        nextSubtitle = text;
      } else {
        nextSubtitle = botSubtitleRef.current
          ? `${botSubtitleRef.current} ${text}`
          : text;
      }

      botSubtitleRef.current = nextSubtitle;
      queueSubtitleRender(nextSubtitle);
      rememberQuestionFromSpeech(nextSubtitle, false);
      return;
    }

    if (text) {
      lastBotSegmentRef.current =
        segmentId !== undefined && segmentId !== null ? segmentId : null;
      botSubtitleRef.current = text;
      queueSubtitleRender(text);
      rememberQuestionFromSpeech(text, true);
    }
  }

  async function readResponse(response, operation) {
    const rawText = await response.text();
    let data;

    try {
      data = rawText ? JSON.parse(rawText) : {};
    } catch {
      throw new Error(`${operation} returned an invalid server response.`);
    }

    if (!response.ok) {
      throw new Error(
        getReadableError(
          data.detail ||
            data.message ||
            data.error ||
            `${operation} failed with status ${response.status}.`
        )
      );
    }
    return data;
  }

  function validateFile(file, label) {
    if (!file) throw new Error(`Please select your ${label}.`);

    const allowedExtensions = [".pdf", ".docx", ".txt"];
    const extension = file.name
      .toLowerCase()
      .slice(file.name.lastIndexOf("."));

    if (!allowedExtensions.includes(extension)) {
      throw new Error(`${label} must be a PDF, DOCX or TXT file.`);
    }
    if (file.size > MAX_FILE_SIZE) {
      throw new Error(`${label} must be smaller than 10 MB.`);
    }
    if (file.size === 0) throw new Error(`${label} is empty.`);
  }

  async function uploadDocument(file, documentType) {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("document_type", documentType);

    const response = await fetch(`${API_BASE_URL}/documents/upload`, {
      method: "POST",
      body: formData,
    });
    const data = await readResponse(response, `Uploading ${documentType}`);

    if (!data.document_id) {
      throw new Error(
        `The server did not return a document ID for ${documentType}.`
      );
    }
    return data.document_id;
  }

  async function connectVoice(sessionId) {
    if (!sessionId) throw new Error("Interview session is missing.");

    if (clientRef.current) {
      await clientRef.current.disconnect().catch(() => {});
      clientRef.current = null;
    }

    clearBotAudio(true);
    setIsBotSpeaking(false);
    lastBotSegmentRef.current = null;
    setStatus("Loading voice services...");

    const [{ PipecatClient }, { SmallWebRTCTransport }] = await Promise.all([
      import("@pipecat-ai/client-js"),
      import("@pipecat-ai/small-webrtc-transport"),
    ]);

    const client = new PipecatClient({
      transport: new SmallWebRTCTransport(),
      enableMic: true,
      enableCam: false,
      callbacks: {
        onConnected: () => {
          setIsConnected(true);
          setStatus("Voice connection established");
        },
        onBotReady: () => {
          setIsConnected(true);
          setStatus("Your AI interviewer is ready");
        },
        onDisconnected: () => {
          setIsConnected(false);
          setIsBotSpeaking(false);
          setStatus("Voice disconnected. You can reconnect.");
          if (clientRef.current === client) clientRef.current = null;
          clearBotAudio();
        },
        onTransportStateChanged: (state) => {
          setStatus(`Voice connection: ${state}`);
        },
        onBotOutput: (data) => handleBotOutput(data),
        onBotStartedSpeaking: () => setIsBotSpeaking(true),
        onBotStoppedSpeaking: () => setIsBotSpeaking(false),
        onBotInterrupted: () => setIsBotSpeaking(false),
        onTrackStarted: (track, participant) => {
          if (track.kind !== "audio" || participant?.local) return;
          const audio = botAudioRef.current;
          if (!audio) return;

          audio.srcObject = new MediaStream([track]);
          startVoiceVisualizer(track);
          audio.play().catch((playError) => {
            console.warn("Audio playback needs interaction:", playError);
            setStatus("Connected. Click the page to enable audio playback.");
          });
        },
        onError: (message) => {
          const readableError = getReadableError(message);
          console.error("Pipecat client error:", message);
          setError(readableError);
        },
      },
    });

    clientRef.current = client;

    try {
      await client.startBotAndConnect({
        endpoint: PIPECAT_START_URL,
        requestData: {
          transport: "webrtc",
          enableDefaultIceServers: true,
          body: { interview_session_id: sessionId },
        },
      });
      setIsConnected(true);
      setStatus("Your AI interviewer is ready");
    } catch (connectionError) {
      if (clientRef.current === client) clientRef.current = null;
      await client.disconnect().catch(() => {});
      clearBotAudio();
      setIsConnected(false);
      setIsBotSpeaking(false);
      throw connectionError;
    }
  }

  async function startInterview() {
    if (isBusy || isConnected || currentSessionId) return;
    setError("");

    let createdSessionId = null;

    try {
      validateFile(resumeFile, "resume");
      validateFile(jobDescriptionFile, "job description");
      if (!targetRole.trim()) {
        throw new Error("Please enter the job role you are preparing for.");
      }

      await primeVoiceAudioContext();
      resetPhoneWarnings();

      setShowEncouragement(true);
      if (encouragementTimerRef.current) {
        window.clearTimeout(encouragementTimerRef.current);
      }
      encouragementTimerRef.current = window.setTimeout(() => {
        setShowEncouragement(false);
      }, 3600);

      setIsBusy(true);
      setProgress(5);
      setStatus("Preparing your documents...");
      resetBotSpeechState();
      setInterviewSnapshot(null);
      setLiveReport(null);
      setFinalReport(null);
      setReportStatus("waiting");
      setReportError("");
      setIsDownloadingReport(false);
      lastLiveEvaluationCountRef.current = 0;
      liveEvaluationInFlightRef.current = false;
      finalEvaluationInFlightRef.current = false;
      finalReportReadyRef.current = false;
      autoDownloadAttemptedRef.current = false;

      let resumeId = resumeDocumentId;
      if (!resumeId) {
        setStatus("Uploading your resume...");
        resumeId = await uploadDocument(resumeFile, "resume");
        setResumeDocumentId(resumeId);
      }
      setProgress(25);

      let jobDescriptionId = jobDescriptionDocumentId;
      if (!jobDescriptionId) {
        setStatus("Uploading your job description...");
        jobDescriptionId = await uploadDocument(
          jobDescriptionFile,
          "job_description"
        );
        setJobDescriptionDocumentId(jobDescriptionId);
      }

      setProgress(45);
      setStatus("Analyzing documents and generating personalized questions...");

      const response = await fetch(`${API_BASE_URL}/interviews/start`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          target_role: targetRole.trim(),
          resume_document_id: resumeId,
          job_description_document_id: jobDescriptionId,
        }),
      });

      const interview = await readResponse(response, "Creating your interview");
      if (!interview.success || !interview.session_id) {
        throw new Error("The server could not create your interview session.");
      }

      createdSessionId = interview.session_id;
      activeSessionIdRef.current = createdSessionId;
      setCurrentSessionId(createdSessionId);
      setProgress(70);
      setStatus("Questions generated. Connecting your microphone...");
      await connectVoice(createdSessionId);

      setProgress(100);
      setStatus("Your interview is live. You can start speaking.");
    } catch (err) {
      console.error("Start interview failed:", err);
      setError(getReadableError(err));

      if (createdSessionId) {
        setCurrentSessionId(createdSessionId);
        setStatus(
          "Your interview was created, but voice connection failed. Try reconnecting."
        );
      } else {
        setStatus("Could not start the interview.");
      }
    } finally {
      setIsBusy(false);
    }
  }

  async function retryConnection() {
    if (
      !currentSessionId ||
      isBusy ||
      isConnected ||
      isInterviewCompleted ||
      isInterviewEnded
    ) {
      return;
    }
    if (phoneEnforcementPausedRef.current) {
      setStatus("Remove the phone-like object and wait for three clear camera frames before reconnecting.");
      return;
    }

    setError("");
    setIsBusy(true);
    setStatus("Reconnecting to your interview...");

    try {
      await connectVoice(currentSessionId);
      setProgress(100);
      setStatus("Your interview is live. You can speak now.");
    } catch (err) {
      console.error("Reconnect failed:", err);
      setError(getReadableError(err));
      setStatus("Could not reconnect to the interview.");
    } finally {
      setIsBusy(false);
    }
  }

  async function disconnectInterview() {
    const client = clientRef.current;
    if (!client) return;

    setIsBusy(true);
    setStatus("Disconnecting voice...");

    try {
      await client.disconnect();
    } catch (err) {
      console.error("Disconnect failed:", err);
      setError(getReadableError(err));
    } finally {
      clientRef.current = null;
      clearBotAudio();
      setIsConnected(false);
      setIsBotSpeaking(false);
      setIsBusy(false);
      setStatus("Voice disconnected. Your interview is still saved.");
    }
  }

  async function endInterview() {
    if (!currentSessionId || isBusy) return;

    const confirmed = window.confirm(
      "Are you sure you want to end this interview now?"
    );
    if (!confirmed) return;

    setIsBusy(true);
    setError("");
    setStatus("Ending your interview...");

    try {
      const response = await fetch(
        `${API_BASE_URL}/interviews/${currentSessionId}/end`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ reason: "candidate_requested" }),
        }
      );

      await readResponse(response, "Ending interview");
      const snapshotResponse = await fetch(`${API_BASE_URL}/interviews/${currentSessionId}`);
      if (snapshotResponse.ok) {
        setInterviewSnapshot(await snapshotResponse.json());
      }
      const client = clientRef.current;
      if (client) await client.disconnect().catch(() => {});

      clientRef.current = null;
      clearBotAudio();
      setIsConnected(false);
      setIsBotSpeaking(false);
      setIsInterviewEnded(true);
      stopPhoneCheck();
      setStatus("Your interview has ended.");
      ensureFinalEvaluation(currentSessionId);
    } catch (err) {
      console.error("End interview failed:", err);
      setError(getReadableError(err));
      setStatus("Could not end the interview.");
    } finally {
      setIsBusy(false);
    }
  }

  async function startNewInterview() {
    // The old client can remain referenced briefly after an automatic finish.
    // Disconnect it here instead of silently ignoring the first click.
    if (isBusy || sessionResetRef.current) return;

    sessionResetRef.current = true;
    setIsBusy(true);
    setError("");
    setStatus("Closing the previous session...");

    const previousClient = clientRef.current;
    clientRef.current = null;

    try {
      if (previousClient) {
        await previousClient.disconnect().catch((disconnectError) => {
          console.warn("Previous voice session was already disconnected:", disconnectError);
        });
      }
    } finally {
      clearBotAudio();
      stopPhoneCheck();
      resetPhoneWarnings();
      activeSessionIdRef.current = null;
      setCurrentSessionId(null);
      setTargetRole("");
      setResumeFile(null);
      setJobDescriptionFile(null);
      setResumeDocumentId(null);
      setJobDescriptionDocumentId(null);
      setIsConnected(false);
      setIsBotSpeaking(false);
      setIsInterviewCompleted(false);
      setIsInterviewEnded(false);
      resetBotSpeechState();
      setInterviewSnapshot(null);
      setLiveReport(null);
      setFinalReport(null);
      setReportStatus("waiting");
      setReportError("");
      setIsDownloadingReport(false);
      lastLiveEvaluationCountRef.current = 0;
      liveEvaluationInFlightRef.current = false;
      finalEvaluationInFlightRef.current = false;
      finalReportReadyRef.current = false;
      autoDownloadAttemptedRef.current = false;
      setProgress(0);
      setError("");
      setStatus("Ready to begin");
      setActiveSection("interview");
      setIsBusy(false);
      sessionResetRef.current = false;

      // Keep the setup form in view after the previous live session is cleared.
      window.requestAnimationFrame(() => {
        document.getElementById("interview")?.scrollIntoView({
          behavior: "smooth",
          block: "start",
        });
      });
    }
  }

  const isSessionFinished = isInterviewCompleted || isInterviewEnded;
  const interviewStage =
    questionCount === 0
      ? {
          title: "Your interview is ready",
          description: "Your first question will appear here when the interviewer begins.",
          shortLabel: "GETTING READY",
        }
      : questionCount <= 3
        ? {
            title: "Your experience",
            description: "Three questions about your background, projects and decisions.",
            shortLabel: "RESUME DEEP-DIVE",
          }
        : questionCount <= 6
          ? {
              title: "Your role-specific skills",
              description: "Three questions exploring the skills this role calls for.",
              shortLabel: "ROLE MASTERY",
            }
          : {
              title: "Connect your experience to the role",
              description: "Two questions linking your background to this opportunity.",
              shortLabel: "ROLE ALIGNMENT",
            };

  const sessionQuestions = Array.isArray(interviewSnapshot?.questions)
    ? interviewSnapshot.questions
    : [];
  const sessionAnswers = Array.isArray(interviewSnapshot?.answers)
    ? interviewSnapshot.answers
    : [];
  const visibleQuestionCount = Math.min(
    sessionQuestions.length,
    Math.max(questionCount, Number(interviewSnapshot?.questions_processed || 0))
  );
  const answeredCountForReport = Number(
    liveReport?.questions_answered ?? interviewSnapshot?.answers_saved ?? 0
  );
  const isReportPartial =
    liveReport?.evaluation_scope === "partial" ||
    (liveReport && liveReport.questions_answered < liveReport.questions_total);

  function goToInterview() {
    goToSlide("interview");
  }

  function goToSlide(sectionId) {
    const section = document.getElementById(sectionId);
    if (section) {
      section.scrollIntoView({ behavior: "smooth", block: "start" });
      setActiveSection(sectionId);
    }
  }

  return (
    <main className="site-shell" id="top">
      <div className="cursor-tracker" ref={cursorTrackerRef} aria-hidden="true" />

      {showQuestionRain && (
        <div className="question-rain-overlay" aria-hidden="true">
          {questionRainItems.map((item, index) => (
            <span
              key={item.id}
              className={`question-rain-card question-rain-${item.tone}`}
              style={{
                left: item.left,
                animationDelay: item.delay,
                animationDuration: item.duration,
                "--rain-drift": item.drift,
                "--rain-tilt": item.tilt,
              }}
            >
              <i>Q{String(index + 1).padStart(2, "0")}</i>
              <span>{item.text}</span>
            </span>
          ))}
        </div>
      )}

      {showEncouragement && (
        <div className="encouragement-toast" role="status" aria-live="polite">
          <span className="encouragement-spark">✳</span>
          <span className="encouragement-message">
            <small>TAKE A BREATH. TRUST YOUR PREPARATION.</small>
            <strong>YOU’VE GOT THIS.</strong>
          </span>
          <span className="encouragement-spark">✳</span>
        </div>
      )}

      {phoneWarningNotice && (
        <div className={`phone-warning-overlay ${phoneWarningNotice.final ? "is-final" : ""}`}>
          <section
            className={`phone-warning-popup ${phoneWarningNotice.final ? "phone-warning-final" : ""}`}
            role="alertdialog"
            aria-modal={phoneWarningNotice.final ? "true" : "false"}
            aria-labelledby="phone-warning-title"
            aria-describedby="phone-warning-description"
          >
            <button className="phone-warning-close" type="button" onClick={dismissPhoneWarning} aria-label="Dismiss phone warning">×</button>
            <div className="phone-warning-topline">
              <span className="phone-warning-icon">!</span>
              <span>INTERVIEW INTEGRITY REMINDER</span>
              <strong>WARNING {phoneWarningNotice.count} / 3</strong>
            </div>
            <h2 id="phone-warning-title">{phoneWarningNotice.title}</h2>
            <p id="phone-warning-description">{phoneWarningNotice.message}</p>
            <div className="phone-warning-progress" aria-label={`${phoneWarningNotice.count} of 3 warnings`}>
              {[1, 2, 3].map((item) => (
                <span key={item} className={item <= phoneWarningNotice.count ? "is-active" : ""} />
              ))}
            </div>
            <button className="phone-warning-acknowledge" type="button" onClick={dismissPhoneWarning}>
              {phoneWarningNotice.final ? "I UNDERSTAND" : "OK, I’LL PUT IT AWAY"}
            </button>
            <small className="phone-warning-footnote">This is an automated camera alert and may be mistaken. It is not included in your answer score.</small>
          </section>
        </div>
      )}

      <nav className="topbar intro-nav" aria-label="Main navigation">
        <a className="brand" href="#home" onClick={(event) => { event.preventDefault(); goToSlide("home"); }} aria-label="Interview Coach home">
          <span className="brand-mark">IC<span>.</span></span>
          <span className="brand-wordmark">INTERVIEW<span>COACH</span></span>
        </a>

        <div className="section-nav scroll-nav" aria-label="Page sections">
          <button className={`section-nav-item ${activeSection === "home" ? "is-active" : ""}`} onClick={() => goToSlide("home")}>
            <span>01</span> HOME
          </button>
          <button className={`section-nav-item ${activeSection === "growth" ? "is-active" : ""}`} onClick={() => goToSlide("growth")}>
            <span>02</span> GROWTH
          </button>
          <button className={`section-nav-item ${activeSection === "interview" ? "is-active" : ""}`} onClick={() => goToSlide("interview")}>
            <span>03</span> INTERVIEW
          </button>
        </div>

        <div className="topbar-right">
          <span className={`nav-status ${isConnected ? "nav-status-live" : ""}`}>
            <i />
            {currentSessionId ? (isSessionFinished ? "SESSION CLOSED" : isConnected ? "LIVE SESSION" : "SESSION READY") : "READY WHEN YOU ARE"}
          </span>
          <span className="topbar-index">SCROLL TO EXPLORE</span>
        </div>
      </nav>

      <div className="page-content">
      <section className="home-section scroll-section" id="home" data-page-section>

          <section className="hero intro-hero hero-setup home-hero">
            <div className="hero-copy">
              <div className="eyebrow"><span /> YOUR NEXT CHAPTER STARTS WITH ONE STEP</div>
              <h1>
                DON’T JUST<br />
                PREPARE. <em>PERFORM.</em>
              </h1>
              <p className="hero-description">
                Real practice. Your own voice. A little more confidence every time.
              </p>
              <div className="hero-actions">
                <button className="primary-button hero-start-button" onClick={goToInterview}>
                  {currentSessionId ? "RETURN TO YOUR INTERVIEW" : "PREPARE FOR YOUR INTERVIEW"}
                  <span className="button-arrow">↗</span>
                </button>
                <button className="text-link-button" onClick={() => goToSlide("growth")}>
                  A NOTE FOR YOUR JOURNEY <span>↗</span>
                </button>
              </div>
              <div className="hero-footline">
                <span>ONE QUESTION AT A TIME</span>
                <b>✳</b>
                <span>ONE STEP AT A TIME</span>
              </div>
            </div>

            <div className="hero-art" aria-hidden="true">
              <div className="art-topline"><span>INTERVIEW / INTELLIGENCE</span><span>MADE FOR YOUR NEXT MOVE</span></div>
              <div className="art-core">
                <div className="art-disc art-disc-back" />
                <div className="art-disc art-disc-front"><span>AI</span></div>
                <div className="art-orbit orbit-one" />
                <div className="art-orbit orbit-two" />
                <div className="art-spark spark-one">✳</div>
                <div className="art-spark spark-two">✳</div>
                <div className="art-wave">
                  {[18, 31, 47, 27, 58, 76, 42, 64, 88, 53, 34, 70, 46, 25, 57, 37, 20].map((height, index) => (
                    <i key={index} style={{ height: `${height}%` }} />
                  ))}
                </div>
              </div>
              <div className="art-bottomline"><span>LESS GUESSWORK.</span><strong>MORE YOU.</strong></div>
              <div className="art-stamp">PRACTICE<br />MAKES<br /><b>PROGRESS</b></div>
            </div>
            <div className="hero-corner-note">01 — YOUR NEXT CHAPTER</div>
          </section>

          <div className="home-mantra">
            <span>YOU DON’T HAVE TO BE PERFECT.</span>
            <b>✳</b>
            <span>YOU JUST HAVE TO BEGIN.</span>
            <b>✳</b>
            <span>THEN KEEP GOING.</span>
          </div>

          <section className="home-bottom-row">
            <div className="home-bottom-copy">
              <span className="tiny-index">A BETTER WAY TO PREPARE</span>
              <p>Practise with questions shaped around <strong>your experience</strong> and the <strong>role you want.</strong></p>
            </div>
            <button className="round-next-button" onClick={() => goToSlide("growth")} aria-label="Continue to growth section">↘</button>
          </section>
      </section>

          <section className="growth-section scroll-section" id="growth" data-page-section>
            <div className="growth-heading">
              <div>
                <span className="section-kicker">02 — THE MINDSET</span>
                <h2>KEEP GOING.<br /><em>IT ADDS UP.</em></h2>
              </div>
              <p>A shortcut can get you somewhere quickly. It cannot give you the experience, judgement and confidence you build by showing up again and again.</p>
            </div>

            <div className="growth-grid">
              <section className="ladder-story-card" aria-label="An animated illustration showing a person climbing steadily while a shortcut attempt falls behind.">
                <div className="story-card-heading"><span>THE LONG WAY / THE RIGHT WAY</span><span>✳ 01</span></div>
                <svg className="ladder-story-svg" viewBox="0 0 720 430" role="img" aria-labelledby="ladderTitle ladderDesc">
                  <title id="ladderTitle">The work that gets you there</title>
                  <desc id="ladderDesc">A person steadily climbs a ladder marked show up, practise, learn, repeat and grow. A second person tries to leap along a shortcut, loses their footing and falls back. The steady climber reaches the goal.</desc>
                  <defs>
                    <linearGradient id="ladderGlow" x1="0" x2="1" y1="0" y2="1"><stop offset="0" stopColor="#ffe18a" /><stop offset="1" stopColor="#eba800" /></linearGradient>
                    <linearGradient id="shortcutFade" x1="0" x2="1" y1="0" y2="1"><stop offset="0" stopColor="#e21806" stopOpacity=".95" /><stop offset="1" stopColor="#e21806" stopOpacity=".2" /></linearGradient>
                    <filter id="goalGlow" x="-80%" y="-80%" width="260%" height="260%"><feGaussianBlur stdDeviation="9" result="blur"/><feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
                  </defs>
                  <circle cx="330" cy="178" r="170" fill="#f3cd63" opacity=".19" />
                  <circle cx="330" cy="178" r="124" fill="none" stroke="#d7c6a0" strokeDasharray="3 9" opacity=".7" />
                  <path d="M86 386 H650" stroke="#c9c1b1" strokeWidth="2" />

                  {/* The ladder: every rung represents work that compounds. */}
                  <path d="M142 366 L310 58 M226 389 L394 81" stroke="#171512" strokeWidth="10" strokeLinecap="round" fill="none" />
                  {[0,1,2,3,4,5,6,7].map((step) => {
                    const y = 350 - step * 37;
                    const x = 151 + step * 21;
                    return <path key={step} d={`M${x} ${y} l82 22`} stroke="#171512" strokeWidth="7" strokeLinecap="round" />;
                  })}
                  <g className="ladder-step-labels">
                    <text x="58" y="361">SHOW UP</text>
                    <text x="91" y="322">PRACTISE</text>
                    <text x="112" y="283">LEARN</text>
                    <text x="134" y="244">TRY AGAIN</text>
                    <text x="155" y="205">BUILD SKILL</text>
                    <text x="179" y="166">GROW</text>
                  </g>

                  {/* A direct jump looks fast, but has no structure to hold it. */}
                  <path className="shortcut-route" d="M454 350 C520 290 563 230 555 158" fill="none" stroke="url(#shortcutFade)" strokeWidth="5" strokeLinecap="round" strokeDasharray="8 11" />
                  <path d="M535 147 L575 187 M575 147 L535 187" stroke="#e21806" strokeWidth="8" strokeLinecap="round" />
                  <g className="shortcut-person">
                    <circle cx="492" cy="229" r="12" fill="#e21806" />
                    <path d="M490 242 L486 276 M489 251 L467 263 M489 251 L510 258 M486 276 L466 298 M486 276 L508 296" stroke="#e21806" strokeWidth="8" strokeLinecap="round" fill="none" />
                    <path d="M505 239 l19 -17" stroke="#e21806" strokeWidth="6" strokeLinecap="round" />
                  </g>
                  <g className="shortcut-fail-mark">
                    <path d="M522 316 l24 24 M546 316 l-24 24" stroke="#e21806" strokeWidth="7" strokeLinecap="round" />
                    <text x="555" y="337" className="story-svg-label story-svg-label-red">NO FOUNDATION</text>
                  </g>

                  {/* The climber moves up the ladder in deliberate stages. */}
                  <g className="hardworker">
                    <circle cx="176" cy="276" r="13" fill="#030303" />
                    <path d="M176 290 L180 322 M178 299 L158 312 M178 300 L199 283 M180 322 L161 346 M180 322 L202 340" stroke="#030303" strokeWidth="9" strokeLinecap="round" fill="none" />
                    <path d="M197 281 l12 -12" stroke="#eba800" strokeWidth="7" strokeLinecap="round" />
                    <circle cx="176" cy="276" r="19" fill="none" stroke="#eba800" strokeWidth="2" opacity=".75" />
                  </g>
                  <g className="finish-star" filter="url(#goalGlow)">
                    <path d="M351 22 l12 24 27 4 -20 19 5 27 -24 -13 -24 13 5 -27 -20 -19 27 -4z" fill="url(#ladderGlow)" stroke="#030303" strokeWidth="3" />
                    <path d="M351 100 v29 M329 130 h44" stroke="#030303" strokeWidth="5" strokeLinecap="round" />
                  </g>
                  <g className="goal-label">
                    <rect x="405" y="38" width="174" height="48" rx="2" fill="#030303" />
                    <text x="422" y="58" fill="#eba800">THE GOAL</text>
                    <text x="422" y="73" fill="#fff">EARNED, NOT SKIPPED</text>
                  </g>
                  <text x="57" y="414" className="story-svg-label">EVERY RUNG BUILDS SOMETHING.</text>
                  <text x="486" y="414" className="story-svg-label story-svg-label-red">THE SHORTCUT COLLAPSES.</text>
                </svg>
                <div className="story-card-footer"><strong>YOU CANNOT SKIP THE SKILL-BUILDING.</strong><span>ONE RUNG AT A TIME ↗</span></div>

                <div className="ladder-lesson-strip" aria-label="The steps that build lasting progress">
                  <span><b>01</b> SHOW UP</span><i>→</i>
                  <span><b>02</b> PRACTISE</span><i>→</i>
                  <span><b>03</b> LEARN</span><i>→</i>
                  <span><b>04</b> REPEAT</span><i>→</i>
                  <span><b>05</b> GROW</span>
                </div>
              </section>

              <aside className="motivation-side">
                <div className="motivation-intro">
                  <span className="section-kicker">A FEW WORDS FOR THE JOURNEY</span>
                  <p>For the days when the work feels invisible. Keep going anyway.</p>
                </div>
                <article className="motivation-quote quote-one">
                  <span>01 / BEGIN</span>
                  <p>“You are not behind. You are building the part nobody can take away.”</p>
                  <b>✳</b>
                </article>
                <article className="motivation-quote quote-two">
                  <span>02 / CONTINUE</span>
                  <p>“Every time you practise, you make the next hard thing a little less hard.”</p>
                  <b>✳</b>
                </article>
                <article className="motivation-quote quote-three">
                  <span>03 / TRUST</span>
                  <p>“Do not trade the future you want for the comfort of an easy way out.”</p>
                  <b>✳</b>
                </article>
                <button className="growth-back-button" onClick={goToInterview}>
                  TAKE THE NEXT STEP <span>↗</span>
                </button>
              </aside>
            </div>
          </section>

          <section className="practice-section interview-section scroll-section" id="interview" data-page-section>
            <div className="section-heading-row interview-heading">
              <div>
                <p className="section-kicker">03 — THE PRACTICE ROOM</p>
                <h2>{currentSessionId ? "You’re ready. Be yourself." : "Let’s get you ready."}</h2>
              </div>
              <p className="section-intro-copy">
                {currentSessionId
                  ? "One question at a time. Listen, think, and answer naturally."
                  : "Add your resume and the role details. We’ll take it from there."}
              </p>
            </div>

            {!currentSessionId ? (
              <div className="setup-layout">
                <section className="workspace-card setup-card reveal-on-scroll">
                  <div className="workspace-card-head">
                    <div>
                      <span className="tiny-index">YOUR PERSONAL PRACTICE</span>
                      <h3>Start with your story.</h3>
                      <p>We’ll build your questions around these details.</p>
                    </div>
                    <span className="card-corner-mark">✳</span>
                  </div>

                  <div className="field-group">
                    <label htmlFor="targetRole">THE ROLE YOU’RE GOING FOR</label>
                    <input
                      id="targetRole"
                      type="text"
                      value={targetRole}
                      onChange={(event) => setTargetRole(event.target.value)}
                      placeholder="e.g. Generative AI Engineer"
                      disabled={isBusy}
                    />
                  </div>

                  <div className="upload-grid">
                    <div className="upload-section">
                      <div className="upload-heading">
                        <span className="upload-number">01</span>
                        <div><h4>Your resume</h4><p>Your skills and experience.</p></div>
                      </div>
                      <label className={`file-upload ${resumeFile ? "file-upload-selected" : ""}`} htmlFor="resumeFile">
                        <input
                          id="resumeFile"
                          type="file"
                          accept=".pdf,.docx,.txt"
                          disabled={isBusy}
                          onChange={(event) => {
                            const file = event.target.files?.[0] || null;
                            setResumeFile(file);
                            setResumeDocumentId(null);
                          }}
                        />
                        <span className="file-icon">↑</span>
                        <span className="file-copy">
                          <strong>{resumeFile ? resumeFile.name : "Add your resume"}</strong>
                          <small>PDF, DOCX or TXT · Up to 10 MB</small>
                        </span>
                        <span className="file-action">{resumeFile ? "CHANGE" : "BROWSE ↗"}</span>
                      </label>
                    </div>

                    <div className="upload-section">
                      <div className="upload-heading">
                        <span className="upload-number upload-number-red">02</span>
                        <div><h4>Job description</h4><p>The role’s expectations.</p></div>
                      </div>
                      <label className={`file-upload ${jobDescriptionFile ? "file-upload-selected" : ""}`} htmlFor="jobDescriptionFile">
                        <input
                          id="jobDescriptionFile"
                          type="file"
                          accept=".pdf,.docx,.txt"
                          disabled={isBusy}
                          onChange={(event) => {
                            const file = event.target.files?.[0] || null;
                            setJobDescriptionFile(file);
                            setJobDescriptionDocumentId(null);
                          }}
                        />
                        <span className="file-icon file-icon-red">↑</span>
                        <span className="file-copy">
                          <strong>{jobDescriptionFile ? jobDescriptionFile.name : "Add job description"}</strong>
                          <small>PDF, DOCX or TXT · Up to 10 MB</small>
                        </span>
                        <span className="file-action file-action-red">{jobDescriptionFile ? "CHANGE" : "BROWSE ↗"}</span>
                      </label>
                    </div>
                  </div>

                  {isBusy && (
                    <div className="progress-section">
                      <div className="progress-heading"><span>{status}</span><strong>{progress}%</strong></div>
                      <div className="progress-track"><div className="progress-fill" style={{ width: `${progress}%` }} /></div>
                    </div>
                  )}

                  {error && <div className="error-message" role="alert">{error}</div>}

                  <div className="setup-submit-row">
                    <p><span>↳</span> Your files stay part of this practice flow.</p>
                    <button
                      className="primary-button"
                      onClick={startInterview}
                      disabled={isBusy || !targetRole.trim() || !resumeFile || !jobDescriptionFile}
                    >
                      {isBusy ? "PREPARING YOUR SESSION..." : "START INTERVIEW"}
                      {!isBusy && <span className="button-arrow">↗</span>}
                    </button>
                  </div>
                </section>

                <aside className="setup-aside reveal-on-scroll">
                  <div className="yellow-aside-card interview-aside-card">
                    <div className="aside-card-top"><span>MADE FOR YOU</span><span>✳ 01</span></div>
                    <div className="aside-big-number">08</div>
                    <div className="aside-number-caption">PERSONALIZED QUESTIONS</div>
                    <div className="aside-divider" />
                    <p>Built from your background and the opportunity ahead.</p>
                    <div className="aside-card-bottom"><span>YOUR STORY</span><b>×</b><span>YOUR NEXT ROLE</span></div>
                  </div>
                  <div className="interview-mini-note">
                    <span>✳</span>
                    <p>Take your time. Your goal is progress, not perfection.</p>
                  </div>
                </aside>
              </div>
            ) : (
              <div className="premium-interview-room">
                <div className="interview-room-topline">
                  <div className="interview-room-identity">
                    <span className="interview-room-mark">IC<span>✳</span></span>
                    <div>
                      <span className="tiny-index">PRIVATE PRACTICE ROOM</span>
                      <h3>{targetRole || "Your interview"}</h3>
                    </div>
                  </div>
                  <div className="interview-room-state">
                    <span className={`session-state ${isConnected ? "session-state-live" : isSessionFinished ? "session-state-done" : ""}`}>
                      <i />
                      {isInterviewCompleted ? "COMPLETED" : isInterviewEnded ? "ENDED" : isConnected ? "VOICE CONNECTED" : "VOICE DISCONNECTED"}
                    </span>
                    <span className="interview-room-private">VOICE · PRIVATE SESSION</span>
                  </div>
                </div>

                <section className="interview-journey-strip" aria-label="Interview progress">
                  <div className="journey-stage-copy">
                    <div>
                      <span className="tiny-index">YOUR INTERVIEW PATH</span>
                      <h4>{interviewStage.title}</h4>
                      <p>{interviewStage.description}</p>
                    </div>
                    <div className="journey-question-count">
                      <strong>{String(questionCount).padStart(2, "0")}<i>/08</i></strong>
                      <span>QUESTIONS HEARD</span>
                    </div>
                  </div>
                  <div className="journey-segments" role="img" aria-label={`${questionCount} of 8 questions detected from the interviewer's speech`}>
                    {Array.from({ length: 8 }, (_, index) => (
                      <span
                        key={index}
                        className={`journey-segment ${questionCount > index ? "is-reached" : ""} ${questionCount === index + 1 ? "is-current" : ""}`}
                      />
                    ))}
                  </div>
                  <div className="journey-phase-labels">
                    <span className={questionCount >= 1 && questionCount <= 3 ? "phase-active" : questionCount > 3 ? "phase-done" : ""}>01–03 · RESUME</span>
                    <span className={questionCount >= 4 && questionCount <= 6 ? "phase-active" : questionCount > 6 ? "phase-done" : ""}>04–06 · ROLE</span>
                    <span className={questionCount >= 7 ? "phase-active" : ""}>07–08 · FIT</span>
                  </div>
                </section>

                <div className="live-layout premium-live-layout">
                  <section className="workspace-card live-card premium-live-card">
                    <div className={`voice-stage premium-voice-stage ${isBotSpeaking ? "voice-stage-speaking" : ""}`}>
                      <div className="voice-orb-wrap">
                        <div className="voice-orb-ring ring-a" />
                        <div className="voice-orb-ring ring-b" />
                        <div className="voice-orb"><span>AI</span></div>
                        <div className="voice-orb-dot" />
                      </div>
                      <div className="voice-stage-copy">
                        <span className="tiny-index">YOUR AI INTERVIEWER</span>
                        <h4>
                          {isInterviewCompleted
                            ? "You made it through."
                            : isInterviewEnded
                              ? "This session has ended."
                              : isConnected
                                ? isBotSpeaking
                                  ? "Listen. Your question is on its way."
                                  : "Take your time. Your turn."
                                : "Your room is ready."}
                        </h4>
                        <p>
                          {isInterviewCompleted
                            ? "Your saved answers are ready for feedback."
                            : isInterviewEnded
                              ? "Start a new practice session whenever you are ready."
                              : isConnected
                                ? isBotSpeaking
                                  ? "The question will stay on screen after the interviewer finishes speaking."
                                  : "Think out loud and answer naturally. There is no need to rush."
                                : "Reconnect to continue your saved practice session."}
                        </p>
                      </div>
                      <div className="voice-stage-activity">
                        <span>{isBotSpeaking ? "AI SPEAKING" : isConnected ? "VOICE READY" : "VOICE OFFLINE"}</span>
                        <div className="voice-bars" aria-hidden="true">
                          {[14, 24, 36, 20, 46, 29, 54, 34, 18, 42, 26, 48, 20, 38, 15].map((height, index) => (
                            <i key={index} style={{ height: `${height}px` }} />
                          ))}
                        </div>
                      </div>
                    </div>

                    <section className="current-question-panel premium-question-panel" aria-live="polite" aria-atomic="true" aria-label="Current interview question">
                      <div className="current-question-topline">
                        <span className="current-question-kicker"><i /> YOUR QUESTION</span>
                        <span className="question-counter">
                          {questionCount ? `QUESTION ${String(questionCount).padStart(2, "0")} / 08` : "WAITING FOR QUESTION 01"}
                        </span>
                      </div>
                      <div className="question-context-label">{currentQuestionIsFollowUp ? "ADAPTIVE FOLLOW-UP · DIG DEEPER" : interviewStage.shortLabel}</div>
                      <div className="current-question-body">
                        <span className="question-quotation-mark">“</span>
                        <h2 className={currentQuestion ? "question-is-live" : "question-is-placeholder"}>
                          {currentQuestion || (isConnected
                            ? "Your interviewer’s question will appear here. Listen closely — then take your time."
                            : "Your next question will appear here when you reconnect.")}
                        </h2>
                      </div>
                      <div className="current-question-footer">
                        <span>{isBotSpeaking ? "LISTEN TO THE FULL QUESTION" : isConnected ? "THINK IT THROUGH · ANSWER IN YOUR OWN WORDS" : "YOUR QUESTION WILL STAY HERE"}</span>
                        <b>✳</b>
                      </div>
                    </section>

                    <section
                      className={`live-subtitles premium-transcript ${isTranscriptExpanded ? "transcript-expanded" : ""}`}
                      aria-label="Live interviewer transcript"
                    >
                      <div className="subtitle-header">
                        <div className="subtitle-title">
                          <span className={`subtitle-indicator ${isBotSpeaking ? "subtitle-indicator-active" : ""}`} />
                          <span>LIVE TRANSCRIPT</span>
                        </div>
                        <div className="transcript-header-actions">
                          <span className={`subtitle-state ${isBotSpeaking ? "subtitle-state-speaking" : ""}`}>
                            {isBotSpeaking ? "UPDATING WITH SPEECH" : "LATEST SPOKEN WORDS"}
                          </span>
                          <button
                            className="transcript-toggle"
                            type="button"
                            onClick={() => setIsTranscriptExpanded((expanded) => !expanded)}
                            aria-expanded={isTranscriptExpanded}
                            aria-controls="interview-transcript-content"
                          >
                            {isTranscriptExpanded ? "COLLAPSE" : "VIEW TRANSCRIPT"}
                            <span aria-hidden="true">{isTranscriptExpanded ? "−" : "+"}</span>
                          </button>
                        </div>
                      </div>
                      <div
                        id="interview-transcript-content"
                        className={`transcript-body ${isTranscriptExpanded ? "is-expanded" : "is-collapsed"}`}
                      >
                        <p className={`subtitle-content ${botSubtitle ? "" : "subtitle-placeholder"}`}>
                          {botSubtitle || (isConnected
                            ? "The interviewer’s words will appear here as they speak..."
                            : "Live speech captions will appear here after connecting.")}
                        </p>
                      </div>
                      <p className="subtitle-help">
                        The main question stays above. Expand this transcript whenever you want to review the full spoken prompt.
                      </p>
                    </section>

                    {error && <div className="error-message" role="alert">{error}</div>}
                  </section>

                  <aside className="live-aside premium-live-aside">
                    <div className="live-control-card premium-control-card">
                      <span className="tiny-index">SESSION CONTROLS</span>
                      <h4>{isSessionFinished ? "A step forward." : "Own your pace."}</h4>
                      <p>{isSessionFinished ? "Your practice session is saved. You can begin again whenever you are ready." : "You are in control. Listen again, take a pause or finish your session."}</p>

                      {isSessionFinished ? (
                        <button className="primary-button full-button" onClick={startNewInterview} disabled={isBusy || reportStatus === "generating-final"}>
                          {isBusy ? "RESETTING SESSION..." : reportStatus === "generating-final" ? "FINALISING YOUR REPORT..." : "START A NEW SESSION"}
                          {!isBusy && <span className="button-arrow">↗</span>}
                        </button>
                      ) : isConnected ? (
                        <div className="live-actions">
                          <button className="disconnect-button" onClick={disconnectInterview} disabled={isBusy}>DISCONNECT VOICE</button>
                          <button className="end-interview-button" onClick={endInterview} disabled={isBusy}>END INTERVIEW</button>
                        </div>
                      ) : (
                        <div className="live-actions">
                          <button className="primary-button full-button" onClick={retryConnection} disabled={isBusy || phoneEnforcementPaused}>
                            {phoneEnforcementPaused ? "WAITING FOR CLEAR CAMERA VIEW" : isBusy ? "CONNECTING..." : "RECONNECT TO INTERVIEW"}
                            {!isBusy && !phoneEnforcementPaused && <span className="button-arrow">↗</span>}
                          </button>
                          {currentSessionId && <button className="end-interview-button" onClick={endInterview} disabled={isBusy}>END INTERVIEW</button>}
                          {isSessionFinished && <button className="primary-button full-button" onClick={startNewInterview} disabled={isBusy}>START A NEW SESSION</button>}
                        </div>
                      )}

                      <div className="live-status">
                        <span className={isConnected ? "live-dot" : "idle-dot"} />
                        <span>{status}</span>
                      </div>
                    </div>

                    {!isSessionFinished && (
                      <div className="voice-shortcuts-card">
                        <span className="tiny-index">VOICE SHORTCUTS</span>
                        <p>Just say what you need. Your interviewer understands.</p>
                        <div className="voice-shortcut-list">
                          <div><b>“Repeat the question”</b><span>Hear it again</span></div>
                          <div><b>“Give me a hint”</b><span>Get a small nudge</span></div>
                          <div><b>“Skip this question”</b><span>Move forward</span></div>
                        </div>
                      </div>
                    )}

                    {!isSessionFinished && (
                      <section className="phone-check-card" aria-label="Optional local phone visibility check">
                        <div className="phone-check-heading">
                          <div>
                            <span className="tiny-index">OPTIONAL CAMERA CHECK</span>
                            <h5>Phone visibility</h5>
                          </div>
                          <span className={`phone-check-pill phone-check-${phoneCheckStatus}`}>
                            {phoneCheckStatus === "off" ? "OFF" : phoneCheckStatus === "requesting" ? "PERMISSION" : phoneCheckStatus === "loading" ? "LOADING" : phoneCheckStatus === "possible" ? "POSSIBLE PHONE" : phoneCheckStatus === "error" ? "UNAVAILABLE" : "ACTIVE"}
                          </span>
                        </div>
                        <div className="phone-check-preview-wrap">
                          <video ref={phoneVideoRef} className="phone-check-preview" autoPlay muted playsInline aria-label="Local camera preview" />
                          <div className="phone-check-preview-caption">
                            <span className={phoneCheckStatus === "monitoring" || phoneCheckStatus === "possible" ? "phone-camera-dot is-on" : "phone-camera-dot"} />
                            {phoneCheckStatus === "off" ? "Camera is off" : phoneCheckStatus === "possible" ? "Phone-like object detected" : phoneCheckStatus === "error" ? "Camera unavailable" : "Local camera check active"}
                          </div>
                        </div>
                        <p className="phone-check-message">{phoneCheckMessage}</p>
                        <div className={`phone-warning-counter ${phoneEnforcementPaused ? "is-paused" : ""}`}>
                          <span>PHONE WARNINGS</span>
                          <strong>{phoneWarningCount} / 3</strong>
                          <small>{phoneEnforcementPaused ? "VOICE PAUSED" : "THIRD WARNING PAUSES VOICE"}</small>
                        </div>
                        {phoneCheckStatus === "off" || phoneCheckStatus === "error" ? (
                          <button className="phone-check-button" type="button" onClick={startPhoneCheck} disabled={(!isConnected && !phoneEnforcementPaused) || isBusy}>
                            ENABLE OPTIONAL CHECK <span>↗</span>
                          </button>
                        ) : (
                          <button className="phone-check-button phone-check-stop" type="button" onClick={() => stopPhoneCheck()}>
                            TURN CAMERA OFF <span>×</span>
                          </button>
                        )}
                        <p className="phone-check-privacy">On-device object detection only. No video is recorded, uploaded or used in your performance score. It can miss phones and can produce false positives. A possible-phone alert is not proof of phone use.</p>
                      </section>
                    )}

                    <div className="live-note-card premium-live-note">
                      <span className="note-star">✳</span>
                      <span className="tiny-index">A REMINDER</span>
                      <p>Clarity comes with practice. Give yourself the space to think.</p>
                    </div>
                  </aside>
                </div>

                <section className="interview-history-card" aria-label="Interview questions and answers">
                  <div className="report-section-heading">
                    <div>
                      <span className="tiny-index">YOUR SESSION, SO FAR</span>
                      <h3>Questions you’ve been asked</h3>
                      <p>Review the questions and see which responses were saved or skipped.</p>
                    </div>
                    <div className="history-count">
                      <strong>{String(visibleQuestionCount).padStart(2, "0")}</strong>
                      <span>OF {String(sessionQuestions.length || 8).padStart(2, "0")} SEEN</span>
                    </div>
                  </div>

                  {visibleQuestionCount > 0 ? (
                    <div className="question-history-list">
                      {sessionQuestions.slice(0, visibleQuestionCount).map((item, index) => {
                        const saved = sessionAnswers.find((answer) => Number(answer.question_index) === index);
                        const answerStatus = saved?.answer_status || (saved ? ((saved.answer || "").trim() ? "answered" : "skipped") : "asked");
                        const isCurrent = !saved && index === visibleQuestionCount - 1 && !isSessionFinished;
                        const questionText = item.question || item.text || `Question ${index + 1}`;
                        return (
                          <article className="question-history-item" key={`${index}-${questionText.slice(0, 28)}`}>
                            <span className="question-history-number">{String(index + 1).padStart(2, "0")}</span>
                            <div className="question-history-copy">
                              <p>{questionText}</p>
                              {followUpQuestions
                                .filter((followUp) => followUp.question_number === index + 1)
                                .map((followUp, followUpIndex) => (
                                  <div className="question-history-followup" key={`${followUp.question_number}-${followUpIndex}-${followUp.question.slice(0, 18)}`}>
                                    <span>FOLLOW-UP {String(followUpIndex + 1).padStart(2, "0")}</span>
                                    <p>{followUp.question}</p>
                                  </div>
                                ))}
                              {saved?.answer?.trim() ? (
                                <details className="saved-answer-preview">
                                  <summary>VIEW YOUR SAVED ANSWER</summary>
                                  <p>{saved.answer}</p>
                                </details>
                              ) : null}
                            </div>
                            <span className={`question-history-status ${answerStatus === "answered" ? "is-answered" : answerStatus === "skipped" ? "is-skipped" : isCurrent ? "is-current" : "is-asked"}`}>
                              {answerStatus === "answered" ? "ANSWERED" : answerStatus === "skipped" ? "SKIPPED" : isCurrent ? "IN PROGRESS" : "ASKED"}
                            </span>
                          </article>
                        );
                      })}
                    </div>
                  ) : (
                    <div className="report-empty-state">Your question history will appear here as the interviewer asks each question.</div>
                  )}
                </section>

                <section className="live-report-card" aria-label="Live interview performance report">
                  <div className="report-section-heading">
                    <div>
                      <span className="tiny-index">AI PRACTICE FEEDBACK</span>
                      <h3>{isSessionFinished ? "Your interview performance" : "Your live performance"}</h3>
                      <p>Scores are based on saved answers and the interview rubric — not on speaking time or accent.</p>
                    </div>
                    <span className={`report-state-pill ${reportStatus === "live-ready" ? "is-ready" : reportStatus === "final-ready" ? "is-final" : ""}`}>
                      {reportStatus === "live-ready" ? "LIVE · PROVISIONAL" : reportStatus === "final-ready" ? "FINAL REPORT" : reportStatus === "generating-final" ? "FINALISING" : reportStatus === "updating-live" ? "ANALYSING ANSWERS" : reportStatus === "final-unavailable" || reportStatus === "live-unavailable" ? "NEEDS ATTENTION" : "AWAITING ANSWERS"}
                    </span>
                  </div>

                  {liveReport ? (
                    <div className="live-report-content">
                      <div className="report-score-block">
                        {liveReport.overall_score === null || liveReport.overall_score === undefined ? (
                          <strong className="no-score-value">NOT SCORED</strong>
                        ) : (
                          <strong>{liveReport.overall_score}<small>/100</small></strong>
                        )}
                        <span>{reportStatus === "final-ready" ? "FINAL PRACTICE SCORE" : "PROVISIONAL PRACTICE SCORE"}</span>
                        <small>{answeredCountForReport} answer{answeredCountForReport === 1 ? "" : "s"} evaluated{isReportPartial ? " · partial interview" : ""}</small>
                      </div>
                      {Object.keys(liveReport.scores || {}).length > 0 && (
                      <div className="report-skill-scores">
                        {Object.entries(liveReport.scores || {}).map(([key, value]) => (
                          <div className="report-skill-row" key={key}>
                            <div><span>{key.replaceAll("_", " ")}</span><b>{value}/100</b></div>
                            <div className="report-skill-track"><i style={{ width: `${Math.max(0, Math.min(100, Number(value) || 0))}%` }} /></div>
                          </div>
                        ))}
                      </div>
                      )}
                      <div className="report-insights-grid">
                        <div>
                          <span className="tiny-index">WHAT’S GOING WELL</span>
                          <ul>{(liveReport.strengths || []).slice(0, 3).map((item, index) => <li key={index}>{item}</li>)}</ul>
                        </div>
                        <div>
                          <span className="tiny-index">NEXT THINGS TO IMPROVE</span>
                          <ul>{(liveReport.improvements || []).slice(0, 3).map((item, index) => <li key={index}>{item}</li>)}</ul>
                        </div>
                      </div>
                      {liveReport.summary && <p className="report-summary">{liveReport.summary}</p>}
                      {liveReport.answer_feedback?.length > 0 && (() => {
                        const latestFeedback = liveReport.answer_feedback[liveReport.answer_feedback.length - 1];
                        return (
                          <div className="latest-answer-feedback">
                            <span className="tiny-index">LATEST ANSWER REVIEW · QUESTION {String(Number(latestFeedback.question_index ?? 0) + 1).padStart(2, "0")}</span>
                            <p className="latest-feedback-question">{latestFeedback.question}</p>
                            <div className="latest-feedback-columns">
                              <p><b>WHAT WENT WELL</b>{latestFeedback.what_went_well}</p>
                              <p><b>TRY NEXT TIME</b>{latestFeedback.what_to_improve}</p>
                            </div>
                          </div>
                        );
                      })()}
                    </div>
                  ) : (
                    <div className="report-empty-state">
                      {reportStatus === "updating-live" || reportStatus === "generating-final"
                        ? "Reviewing your saved answers against the interview rubric..."
                        : "Your first AI feedback update will appear after your first answer is saved. Until then, the report stays blank rather than showing an invented score."}
                    </div>
                  )}

                  {reportError && <div className="report-error" role="status">{reportError}</div>}

                  {isSessionFinished && (
                    <div className="final-report-actions">
                      <p>{reportStatus === "final-ready" ? "Your final report has been saved and is ready to download." : "Generating your final report from the answers saved in this session."}</p>
                      {reportStatus === "final-unavailable" ? (
                        <button className="primary-button" type="button" onClick={() => ensureFinalEvaluation(currentSessionId)} disabled={finalEvaluationInFlightRef.current}>
                          RETRY FINAL REPORT <span className="button-arrow">↻</span>
                        </button>
                      ) : (
                        <button className="primary-button" type="button" onClick={() => downloadFinalReport()} disabled={isDownloadingReport || reportStatus !== "final-ready"}>
                          {isDownloadingReport ? "PREPARING PDF..." : "DOWNLOAD INTERVIEW REPORT"}
                          {!isDownloadingReport && <span className="button-arrow">↓</span>}
                        </button>
                      )}
                    </div>
                  )}
                </section>
              </div>
            )}
          </section>

      </div>

      <footer className="site-footer">
        <a className="footer-brand" href="#top" onClick={(event) => { event.preventDefault(); goToSlide("home"); }}>INTERVIEW<span>COACH</span><b>✳</b></a>
        <span>BUILT FOR PRACTICE, LEARNING & IMPROVEMENT.</span>
        <span>© 2026 / YOUR NEXT MOVE STARTS HERE</span>
      </footer>

      <audio ref={botAudioRef} autoPlay playsInline />
    </main>
  );
}

export default App;
