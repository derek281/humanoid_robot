/*
 * Calibration motor-button visual alignment.
 *
 * Frontend-only:
 *   - does not change calibration data
 *   - does not send CAN commands
 *   - does not send JTC goals
 *   - does not alter controller state
 *
 * The current Calibration page already owns selection/click behavior.
 * This module only repositions the existing 23 selector buttons and
 * draws visual leader lines to the corresponding robot joints.
 */

type Side = 'left' | 'right' | 'center';

type MotorPlacement = {
  code: string;
  anchorX: number;
  anchorY: number;
  side: Side;
  xBias?: number;
  yBias?: number;
  distanceScale?: number;
};

/*
 * Anchor coordinates are normalized against the rendered robot1.png
 * element.  They intentionally follow the visible motor/joint centers,
 * not arbitrary rows around the image.
 *
 * L/R follow the dashboard's existing visual convention:
 * left-joint buttons remain on the left side of the robot image and
 * right-joint buttons remain on the right side.
 */
const MOTOR_LAYOUT: readonly MotorPlacement[] = [
  { code: 'NY',  anchorX: 0.50, anchorY: 0.145, side: 'center', xBias: -20, yBias: -14 },
  { code: 'NP',  anchorX: 0.50, anchorY: 0.190, side: 'center', xBias:  22, yBias:  -2 },

  { code: 'LSR', anchorX: 0.31, anchorY: 0.205, side: 'left',  distanceScale: 0.36 },
  { code: 'LSP', anchorX: 0.275, anchorY: 0.255, side: 'left', distanceScale: 0.38 },
  { code: 'LSY', anchorX: 0.235, anchorY: 0.315, side: 'left', distanceScale: 0.39 },
  { code: 'LE',  anchorX: 0.185, anchorY: 0.405, side: 'left', distanceScale: 0.40 },

  { code: 'RSR', anchorX: 0.69, anchorY: 0.205, side: 'right', distanceScale: 0.36 },
  { code: 'RSP', anchorX: 0.725, anchorY: 0.255, side: 'right', distanceScale: 0.38 },
  { code: 'RSY', anchorX: 0.765, anchorY: 0.315, side: 'right', distanceScale: 0.39 },
  { code: 'RE',  anchorX: 0.815, anchorY: 0.405, side: 'right', distanceScale: 0.40 },

  { code: 'WY',  anchorX: 0.50, anchorY: 0.455, side: 'center', yBias: -6 },

  { code: 'LHR', anchorX: 0.385, anchorY: 0.525, side: 'left', distanceScale: 0.32 },
  { code: 'LHP', anchorX: 0.355, anchorY: 0.565, side: 'left', distanceScale: 0.34 },
  { code: 'LHY', anchorX: 0.375, anchorY: 0.605, side: 'left', distanceScale: 0.34 },
  { code: 'LK',  anchorX: 0.365, anchorY: 0.710, side: 'left', distanceScale: 0.34 },
  { code: 'LAP', anchorX: 0.350, anchorY: 0.845, side: 'left', distanceScale: 0.34 },
  { code: 'LAR', anchorX: 0.305, anchorY: 0.915, side: 'left', distanceScale: 0.34 },

  { code: 'RHR', anchorX: 0.615, anchorY: 0.525, side: 'right', distanceScale: 0.32 },
  { code: 'RHP', anchorX: 0.645, anchorY: 0.565, side: 'right', distanceScale: 0.34 },
  { code: 'RHY', anchorX: 0.625, anchorY: 0.605, side: 'right', distanceScale: 0.34 },
  { code: 'RK',  anchorX: 0.635, anchorY: 0.710, side: 'right', distanceScale: 0.34 },
  { code: 'RAP', anchorX: 0.650, anchorY: 0.845, side: 'right', distanceScale: 0.34 },
  { code: 'RAR', anchorX: 0.695, anchorY: 0.915, side: 'right', distanceScale: 0.34 },
];

const MOTOR_CODES = new Set(
  MOTOR_LAYOUT.map((item) => item.code),
);

const SVG_NS = 'http://www.w3.org/2000/svg';

function normalizedButtonText(
  button: HTMLButtonElement,
): string {
  return (button.textContent ?? '')
    .replace(/\s+/g, ' ')
    .trim()
    .toUpperCase();
}

function matchingButtons(
  root: HTMLElement,
): Map<string, HTMLButtonElement> {
  const result = new Map<string, HTMLButtonElement>();

  root
    .querySelectorAll<HTMLButtonElement>('button')
    .forEach((button) => {
      const text = normalizedButtonText(button);

      if (
        MOTOR_CODES.has(text)
        && !result.has(text)
      ) {
        result.set(text, button);
      }
    });

  return result;
}

function findCalibrationStage(): {
  stage: HTMLElement;
  image: HTMLImageElement;
  buttons: Map<string, HTMLButtonElement>;
} | null {
  const images = Array.from(
    document.querySelectorAll<HTMLImageElement>('img'),
  ).filter((image) => {
    const source = (
      image.getAttribute('src')
      ?? image.src
      ?? ''
    ).toLowerCase();

    const alt = (
      image.getAttribute('alt')
      ?? ''
    ).toLowerCase();

    return (
      source.includes('robot1.png')
      || (
        alt.includes('robot')
        && alt.includes('calibration')
      )
    );
  });

  for (const image of images) {
    let node: HTMLElement | null = image.parentElement;
    let depth = 0;

    while (node && depth < 8) {
      const buttons = matchingButtons(node);

      /*
       * 23 command-joint selectors are expected.
       * Use >=20 so a temporary conditional render does not block alignment.
       */
      if (buttons.size >= 20) {
        return {
          stage: node,
          image,
          buttons,
        };
      }

      node = node.parentElement;
      depth += 1;
    }
  }

  return null;
}

function ensureStyle(): void {
  if (
    document.getElementById(
      'calibration-motor-alignment-style',
    )
  ) {
    return;
  }

  const style = document.createElement('style');
  style.id = 'calibration-motor-alignment-style';

  style.textContent = `
[data-calibration-motor-stage="true"] {
  isolation: isolate;
}

[data-calibration-motor-code] {
  position: absolute !important;
  z-index: 7 !important;
  margin: 0 !important;
  transform: translate(-50%, -50%) !important;
  transition:
    left 150ms ease,
    top 150ms ease,
    box-shadow 150ms ease !important;
}

.calibration-motor-link-layer {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  overflow: visible;
  pointer-events: none;
  z-index: 5;
}

.calibration-motor-link {
  stroke: rgba(93, 185, 229, 0.72);
  stroke-width: 1.15;
  vector-effect: non-scaling-stroke;
}

.calibration-motor-anchor-ring {
  fill: #101d29;
  stroke: #8ad7ff;
  stroke-width: 1.25;
  vector-effect: non-scaling-stroke;
}

.calibration-motor-anchor-core {
  fill: #d9f4ff;
}

[data-calibration-motor-code].is-selected {
  z-index: 9 !important;
}
`;

  document.head.appendChild(style);
}

function ensureOverlay(
  stage: HTMLElement,
): SVGSVGElement {
  let svg = stage.querySelector<SVGSVGElement>(
    ':scope > svg.calibration-motor-link-layer',
  );

  if (!svg) {
    svg = document.createElementNS(
      SVG_NS,
      'svg',
    );

    svg.classList.add(
      'calibration-motor-link-layer',
    );

    svg.setAttribute(
      'aria-hidden',
      'true',
    );

    stage.appendChild(svg);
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

function alignCalibrationMotors(): boolean {
  const target = findCalibrationStage();

  if (!target) {
    return false;
  }

  const {
    stage,
    image,
    buttons,
  } = target;

  ensureStyle();

  const computed = window.getComputedStyle(stage);

  if (computed.position === 'static') {
    stage.style.position = 'relative';
  }

  stage.dataset.calibrationMotorStage = 'true';

  image.style.position = 'relative';

  const stageRect = stage.getBoundingClientRect();
  const imageRect = image.getBoundingClientRect();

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
   * Horizontal label separation scales with the rendered robot image
   * so the layout remains usable across dashboard widths.
   */
  const baseDistance = clamp(
    imageRect.width * 0.36,
    42,
    78,
  );

  const overlay = ensureOverlay(stage);

  overlay.setAttribute(
    'viewBox',
    `0 0 ${stageRect.width} ${stageRect.height}`,
  );

  overlay.setAttribute(
    'preserveAspectRatio',
    'none',
  );

  overlay.replaceChildren();

  for (const placement of MOTOR_LAYOUT) {
    const button = buttons.get(
      placement.code,
    );

    if (!button) {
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

    let buttonX = anchorX;
    let buttonY = anchorY;

    if (placement.side === 'left') {
      buttonX -= (
        baseDistance
        * (
          placement.distanceScale
          ?? 1
        )
      );
    } else if (placement.side === 'right') {
      buttonX += (
        baseDistance
        * (
          placement.distanceScale
          ?? 1
        )
      );
    }

    buttonX += (
      placement.xBias
      ?? 0
    );

    buttonY += (
      placement.yBias
      ?? 0
    );

    /*
     * Keep buttons inside the visual stage even on narrower windows.
     */
    buttonX = clamp(
      buttonX,
      26,
      stageRect.width - 26,
    );

    buttonY = clamp(
      buttonY,
      18,
      stageRect.height - 18,
    );

    button.dataset.calibrationMotorCode =
      placement.code;

    button.dataset.calibrationMotorSide =
      placement.side;

    button.style.left =
      `${buttonX}px`;

    button.style.top =
      `${buttonY}px`;

    const line =
      document.createElementNS(
        SVG_NS,
        'line',
      );

    line.setAttribute(
      'class',
      'calibration-motor-link',
    );

    line.setAttribute(
      'x1',
      String(anchorX),
    );

    line.setAttribute(
      'y1',
      String(anchorY),
    );

    line.setAttribute(
      'x2',
      String(buttonX),
    );

    line.setAttribute(
      'y2',
      String(buttonY),
    );

    overlay.appendChild(line);

    const ring =
      document.createElementNS(
        SVG_NS,
        'circle',
      );

    ring.setAttribute(
      'class',
      'calibration-motor-anchor-ring',
    );

    ring.setAttribute(
      'cx',
      String(anchorX),
    );

    ring.setAttribute(
      'cy',
      String(anchorY),
    );

    ring.setAttribute(
      'r',
      '4.2',
    );

    overlay.appendChild(ring);

    const core =
      document.createElementNS(
        SVG_NS,
        'circle',
      );

    core.setAttribute(
      'class',
      'calibration-motor-anchor-core',
    );

    core.setAttribute(
      'cx',
      String(anchorX),
    );

    core.setAttribute(
      'cy',
      String(anchorY),
    );

    core.setAttribute(
      'r',
      '1.7',
    );

    overlay.appendChild(core);
  }

  return true;
}

let resizeObserver: ResizeObserver | null = null;
let observedStage: HTMLElement | null = null;
let scheduled = false;

function scheduleAlignment(): void {
  if (scheduled) {
    return;
  }

  scheduled = true;

  window.requestAnimationFrame(() => {
    scheduled = false;

    const aligned =
      alignCalibrationMotors();

    if (!aligned) {
      return;
    }

    const target =
      findCalibrationStage();

    if (
      !target
      || target.stage === observedStage
    ) {
      return;
    }

    resizeObserver?.disconnect();

    observedStage =
      target.stage;

    resizeObserver =
      new ResizeObserver(() => {
        scheduleAlignment();
      });

    resizeObserver.observe(
      target.stage,
    );

    resizeObserver.observe(
      target.image,
    );
  });
}

function startMotorAlignment(): void {
  scheduleAlignment();

  const observer =
    new MutationObserver(() => {
      scheduleAlignment();
    });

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
  document.readyState === 'loading'
) {
  document.addEventListener(
    'DOMContentLoaded',
    startMotorAlignment,
    {
      once: true,
    },
  );
} else {
  startMotorAlignment();
}
