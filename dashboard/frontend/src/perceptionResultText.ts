export interface DetectionForSentence {
  className?: string;
  label?: string;
  name?: string;

  confidence?: number;
  score?: number;
}


function labelOf(
  detection: DetectionForSentence,
): string {

  return String(
    detection.className
    ??
    detection.label
    ??
    detection.name
    ??
    "object"
  )
    .trim()
    .toLowerCase();
}


function confidenceOf(
  detection: DetectionForSentence,
): number {

  const value =
    detection.confidence
    ??
    detection.score
    ??
    0;


  return Number.isFinite(value)
    ?
    Number(value)
    :
    0;
}


function pluralize(
  name: string,
  count: number,
): string {

  if (count === 1) {
    return name;
  }


  if (name === "person") {
    return "people";
  }


  if (name.endsWith("s")) {
    return name;
  }


  return `${name}s`;
}


export function buildObjectDetectionSentence(
  detections: DetectionForSentence[],
): {
  sentence: string;
  confidence: number | null;
} {

  if (!detections.length) {

    return {
      sentence:
        "No objects of interest are detected.",
      confidence:
        null,
    };
  }


  const sorted =
    [...detections].sort(
      (a, b) =>
        confidenceOf(b)
        -
        confidenceOf(a)
    );


  const people =
    sorted.filter(
      detection =>
        labelOf(detection)
        ===
        "person"
    );


  if (people.length === 1) {

    return {
      sentence:
        "There is a person in front of the robot.",

      confidence:
        confidenceOf(
          people[0]
        ),
    };
  }


  if (people.length > 1) {

    const best =
      Math.max(
        ...people.map(
          confidenceOf
        )
      );


    return {
      sentence:
        `There are ${people.length} people in front of the robot.`,

      confidence:
        best,
    };
  }


  const counts =
    new Map<string, number>();


  for (
    const detection
    of sorted
  ) {

    const label =
      labelOf(
        detection
      );


    counts.set(
      label,
      (
        counts.get(label)
        ??
        0
      )
      +
      1
    );
  }


  const labels =
    Array.from(
      counts.entries()
    )
      .slice(
        0,
        3
      )
      .map(
        ([label, count]) => {

          if (count === 1) {
            return `a ${label}`;
          }


          return `${count} ${pluralize(
            label,
            count,
          )}`;
        }
      );


  let description = "";


  if (labels.length === 1) {

    description =
      labels[0];

  } else if (labels.length === 2) {

    description =
      `${labels[0]} and ${labels[1]}`;

  } else {

    description =
      `${labels
        .slice(0, -1)
        .join(", ")}, and ${
          labels[
            labels.length - 1
          ]
        }`;
  }


  return {
    sentence:
      `I can see ${description}.`,

    confidence:
      confidenceOf(
        sorted[0]
      ),
  };
}


export function buildFacialExpressionSentence(
  expression: string | null | undefined,
): string {

  const value =
    String(
      expression
      ??
      ""
    )
      .trim()
      .toLowerCase();


  if (!value) {

    return (
      "No clear facial expression "
      +
      "is detected."
    );
  }


  if (
    value === "happy"
    ||
    value === "smile"
    ||
    value === "smiling"
  ) {

    return (
      "The person in front "
      +
      "appears to be smiling."
    );
  }


  return (
    "The detected facial expression "
    +
    `appears ${value}.`
  );
}


export function buildFacialRecognitionSentence(
  identity: string | null | undefined,
): string {

  const value =
    String(
      identity
      ??
      ""
    ).trim();


  if (!value) {

    return (
      "The detected person "
      +
      "is not recognized."
    );
  }


  return (
    "The detected person "
    +
    `is recognized as ${value}.`
  );
}


export function buildOcrSentence(
  text: string | null | undefined,
): string {

  const value =
    String(
      text
      ??
      ""
    ).trim();


  if (!value) {

    return (
      "No readable text "
      +
      "is detected."
    );
  }


  return (
    `Detected text: “${value}”.`
  );
}
