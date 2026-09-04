import {
  useEffect,
  useRef,
  useState,
} from 'react';

import type {
  JointCommand,
  Telemetry,
} from '../types';

import {
  HumanoidMujocoRuntime,
} from '../mujoco/HumanoidMujocoRuntime';


const REAL_MODEL_URL =
  '/mujoco/asimo/xmls/asimov_integration.xml';


type ViewerState =
  | 'IDLE'
  | 'LOADING'
  | 'READY'
  | 'ERROR';


interface Props {
  telemetry: Telemetry;
  previewJoints?: JointCommand[];
}


export function MujocoLauncher({
  telemetry,
  previewJoints,
}: Props) {

  const [open, setOpen] =
    useState(false);

  const [viewerState, setViewerState] =
    useState<ViewerState>('IDLE');

  const [error, setError] =
    useState('');

  const hostRef =
    useRef<HTMLDivElement | null>(null);

  const runtimeRef =
    useRef<HumanoidMujocoRuntime | null>(null);


  useEffect(() => {

    if (!open || !hostRef.current) {
      return;
    }


    let cancelled = false;


    const start = async () => {

      setViewerState('LOADING');
      setError('');


      try {

        const response =
          await fetch(
            REAL_MODEL_URL,
            {
              cache: 'no-store',
            },
          );


        if (!response.ok) {

          throw new Error(
            `Model HTTP ${response.status}`,
          );
        }


        const xml =
          await response.text();


        if (
          cancelled
          ||
          !hostRef.current
        ) {

          return;
        }


        const runtime =
          new HumanoidMujocoRuntime(
            hostRef.current,
          );


        runtimeRef.current =
          runtime;


        await runtime.initialize(xml);


        if (cancelled) {

          runtime.dispose();
          runtimeRef.current = null;

          return;
        }


        /*
         * Initial pose:
         * preview pose when selected,
         * otherwise measured robot state.
         */

        if (
          previewJoints
          &&
          previewJoints.length > 0
        ) {

          runtime.applyTargetPose(
            Object.fromEntries(
              previewJoints.map(
                joint => [
                  joint.joint_name,
                  joint.position,
                ],
              ),
            ),
          );

        } else {

          runtime.applyMirrorState(
            telemetry.base,
            telemetry.joints,
          );
        }


        setViewerState('READY');

      } catch (reason) {

        if (cancelled) {
          return;
        }


        const message =
          reason instanceof Error
            ? reason.message
            : String(reason);


        setError(message);

        setViewerState('ERROR');
      }
    };


    void start();


    return () => {

      cancelled = true;

      runtimeRef.current?.dispose();

      runtimeRef.current = null;
    };

  }, [open]);


  /*
   * Update the real viewer while it is open.
   */

  useEffect(() => {

    const runtime =
      runtimeRef.current;


    if (
      viewerState !== 'READY'
      ||
      !runtime
    ) {

      return;
    }


    try {

      if (
        previewJoints
        &&
        previewJoints.length > 0
      ) {

        runtime.applyTargetPose(
          Object.fromEntries(
            previewJoints.map(
              joint => [
                joint.joint_name,
                joint.position,
              ],
            ),
          ),
        );

      } else {

        runtime.resetMirrorMode();

        runtime.applyMirrorState(
          telemetry.base,
          telemetry.joints,
        );
      }

    } catch {
      /*
       * MuJoCo visualization is optional and must never
       * interfere with Dashboard control/safety operation.
       */
    }

  }, [
    telemetry,
    previewJoints,
    viewerState,
  ]);


  const closeViewer = () => {

    runtimeRef.current?.dispose();

    runtimeRef.current = null;

    setOpen(false);

    setViewerState('IDLE');

    setError('');
  };


  return (
    <>

      <section className="card mujoco-launch-card">

        <div className="mujoco-launch-row">

          <div>

            <h3>
              Real Robot Simulation
            </h3>

            <p>
              ASIMOV real humanoid model · on-demand MuJoCo/WASM
            </p>

            <div className="mujoco-launch-model">
              asimo/xmls/asimov_integration.xml
            </div>

          </div>


          <button
            type="button"
            className="button primary mujoco-start-button"
            onClick={() => setOpen(true)}
          >
            START MUJOCO
          </button>

        </div>

      </section>


      {open && (

        <div className="mujoco-viewer-overlay">

          <section className="mujoco-viewer-shell">

            <header className="mujoco-viewer-header">

              <div>

                <h2>
                  Real Humanoid — MuJoCo
                </h2>

                <p>
                  {previewJoints?.length
                    ? 'POSE PREVIEW'
                    : 'REAL / MIRROR MODE'}
                  {' · '}
                  browser-side WASM
                </p>

              </div>


              <div className="mujoco-viewer-actions">

                <span
                  className={
                    viewerState === 'READY'
                      ? 'dashboard-status-ok'
                      : viewerState === 'ERROR'
                        ? 'dashboard-status-error'
                        : 'dashboard-status-warning'
                  }
                >
                  {viewerState}
                </span>


                <button
                  type="button"
                  className="button"
                  onClick={closeViewer}
                >
                  CLOSE
                </button>

              </div>

            </header>


            <div className="mujoco-viewer-stage">

              {viewerState === 'LOADING' && (

                <div className="mujoco-viewer-loading">
                  Loading real robot model…
                </div>

              )}


              {viewerState === 'ERROR' && (

                <div className="mujoco-viewer-error">

                  MuJoCo unavailable:
                  {' '}
                  {error}

                </div>

              )}


              <div
                ref={hostRef}
                className="mujoco-viewer-canvas"
              />

            </div>


            <footer className="mujoco-viewer-footer">

              <span>
                Model: ASIMOV
              </span>

              <span>
                Measured joints: {telemetry.joints.length}
              </span>

              <span>
                Drag: orbit · Wheel: zoom
              </span>

            </footer>

          </section>

        </div>

      )}

    </>
  );
}
