import {
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";


type AnyRecord = Record<string, unknown>;


interface Sample {
  t: number;
  q: number;
  qdes: number;
}


interface Props {
  telemetry: unknown;
}


const HISTORY_SECONDS = 20.0;

const SAMPLE_PERIOD_MS = 100;


function asRecord(
  value: unknown,
): AnyRecord {

  if (
    value !== null
    &&
    typeof value === "object"
  ) {

    return value as AnyRecord;
  }


  return {};
}


function finiteNumber(
  ...values: unknown[]
): number | null {

  for (const value of values) {

    const numberValue = Number(
      value
    );


    if (
      Number.isFinite(
        numberValue
      )
    ) {

      return numberValue;
    }
  }


  return null;
}


function jointName(
  joint: AnyRecord,
): string {

  const value =
    joint.name
    ??
    joint.joint_name
    ??
    joint.joint;


  return (
    typeof value === "string"
      ?
      value
      :
      ""
  );
}


function measuredPosition(
  joint: AnyRecord,
): number | null {

  return finiteNumber(
    joint.q,
    joint.position,
    joint.measured_position,
    joint.current_position,
    joint.position_rad,
  );
}


function desiredPosition(
  joint: AnyRecord,
  q: number,
): number {

  const value = finiteNumber(
    joint.qdes,
    joint.q_des,
    joint.desired_position,
    joint.target_position,
    joint.commanded_position,
    joint.command_position,
    joint.desired_position_rad,
  );


  return (
    value
    ??
    q
  );
}


function extractJoints(
  telemetry: unknown,
): AnyRecord[] {

  const root = asRecord(
    telemetry
  );


  const possible = [

    root.joints,

    asRecord(
      root.robot
    ).joints,

    asRecord(
      root.telemetry
    ).joints,

    asRecord(
      root.control
    ).joints,

  ];


  for (const candidate of possible) {

    if (
      Array.isArray(
        candidate
      )
    ) {

      return candidate.map(
        asRecord
      );
    }
  }


  return [];
}


function niceJointName(
  name: string,
): string {

  return name
    .replaceAll(
      "_",
      " "
    )
    .replace(
      /\b\w/g,
      value =>
        value.toUpperCase()
    );
}


export function CalibrationJointGraph({
  telemetry,
}: Props) {

  const telemetryRef =
    useRef(
      telemetry
    );


  const startedAtRef =
    useRef(
      performance.now()
    );


  const [
    selectedJoint,
    setSelectedJoint,
  ] =
    useState(
      ""
    );


  const [
    samples,
    setSamples,
  ] =
    useState<Sample[]>(
      []
    );


  const [
    latestQ,
    setLatestQ,
  ] =
    useState<number | null>(
      null
    );


  const [
    latestQdes,
    setLatestQdes,
  ] =
    useState<number | null>(
      null
    );


  telemetryRef.current =
    telemetry;


  const jointNames =
    useMemo(
      () => {

        return extractJoints(
          telemetry
        )
          .map(
            jointName
          )
          .filter(
            Boolean
          );

      },
      [
        telemetry,
      ]
    );


  useEffect(
    () => {

      if (
        selectedJoint
        &&
        jointNames.includes(
          selectedJoint
        )
      ) {

        return;
      }


      if (
        jointNames.length
        >
        0
      ) {

        setSelectedJoint(
          jointNames[
            0
          ]
        );

        setSamples(
          []
        );

        startedAtRef.current =
          performance.now();
      }

    },
    [
      jointNames,
      selectedJoint,
    ]
  );


  useEffect(
    () => {

      const timer =
        window.setInterval(
          () => {

            if (
              !selectedJoint
            ) {

              return;
            }


            const joints =
              extractJoints(
                telemetryRef.current
              );


            const joint =
              joints.find(
                item =>
                  jointName(
                    item
                  )
                  ===
                  selectedJoint
              );


            if (
              !joint
            ) {

              return;
            }


            const q =
              measuredPosition(
                joint
              );


            if (
              q === null
            ) {

              return;
            }


            const qdes =
              desiredPosition(
                joint,
                q,
              );


            const t =
              (
                performance.now()
                -
                startedAtRef.current
              )
              /
              1000.0;


            setLatestQ(
              q
            );

            setLatestQdes(
              qdes
            );


            setSamples(
              previous => {

                const next = [
                  ...previous,
                  {
                    t,
                    q,
                    qdes,
                  },
                ];


                const lowerTime =
                  Math.max(
                    0,
                    t
                    -
                    HISTORY_SECONDS
                  );


                return next.filter(
                  sample =>
                    sample.t
                    >=
                    lowerTime
                );
              }
            );

          },
          SAMPLE_PERIOD_MS,
        );


      return () => {

        window.clearInterval(
          timer
        );
      };

    },
    [
      selectedJoint,
    ]
  );


  const graph =
    useMemo(
      () => {

        const width =
          1000;

        const height =
          310;

        const left =
          62;

        const right =
          20;

        const top =
          22;

        const bottom =
          48;


        const plotWidth =
          width
          -
          left
          -
          right;


        const plotHeight =
          height
          -
          top
          -
          bottom;


        if (
          samples.length
          ===
          0
        ) {

          return {
            width,
            height,
            left,
            right,
            top,
            bottom,
            plotWidth,
            plotHeight,
            qPoints:
              "",

            qdesPoints:
              "",

            minY:
              -1,

            maxY:
              1,

            minT:
              0,

            maxT:
              HISTORY_SECONDS,
          };
        }


        const values =
          samples.flatMap(
            sample => [
              sample.q,
              sample.qdes,
            ]
          );


        let minY =
          Math.min(
            ...values
          );


        let maxY =
          Math.max(
            ...values
          );


        if (
          Math.abs(
            maxY
            -
            minY
          )
          <
          0.05
        ) {

          minY -=
            0.05;

          maxY +=
            0.05;
        }


        const padding =
          (
            maxY
            -
            minY
          )
          *
          0.10;


        minY -=
          padding;

        maxY +=
          padding;


        const latestTime =
          samples[
            samples.length
            -
            1
          ].t;


        const minT =
          Math.max(
            0,
            latestTime
            -
            HISTORY_SECONDS
          );


        const maxT =
          Math.max(
            HISTORY_SECONDS,
            latestTime
          );


        const x =
          (
            value: number
          ) => {

            const span =
              Math.max(
                0.001,
                maxT
                -
                minT
              );


            return (
              left
              +
              (
                (
                  value
                  -
                  minT
                )
                /
                span
              )
              *
              plotWidth
            );
          };


        const y =
          (
            value: number
          ) => {

            return (
              top
              +
              (
                1
                -
                (
                  (
                    value
                    -
                    minY
                  )
                  /
                  (
                    maxY
                    -
                    minY
                  )
                )
              )
              *
              plotHeight
            );
          };


        const qPoints =
          samples
            .map(
              sample =>
                `${
                  x(
                    sample.t
                  ).toFixed(
                    2
                  )
                },${
                  y(
                    sample.q
                  ).toFixed(
                    2
                  )
                }`
            )
            .join(
              " "
            );


        const qdesPoints =
          samples
            .map(
              sample =>
                `${
                  x(
                    sample.t
                  ).toFixed(
                    2
                  )
                },${
                  y(
                    sample.qdes
                  ).toFixed(
                    2
                  )
                }`
            )
            .join(
              " "
            );


        return {
          width,
          height,
          left,
          right,
          top,
          bottom,
          plotWidth,
          plotHeight,
          qPoints,
          qdesPoints,
          minY,
          maxY,
          minT,
          maxT,
        };

      },
      [
        samples,
      ]
    );


  const clear =
    () => {

      startedAtRef.current =
        performance.now();

      setSamples(
        []
      );
    };


  return (
    <section
      className="dashboard-card calibration-tracking-card"
    >

      <header
        className="calibration-graph-header"
      >

        <div>

          <div className="dashboard-card-title">
            Joint Position Tracking
          </div>

          <div className="dashboard-muted">
            Measured q and desired qdes versus time
          </div>

        </div>


        <div
          className="calibration-graph-controls"
        >

          <label>
            Joint

            <select
              value={
                selectedJoint
              }
              onChange={
                event => {

                  setSelectedJoint(
                    event.target.value
                  );

                  startedAtRef.current =
                    performance.now();

                  setSamples(
                    []
                  );
                }
              }
            >

              {
                jointNames.map(
                  name => (
                    <option
                      key={name}
                      value={name}
                    >
                      {
                        niceJointName(
                          name
                        )
                      }
                    </option>
                  )
                )
              }

            </select>
          </label>


          <button
            type="button"
            className="button"
            onClick={clear}
          >
            Clear Graph
          </button>

        </div>

      </header>


      <div
        className="calibration-live-values"
      >

        <div>
          <span>q</span>

          <strong>
            {
              latestQ === null
                ?
                "--"
                :
                `${latestQ.toFixed(4)} rad`
            }
          </strong>
        </div>


        <div>
          <span>qdes</span>

          <strong>
            {
              latestQdes === null
                ?
                "--"
                :
                `${latestQdes.toFixed(4)} rad`
            }
          </strong>
        </div>


        <div>
          <span>Error qdes − q</span>

          <strong>
            {
              (
                latestQ === null
                ||
                latestQdes === null
              )
                ?
                "--"
                :
                `${
                  (
                    latestQdes
                    -
                    latestQ
                  ).toFixed(
                    4
                  )
                } rad`
            }
          </strong>
        </div>

      </div>


      <div
        className="calibration-graph-wrap"
      >

        {
          jointNames.length
          ===
          0
          &&
          (
            <div
              className="calibration-graph-empty"
            >
              Waiting for joint telemetry...
            </div>
          )
        }


        <svg
          className="calibration-position-graph"
          viewBox={
            `0 0 ${
              graph.width
            } ${
              graph.height
            }`
          }
          role="img"
          aria-label="Joint measured and desired position over time"
        >

          <rect
            x={graph.left}
            y={graph.top}
            width={graph.plotWidth}
            height={graph.plotHeight}
            className="calibration-plot-background"
          />


          {
            [
              0,
              1,
              2,
              3,
              4,
            ].map(
              index => {

                const fraction =
                  index
                  /
                  4;


                const y =
                  graph.top
                  +
                  fraction
                  *
                  graph.plotHeight;


                const value =
                  graph.maxY
                  -
                  fraction
                  *
                  (
                    graph.maxY
                    -
                    graph.minY
                  );


                return (
                  <g
                    key={
                      `y-${index}`
                    }
                  >

                    <line
                      x1={graph.left}
                      y1={y}
                      x2={
                        graph.left
                        +
                        graph.plotWidth
                      }
                      y2={y}
                      className="calibration-grid-line"
                    />


                    <text
                      x={
                        graph.left
                        -
                        10
                      }
                      y={
                        y
                        +
                        4
                      }
                      textAnchor="end"
                      className="calibration-axis-label"
                    >
                      {
                        value.toFixed(
                          2
                        )
                      }
                    </text>

                  </g>
                );
              }
            )
          }


          {
            [
              0,
              1,
              2,
              3,
              4,
            ].map(
              index => {

                const fraction =
                  index
                  /
                  4;


                const x =
                  graph.left
                  +
                  fraction
                  *
                  graph.plotWidth;


                const value =
                  graph.minT
                  +
                  fraction
                  *
                  (
                    graph.maxT
                    -
                    graph.minT
                  );


                return (
                  <g
                    key={
                      `x-${index}`
                    }
                  >

                    <line
                      x1={x}
                      y1={graph.top}
                      x2={x}
                      y2={
                        graph.top
                        +
                        graph.plotHeight
                      }
                      className="calibration-grid-line"
                    />


                    <text
                      x={x}
                      y={
                        graph.height
                        -
                        18
                      }
                      textAnchor="middle"
                      className="calibration-axis-label"
                    >
                      {
                        value.toFixed(
                          1
                        )
                      }
                    </text>

                  </g>
                );
              }
            )
          }


          <text
            x={
              graph.left
              +
              graph.plotWidth
              /
              2
            }
            y={
              graph.height
              -
              3
            }
            textAnchor="middle"
            className="calibration-axis-title"
          >
            Time t (s)
          </text>


          <text
            x="15"
            y={
              graph.top
              +
              graph.plotHeight
              /
              2
            }
            textAnchor="middle"
            transform={
              `rotate(-90 15 ${
                graph.top
                +
                graph.plotHeight
                /
                2
              })`
            }
            className="calibration-axis-title"
          >
            Joint position (rad)
          </text>


          {
            graph.qPoints
            &&
            (
              <polyline
                points={
                  graph.qPoints
                }
                className="calibration-line-q"
              />
            )
          }


          {
            graph.qdesPoints
            &&
            (
              <polyline
                points={
                  graph.qdesPoints
                }
                className="calibration-line-qdes"
              />
            )
          }

        </svg>

      </div>


      <div
        className="calibration-graph-legend"
      >

        <span>
          <i className="legend-q" />
          q — measured
        </span>

        <span>
          <i className="legend-qdes" />
          qdes — desired
        </span>

        <span>
          History: 20 s
        </span>

        <span>
          Sample: 10 Hz
        </span>

      </div>

    </section>
  );
}
