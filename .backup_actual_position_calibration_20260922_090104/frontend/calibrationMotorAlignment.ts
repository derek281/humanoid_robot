export {};

/*
 * Calibration motor selector visual alignment V3
 *
 * Purpose:
 *   Align each existing Calibration selector button with the
 *   physical motor/joint location visible in robot1.png.
 *
 * This is presentation only.
 * It does not:
 *   - change calibration YAML
 *   - issue CAN commands
 *   - publish ROS data
 *   - submit JTC goals
 *   - change authorization/controller state
 */

type Side =
  | 'left'
  | 'right'
  | 'center';

type MotorPlacement = {
  code: string;

  /*
   * Position inside the rendered robot1.png element.
   * 0.0 = left/top, 1.0 = right/bottom.
   *
   * These values are calibrated against the currently rendered
   * robot image, including its transparent image margins.
   */
  anchorX: number;
  anchorY: number;

  side: Side;

  /*
   * Multiplier for the standard side-button separation.
   * 1.0 gives roughly 50–58 px at the current dashboard scale.
   */
  distance?: number;

  /*
   * Center-joint button offsets.
   */
  dx?: number;
  dy?: number;
};

/*
 * IMPORTANT
 *
 * The previous patch used approximate body-zone coordinates
 * (e.g. shoulder around x=0.31/0.69).  In robot1.png the visible
 * humanoid occupies only the central part of the image canvas,
 * so those anchors landed outside the physical motors.
 *
 * V3 uses the actual visible motor centers.
 */
const MOTOR_LAYOUT: readonly MotorPlacement[] = [
  /*
   * CENTER
   */
  {
    code: 'NY',
    anchorX: 0.500,
    anchorY: 0.148,
    side: 'center',
    dx: -24,
    dy: -18,
  },
  {
    code: 'NP',
    anchorX: 0.500,
    anchorY: 0.190,
    side: 'center',
    dx: 28,
    dy: 0,
  },

  /*
   * LEFT ARM
   *
   * The three shoulder axes are intentionally fanned through the
   * visible shoulder motor assembly instead of placing their dots
   * in empty background space.
   */
  {
    code: 'LSR',
    anchorX: 0.395,
    anchorY: 0.203,
    side: 'left',
    distance: 1.00,
  },
  {
    code: 'LSP',
    anchorX: 0.392,
    anchorY: 0.235,
    side: 'left',
    distance: 1.00,
  },
  {
    code: 'LSY',
    anchorX: 0.385,
    anchorY: 0.273,
    side: 'left',
    distance: 0.98,
  },
  {
    code: 'LE',
    anchorX: 0.370,
    anchorY: 0.343,
    side: 'left',
    distance: 0.92,
  },

  /*
   * RIGHT ARM
   */
  {
    code: 'RSR',
    anchorX: 0.605,
    anchorY: 0.203,
    side: 'right',
    distance: 1.00,
  },
  {
    code: 'RSP',
    anchorX: 0.608,
    anchorY: 0.235,
    side: 'right',
    distance: 1.00,
  },
  {
    code: 'RSY',
    anchorX: 0.615,
    anchorY: 0.273,
    side: 'right',
    distance: 0.98,
  },
  {
    code: 'RE',
    anchorX: 0.630,
    anchorY: 0.343,
    side: 'right',
    distance: 0.92,
  },

  /*
   * WAIST
   */
  {
    code: 'WY',
    anchorX: 0.500,
    anchorY: 0.430,
    side: 'center',
    dx: 0,
    dy: -18,
  },

  /*
   * LEFT HIP / LEG
   */
  {
    code: 'LHR',
    anchorX: 0.455,
    anchorY: 0.435,
    side: 'left',
    distance: 0.78,
  },
  {
    code: 'LHP',
    anchorX: 0.447,
    anchorY: 0.475,
    side: 'left',
    distance: 0.78,
  },
  {
    code: 'LHY',
    anchorX: 0.440,
    anchorY: 0.515,
    side: 'left',
    distance: 0.78,
  },
  {
    code: 'LK',
    anchorX: 0.438,
    anchorY: 0.623,
    side: 'left',
    distance: 0.82,
  },
  {
    code: 'LAP',
    anchorX: 0.435,
    anchorY: 0.840,
    side: 'left',
    distance: 0.82,
  },
  {
    code: 'LAR',
    anchorX: 0.425,
    anchorY: 0.895,
    side: 'left',
    distance: 0.82,
  },

  /*
   * RIGHT HIP / LEG
   */
  {
    code: 'RHR',
    anchorX: 0.545,
    anchorY: 0.435,
    side: 'right',
    distance: 0.78,
  },
  {
    code: 'RHP',
    anchorX: 0.553,
    anchorY: 0.475,
    side: 'right',
    distance: 0.78,
  },
  {
    code: 'RHY',
    anchorX: 0.560,
    anchorY: 0.515,
    side: 'right',
    distance: 0.78,
  },
  {
    code: 'RK',
    anchorX: 0.562,
    anchorY: 0.623,
    side: 'right',
    distance: 0.82,
  },
  {
    code: 'RAP',
    anchorX: 0.565,
    anchorY: 0.840,
    side: 'right',
    distance: 0.82,
  },
  {
    code: 'RAR',
    anchorX: 0.575,
    anchorY: 0.895,
    side: 'right',
    distance: 0.82,
  },
];

const MOTOR_CODES =
  new Set(
    MOTOR_LAYOUT.map(
      (item) => item.code,
    ),
  );

const SVG_NS =
  'http://www.w3.org/2000/svg';

function normalizedButtonText(
  button: HTMLButtonElement,
): string {
  return (
    button.textContent
    ?? ''
  )
    .replace(
      /\s+/g,
      ' ',
    )
    .trim()
    .toUpperCase();
}

function collectMotorButtons(
  root: HTMLElement,
): Map<string, HTMLButtonElement> {
  const result =
    new Map<string, HTMLButtonElement>();

  root
    .querySelectorAll<HTMLButtonElement>(
      'button',
    )
    .forEach(
      (button) => {
        const text =
          normalizedButtonText(
            button,
          );

        if (
          MOTOR_CODES.has(
            text,
          )
          && !result.has(
            text,
          )
        ) {
          result.set(
            text,
            button,
          );
        }
      },
    );

  return result;
}

function isRobotImage(
  image: HTMLImageElement,
): boolean {
  const src =
    (
      image.getAttribute(
        'src',
      )
      ?? image.src
      ?? ''
    ).toLowerCase();

  const alt =
    (
      image.getAttribute(
        'alt',
      )
      ?? ''
    ).toLowerCase();

  return (
    src.includes(
      'robot1.png',
    )
    || (
      alt.includes(
        'robot',
      )
      && (
        alt.includes(
          'calibration',
        )
        || alt.includes(
          'joint',
        )
      )
    )
  );
}

function discoverTarget(): {
  stage: HTMLElement;
  image: HTMLImageElement;
  buttons: Map<string, HTMLButtonElement>;
} | null {
  const images =
    Array.from(
      document.querySelectorAll<HTMLImageElement>(
        'img',
      ),
    )
      .filter(
        isRobotImage,
      );

  for (
    const image
    of images
  ) {
    let node:
      | HTMLElement
      | null =
        image.parentElement;

    let depth = 0;

    while (
      node
      && depth < 9
    ) {
      const buttons =
        collectMotorButtons(
          node,
        );

      if (
        buttons.size >= 20
      ) {
        return {
          stage: node,
          image,
          buttons,
        };
      }

      node =
        node.parentElement;

      depth += 1;
    }
  }

  return null;
}

function ensureStyle(): void {
  const ID =
    'calibration-motor-alignment-style-v3';

  if (
    document.getElementById(
      ID,
    )
  ) {
    return;
  }

  const style =
    document.createElement(
      'style',
    );

  style.id = ID;

  style.textContent = `
[data-calibration-motor-stage-v3="true"] {
  isolation: isolate;
}

[data-calibration-motor-code-v3] {
  position: absolute !important;
  z-index: 8 !important;
  margin: 0 !important;

  transform:
    translate(-50%, -50%) !important;

  transition:
    left 120ms ease,
    top 120ms ease,
    box-shadow 120ms ease !important;
}

.calibration-motor-link-layer-v3 {
  position: absolute;
  inset: 0;

  width: 100%;
  height: 100%;

  overflow: visible;

  pointer-events: none;
  z-index: 6;
}

.calibration-motor-link-v3 {
  fill: none;
  stroke: rgba(105, 199, 242, 0.78);
  stroke-width: 1.15;
  vector-effect: non-scaling-stroke;
}

.calibration-motor-anchor-v3 {
  fill: #0d1d2a;
  stroke: #8edcff;
  stroke-width: 1.35;
  vector-effect: non-scaling-stroke;
}

.calibration-motor-anchor-core-v3 {
  fill: #e6f8ff;
}

[data-calibration-motor-code-v3].is-selected {
  z-index: 11 !important;
}
`;

  document.head.appendChild(
    style,
  );
}

function ensureOverlay(
  stage: HTMLElement,
): SVGSVGElement {
  let svg =
    stage.querySelector<SVGSVGElement>(
      ':scope > svg.calibration-motor-link-layer-v3',
    );

  if (
    !svg
  ) {
    svg =
      document.createElementNS(
        SVG_NS,
        'svg',
      );

    svg.classList.add(
      'calibration-motor-link-layer-v3',
    );

    svg.setAttribute(
      'aria-hidden',
      'true',
    );

    stage.appendChild(
      svg,
    );
  }

  return svg;
}

function clamp(
  value: number,
  minimum: number,
  maximum: number,
): number {
  return Math.max(
    minimum,
    Math.min(
      maximum,
      value,
    ),
  );
}

function drawConnection(
  svg: SVGSVGElement,
  anchorX: number,
  anchorY: number,
  buttonX: number,
  buttonY: number,
): void {
  /*
   * Horizontal-first geometry.
   *
   * It makes the relation between button and motor immediately
   * readable and avoids the long diagonal lines from V2.
   */
  const direction =
    buttonX < anchorX
      ? -1
      : 1;

  const horizontalGap =
    Math.abs(
      anchorX
      - buttonX,
    );

  const elbowX =
    anchorX
    - direction
    * Math.min(
      12,
      horizontalGap * 0.28,
    );

  const path =
    document.createElementNS(
      SVG_NS,
      'path',
    );

  path.setAttribute(
    'class',
    'calibration-motor-link-v3',
  );

  path.setAttribute(
    'd',
    [
      `M ${anchorX} ${anchorY}`,
      `L ${elbowX} ${anchorY}`,
      `L ${buttonX} ${buttonY}`,
    ].join(
      ' ',
    ),
  );

  svg.appendChild(
    path,
  );

  const outer =
    document.createElementNS(
      SVG_NS,
      'circle',
    );

  outer.setAttribute(
    'class',
    'calibration-motor-anchor-v3',
  );

  outer.setAttribute(
    'cx',
    String(
      anchorX,
    ),
  );

  outer.setAttribute(
    'cy',
    String(
      anchorY,
    ),
  );

  outer.setAttribute(
    'r',
    '4.1',
  );

  svg.appendChild(
    outer,
  );

  const core =
    document.createElementNS(
      SVG_NS,
      'circle',
    );

  core.setAttribute(
    'class',
    'calibration-motor-anchor-core-v3',
  );

  core.setAttribute(
    'cx',
    String(
      anchorX,
    ),
  );

  core.setAttribute(
    'cy',
    String(
      anchorY,
    ),
  );

  core.setAttribute(
    'r',
    '1.6',
  );

  svg.appendChild(
    core,
  );
}

function alignMotors(): boolean {
  const target =
    discoverTarget();

  if (
    !target
  ) {
    return false;
  }

  const {
    stage,
    image,
    buttons,
  } = target;

  ensureStyle();

  const stageStyle =
    window.getComputedStyle(
      stage,
    );

  if (
    stageStyle.position
    === 'static'
  ) {
    stage.style.position =
      'relative';
  }

  stage.dataset.calibrationMotorStageV3 =
    'true';

  const stageRect =
    stage.getBoundingClientRect();

  const imageRect =
    image.getBoundingClientRect();

  if (
    stageRect.width < 1
    || stageRect.height < 1
    || imageRect.width < 1
    || imageRect.height < 1
  ) {
    return false;
  }

  const imageLeft =
    imageRect.left
    - stageRect.left;

  const imageTop =
    imageRect.top
    - stageRect.top;

  /*
   * Around 55 px on the screenshot supplied for V3.
   * Scales down/up with the robot visual but stays bounded.
   */
  const sideDistance =
    clamp(
      imageRect.width
      * 0.085,
      42,
      58,
    );

  const overlay =
    ensureOverlay(
      stage,
    );

  overlay.setAttribute(
    'viewBox',
    `0 0 ${stageRect.width} ${stageRect.height}`,
  );

  overlay.setAttribute(
    'preserveAspectRatio',
    'none',
  );

  overlay.replaceChildren();

  for (
    const placement
    of MOTOR_LAYOUT
  ) {
    const button =
      buttons.get(
        placement.code,
      );

    if (
      !button
    ) {
      continue;
    }

    const anchorX =
      imageLeft
      + imageRect.width
      * placement.anchorX;

    const anchorY =
      imageTop
      + imageRect.height
      * placement.anchorY;

    let buttonX =
      anchorX;

    let buttonY =
      anchorY;

    if (
      placement.side
      === 'left'
    ) {
      buttonX -=
        sideDistance
        * (
          placement.distance
          ?? 1
        );
    } else if (
      placement.side
      === 'right'
    ) {
      buttonX +=
        sideDistance
        * (
          placement.distance
          ?? 1
        );
    } else {
      buttonX +=
        placement.dx
        ?? 0;

      buttonY +=
        placement.dy
        ?? 0;
    }

    buttonX =
      clamp(
        buttonX,
        25,
        stageRect.width - 25,
      );

    buttonY =
      clamp(
        buttonY,
        17,
        stageRect.height - 17,
      );

    button.dataset.calibrationMotorCodeV3 =
      placement.code;

    button.style.left =
      `${buttonX}px`;

    button.style.top =
      `${buttonY}px`;

    /*
     * Center buttons are already directly adjacent to their motor.
     * Side buttons get short leaders.
     */
    if (
      placement.side
      !== 'center'
    ) {
      drawConnection(
        overlay,
        anchorX,
        anchorY,
        buttonX,
        buttonY,
      );
    } else {
      const ring =
        document.createElementNS(
          SVG_NS,
          'circle',
        );

      ring.setAttribute(
        'class',
        'calibration-motor-anchor-v3',
      );

      ring.setAttribute(
        'cx',
        String(
          anchorX,
        ),
      );

      ring.setAttribute(
        'cy',
        String(
          anchorY,
        ),
      );

      ring.setAttribute(
        'r',
        '3.7',
      );

      overlay.appendChild(
        ring,
      );
    }
  }

  return true;
}

let scheduled = false;

let resizeObserver:
  | ResizeObserver
  | null =
    null;

let observedStage:
  | HTMLElement
  | null =
    null;

function scheduleAlignment(): void {
  if (
    scheduled
  ) {
    return;
  }

  scheduled = true;

  window.requestAnimationFrame(
    () => {
      scheduled = false;

      const aligned =
        alignMotors();

      if (
        !aligned
      ) {
        return;
      }

      const target =
        discoverTarget();

      if (
        !target
      ) {
        return;
      }

      if (
        target.stage
        === observedStage
      ) {
        return;
      }

      resizeObserver?.disconnect();

      observedStage =
        target.stage;

      resizeObserver =
        new ResizeObserver(
          () => {
            scheduleAlignment();
          },
        );

      resizeObserver.observe(
        target.stage,
      );

      resizeObserver.observe(
        target.image,
      );
    },
  );
}

function start(): void {
  scheduleAlignment();

  const observer =
    new MutationObserver(
      () => {
        scheduleAlignment();
      },
    );

  observer.observe(
    document.documentElement,
    {
      childList: true,
      subtree: true,
    },
  );

  window.addEventListener(
    'resize',
    scheduleAlignment,
    {
      passive: true,
    },
  );
}

if (
  document.readyState
  === 'loading'
) {
  document.addEventListener(
    'DOMContentLoaded',
    start,
    {
      once: true,
    },
  );
} else {
  start();
}
