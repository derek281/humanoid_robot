import "../styles/pages/perceptionWorkspace.css";
import {
  useEffect,
  useMemo,
  useState,
} from "react";


type FunctionName =
  | "object_detection"
  | "segmentation"
  | "face_recognition"
  | "facial_expression"
  | "action_recognition"
  | "ocr"
  | "apriltag";


interface FusedPerception {
  online?: boolean;
  overall_state?: string;
  overall_result?: string;
  active_functions?: FunctionName[];
  detection_count?: number;
  age_sec?: number;

  face_recognition?: unknown;
  facial_expression?: unknown;
  action_recognition?: unknown;
  ocr?: unknown;
  apriltag?: unknown;
  segmentation?: unknown;
}


interface MicrophonePayload {
  [key: string]: unknown;
}


const FUNCTIONS: Array<{
  name: FunctionName;
  label: string;
}> = [
  {
    name: "object_detection",
    label: "Object Detection",
  },
  {
    name: "segmentation",
    label: "Segmentation",
  },
  {
    name: "face_recognition",
    label: "Face Recognition",
  },
  {
    name: "facial_expression",
    label: "Facial Expression",
  },
  {
    name: "action_recognition",
    label: "Human Action",
  },
  {
    name: "ocr",
    label: "OCR",
  },
  {
    name: "apriltag",
    label: "AprilTag",
  },
];


function firstString(
  source: MicrophonePayload | null,
  keys: string[],
): string {

  if (!source) {
    return "";
  }


  for (const key of keys) {

    const value =
      source[key];


    if (
      typeof value === "string"
      &&
      value.trim()
    ) {

      return value.trim();
    }
  }


  return "";
}


export function UnifiedPerceptionPanel() {

  const [
    perception,
    setPerception,
  ] = useState<FusedPerception>({
    online:
      false,

    overall_state:
      "NO_DATA",

    overall_result:
      "No perception result is currently available.",

    active_functions:
      [
        "object_detection",
      ],

    detection_count:
      0,
  });


  const [
    selectedFunctions,
    setSelectedFunctions,
  ] = useState<FunctionName[]>([
    "object_detection",
  ]);


  const [
    imageToken,
    setImageToken,
  ] = useState(
    Date.now()
  );

  const [
    fusedImageFrameCount,
    setFusedImageFrameCount,
  ] = useState<number | null>(
    null
  );


  const [
    microphone,
    setMicrophone,
  ] = useState<MicrophonePayload | null>(
    null
  );


  const [
    functionUpdatePending,
    setFunctionUpdatePending,
  ] = useState(
    false
  );


  // ---------------------------------------------------------
  // Fused perception status/result
  // ---------------------------------------------------------

  useEffect(
    () => {

      let cancelled =
        false;


      const poll =
        async () => {

          try {

            const response =
              await fetch(
                "/api/distributed/perception",
                {
                  cache:
                    "no-store",
                }
              );


            if (!response.ok) {
              return;
            }


            const payload =
              await response.json();


            if (!cancelled) {

              setPerception(
                payload
              );


              if (
                Array.isArray(
                  payload.active_functions
                )
                &&
                payload.active_functions.length
                >
                0
              ) {

                setSelectedFunctions(
                  payload.active_functions
                );
              }
            }

          } catch {
            // Preserve last valid state.
          }

        };


      void poll();


      const timer =
        window.setInterval(
          poll,
          400,
        );


      return () => {

        cancelled =
          true;

        window.clearInterval(
          timer
        );
      };

    },
    []
  );


  // ---------------------------------------------------------
  // Fused image refresh
  // ---------------------------------------------------------

  useEffect(
    () => {

      let cancelled =
        false;

      let lastFrameCount:
        number | null =
          null;


      const checkForNewImage =
        async () => {

          try {

            const response =
              await fetch(
                "/api/perception/debug/status",
                {
                  cache:
                    "no-store",
                }
              );


            if (!response.ok) {
              return;
            }


            const status =
              await response.json();


            const nextFrameCount =
              typeof status.frame_count
              ===
              "number"
                ?
                status.frame_count
                :
                null;


            if (
              cancelled
              ||
              nextFrameCount
              ===
              null
            ) {

              return;
            }


            if (
              lastFrameCount
              ===
              null
              ||
              nextFrameCount
              !==
              lastFrameCount
            ) {

              lastFrameCount =
                nextFrameCount;


              setFusedImageFrameCount(
                nextFrameCount
              );


              /*
               * Change the image URL only after a genuinely
               * new fused frame has reached WinDevPC.
               *
               * Until this line runs, the existing <img>
               * keeps its previous src and therefore keeps
               * displaying the previous JPEG.
               */
              setImageToken(
                Date.now()
              );
            }

          } catch {

            /*
             * Communication/status errors must never clear
             * the displayed perception image.
             */

          }

        };


      void checkForNewImage();


      const timer =
        window.setInterval(
          checkForNewImage,
          500,
        );


      return () => {

        cancelled =
          true;


        window.clearInterval(
          timer
        );
      };

    },
    []
  );


  // ---------------------------------------------------------
  // Existing microphone/STT telemetry
  // ---------------------------------------------------------

  useEffect(
    () => {

      let cancelled =
        false;


      const poll =
        async () => {

          try {

            const response =
              await fetch(
                "/api/microphone/telemetry",
                {
                  cache:
                    "no-store",
                }
              );


            if (!response.ok) {
              return;
            }


            const payload =
              await response.json();


            if (!cancelled) {

              const data =
                (
                  payload?.data
                  &&
                  typeof payload.data
                  ===
                  "object"
                )
                  ?
                  payload.data
                  :
                  payload;


              setMicrophone(
                data
              );
            }

          } catch {
            // Microphone can legitimately be offline.
          }

        };


      void poll();


      const timer =
        window.setInterval(
          poll,
          500,
        );


      return () => {

        cancelled =
          true;

        window.clearInterval(
          timer
        );
      };

    },
    []
  );


  // ---------------------------------------------------------
  // Function selection
  // ---------------------------------------------------------

  const updateFunctions =
    async (
      next: FunctionName[],
    ) => {

      if (
        next.length
        ===
        0
      ) {

        return;
      }


      setFunctionUpdatePending(
        true
      );


      try {

        const response =
          await fetch(
            "/api/perception/functions",
            {
              method:
                "POST",

              cache:
                "no-store",

              headers: {
                "Content-Type":
                  "application/json",
              },

              body:
                JSON.stringify({
                  functions:
                    next,
                }),
            }
          );


        const payload =
          await response.json();


        if (
          response.ok
          &&
          Array.isArray(
            payload.active_functions
          )
        ) {

          setSelectedFunctions(
            payload.active_functions
          );
        }

      } catch {
        // Keep current selection.
      }


      finally {

        setFunctionUpdatePending(
          false
        );
      }
    };


  const toggleFunction =
    (
      functionName: FunctionName,
    ) => {

      const enabled =
        selectedFunctions.includes(
          functionName
        );


      const next =
        enabled
          ?
          selectedFunctions.filter(
            (item) =>
              item
              !==
              functionName
          )
          :
          [
            ...selectedFunctions,
            functionName,
          ];


      if (
        next.length
        ===
        0
      ) {

        return;
      }


      setSelectedFunctions(
        next
      );


      void updateFunctions(
        next
      );
    };


  // ---------------------------------------------------------
  // STT / Speaker normalization
  // ---------------------------------------------------------

  const speaker =
    useMemo(
      () =>
        firstString(
          microphone,
          [
            "speaker",
            "speaker_name",
            "speaker_identity",
            "identity",
            "recognized_speaker",
          ],
        )
        ||
        "Unknown",

      [
        microphone,
      ]
    );


  const transcript =
    useMemo(
      () =>
        firstString(
          microphone,
          [
            "text",
            "transcript",
            "stt_text",
            "asr_text",
            "recognized_text",
            "utterance",
          ],
        ),

      [
        microphone,
      ]
    );


  const live =
    perception.online
    ===
    true;


  return (
    <div
      className="unified-perception-page"
    >

      {/* ================================================ */}
      {/* MULTI-SELECT FUNCTIONS                           */}
      {/* ================================================ */}

      <section
        className="
          dashboard-card
          unified-perception-function-card
        "
      >

        <div
          className="unified-perception-section-title"
        >
          <div><span className="perception-section-index">01 / CAPABILITIES</span><h3>Perception functions</h3></div>
          <span className="perception-selection-count">{selectedFunctions.length} enabled</span>
        </div>


        <div
          className="unified-perception-function-grid"
        >

          {FUNCTIONS.map(
            (item) => {

              const active =
                selectedFunctions.includes(
                  item.name
                );


              return (
                <button
                  key={item.name}
                  aria-pressed={active}
                  type="button"
                  disabled={
                    functionUpdatePending
                  }
                  className={
                    active
                      ?
                      "perception-function-toggle active"
                      :
                      "perception-function-toggle"
                  }
                  onClick={
                    () =>
                      toggleFunction(
                        item.name
                      )
                  }
                >
                  <span
                    className="perception-function-check"
                  >
                    {active
                      ?
                      "✓"
                      :
                      ""}
                  </span>

                  {item.label}
                </button>
              );
            }
          )}

        </div>

      </section>


      {/* ================================================ */}
      {/* OVERALL RESULT                                   */}
      {/* ================================================ */}

      <section
        className="
          dashboard-card
          unified-perception-result-card
        "
      >

        <div
          className="unified-perception-result-head"
        >

          <div>

            <div
              className="unified-perception-eyebrow"
            >
              SCENE UNDERSTANDING
            </div>

            <div
              className="unified-perception-active-list"
            >
              Active:{" "}
              {
                selectedFunctions
                .map(
                  (name) =>
                    FUNCTIONS.find(
                      (item) =>
                        item.name
                        ===
                        name
                    )?.label
                    ??
                    name
                )
                .join(
                  " · "
                )
              }
            </div>

          </div>


          <span
            className={
              live
                ?
                "dashboard-status-ok"
                :
                "dashboard-status-warning"
            }
          >
            {live
              ?
              "LIVE"
              :
              "OFFLINE"}
          </span>

        </div>


        {!live && <div className="perception-stale-note">Offline · Last received result</div>}
        <div
          className="unified-perception-result-text"
        >
          {
            perception.overall_result
            ??
            "No perception result is currently available."
          }
        </div>


        <div
          className="unified-perception-result-meta"
        >
          <span>
            Objects:{" "}
            {
              perception.detection_count
              ??
              0
            }
          </span>

          <span>
            State:{" "}
            {
              perception.overall_state
              ??
              "UNKNOWN"
            }
          </span>

          <span>
            Age:{" "}
            {
              typeof perception.age_sec
              ===
              "number"
                ?
                `${perception.age_sec.toFixed(2)} s`
                :
                "--"
            }
          </span>
        </div>

      </section>


      {/* ================================================ */}
      {/* ONE FUSED IMAGE                                  */}
      {/* ================================================ */}

      <section
        className="
          dashboard-card
          unified-perception-image-card
        "
      >

        <div
          className="unified-perception-result-head"
        >

          <div>

            <div
              className="dashboard-card-title"
            >
              Visual perception
            </div>

            <div
              className="dashboard-muted"
            >
              Camera view with enabled perception overlays
            </div>

          </div>


          <span
            className={
              live
                ?
                "dashboard-status-ok"
                :
                "dashboard-status-warning"
            }
          >
            {live
              ?
              "FUSED ONLINE"
              :
              "OFFLINE"}
          </span>

        </div>


        <div
          className="unified-perception-image-wrap"
        >
          <div className="perception-view-label">FUSED VISION <span>{live ? "LIVE FEED" : "LAST FRAME · OFFLINE"}</span></div>

          <img
            src={
              `/api/perception/debug/frame?t=${imageToken}`
            }
            className="unified-perception-image"
            alt="Unified fused perception"
          />

        </div>


        <div
          className="unified-perception-image-footer"
        >
          <span>JETSON ORIN NX · FUSED STREAM</span>
          <span>Frame {" "}
          {
            fusedImageFrameCount
            ??
            "--"
          }</span>
        </div>

      </section>


      {/* ================================================ */}
      {/* SPEAKER + STT                                    */}
      {/* ================================================ */}

      <section
        className="
          dashboard-card
          unified-speech-card
        "
      >

        <div
          className="unified-perception-result-head"
        >

          <div>

            <div
              className="unified-perception-eyebrow"
            >
              VOICE & TRANSCRIPTION
            </div>

            <div
              className="dashboard-muted"
            >
              Speaker identification and speech transcription
            </div>

          </div>

        </div>


        <div
          className="unified-speech-grid"
        >

          <div
            className="unified-speech-field"
          >

            <span
              className="unified-speech-label"
            >
              Who is speaking?
            </span>

            <strong>
              {speaker}
            </strong>

          </div>


          <div
            className="unified-speech-field"
          >

            <span
              className="unified-speech-label"
            >
              STT Result
            </span>

            <div
              className="unified-speech-transcript"
            >
              {
                transcript
                  ?
                  `“${transcript}”`
                  :
                  "No speech transcription available."
              }
            </div>

          </div>

        </div>

      </section>

    </div>
  );
}
