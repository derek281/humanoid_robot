export type PerceptionMode =
  | "object_detection"
  | "facial_expression"
  | "facial_recognition"
  | "ocr"
  | "idle";


export interface PerceptionResultBannerProps {
  mode: PerceptionMode;

  online?: boolean;

  sentence?: string;

  confidence?: number | null;

  ageSec?: number | null;
}


function modeLabel(
  mode: PerceptionMode,
): string {

  switch (mode) {

    case "object_detection":
      return "Object Detection";

    case "facial_expression":
      return "Facial Expression";

    case "facial_recognition":
      return "Facial Recognition";

    case "ocr":
      return "OCR";

    default:
      return "Perception";
  }
}


function confidenceText(
  value?: number | null,
): string {

  if (
    typeof value !== "number"
    ||
    !Number.isFinite(value)
  ) {
    return "--";
  }


  const percent =
    value <= 1
      ?
      value * 100
      :
      value;


  return `${percent.toFixed(0)}%`;
}


function ageText(
  value?: number | null,
): string {

  if (
    typeof value !== "number"
    ||
    !Number.isFinite(value)
  ) {
    return "--";
  }


  if (value < 0.1) {
    return "<0.1 s";
  }


  return `${value.toFixed(1)} s`;
}


export function PerceptionResultBanner({
  mode,
  online = false,
  sentence,
  confidence,
  ageSec,
}: PerceptionResultBannerProps) {

  const finalSentence =
    sentence?.trim()
    ||
    (
      online
        ?
        "No perception result is currently available."
        :
        "Perception data is offline."
    );


  return (
    <section
      className="
        dashboard-card
        perception-result-banner
      "
    >

      <div
        className="perception-result-banner-head"
      >

        <div>

          <div
            className="perception-result-eyebrow"
          >
            PERCEPTION RESULT
          </div>

          <div
            className="perception-result-mode"
          >
            {modeLabel(mode)}
          </div>

        </div>


        <span
          className={
            online
              ?
              "dashboard-status-ok"
              :
              "dashboard-status-warning"
          }
        >
          {
            online
              ?
              "ACTIVE"
              :
              "OFFLINE"
          }
        </span>

      </div>


      <div
        className="perception-result-sentence"
      >
        {finalSentence}
      </div>


      <div
        className="perception-result-meta"
      >

        <span>
          Confidence:
          {" "}
          <strong>
            {confidenceText(confidence)}
          </strong>
        </span>

        <span>
          Updated:
          {" "}
          <strong>
            {ageText(ageSec)}
          </strong>
          {" "}
          ago
        </span>

      </div>

    </section>
  );
}
