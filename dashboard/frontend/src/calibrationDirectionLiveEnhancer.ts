export {};

/*
 * Calibration Dashboard enhancement:
 *
 * 01 · CAN / Motor Mapping:
 *   - editable Direction +1 / -1
 *
 * 02 · CALIBRATE Adjustment:
 *   - RAW ENCOS POSITION automatically follows the currently selected
 *     CAN number + Motor ID.
 *
 * The backend source is passive receive-only CAN feedback.
 */

type MappingControls = {
  card: HTMLElement;
  canSelect: HTMLSelectElement;
  motorInput: HTMLInputElement;
};

type LiveMotorResponse = {
  ok: boolean;
  available: boolean;
  fresh: boolean;
  can_number: number;
  can_interface?: string | null;
  motor_id: number;
  raw_position_rad?: number | null;
  age_sec?: number | null;
  observer_error?: string | null;
};

const API_BASE =
  `${window.location.protocol}//${window.location.hostname}:8000`;

const STYLE_ID =
  'calibration-direction-live-style-v1';

let pollingBusy = false;
let lastDirectionJoint = '';

function compactText(
  node: Element | null,
): string {
  return (
    node?.textContent
    ?? ''
  )
    .replace(
      /\s+/g,
      ' ',
    )
    .trim();
}

function findSmallestCard(
  phrase: string,
): HTMLElement | null {
  const upper =
    phrase.toUpperCase();

  const candidates =
    Array.from(
      document.querySelectorAll<HTMLElement>(
        'section, article, div',
      ),
    )
      .filter(
        (node) =>
          compactText(
            node,
          )
            .toUpperCase()
            .includes(
              upper,
            ),
      )
      .sort(
        (a, b) =>
          a.querySelectorAll('*').length
          - b.querySelectorAll('*').length,
      );

  return candidates[0] ?? null;
}

function findSelectedJoint(): string {
  const candidates =
    Array.from(
      document.querySelectorAll<HTMLElement>(
        'h1, h2, h3, strong, code',
      ),
    );

  for (const node of candidates) {
    const value =
      compactText(
        node,
      );

    if (
      /^[a-z][a-z0-9_]*_joint$/.test(
        value,
      )
    ) {
      const parent =
        node.closest(
          'section, article, div',
        );

      if (
        parent
        && compactText(
          parent,
        )
          .toUpperCase()
          .includes(
            'SELECTED-JOINT CALIBRATION',
          )
      ) {
        return value;
      }
    }
  }

  return '';
}

function getMappingControls():
  | MappingControls
  | null {
  const card =
    findSmallestCard(
      'CAN / MOTOR MAPPING',
    );

  if (!card) {
    return null;
  }

  const canSelect =
    card.querySelector<HTMLSelectElement>(
      'select',
    );

  const inputs =
    Array.from(
      card.querySelectorAll<HTMLInputElement>(
        'input',
      ),
    );

  const motorInput =
    inputs.find(
      (input) =>
        compactText(
          input.parentElement,
        )
          .toUpperCase()
          .includes(
            'MOTOR ID',
          ),
    )
    ?? inputs.find(
      (input) =>
        input.type === 'number',
    )
    ?? inputs[0];

  if (
    !canSelect
    || !motorInput
  ) {
    return null;
  }

  return {
    card,
    canSelect,
    motorInput,
  };
}

function getRawPositionInput():
  | HTMLInputElement
  | null {
  const card =
    findSmallestCard(
      'CALIBRATE ADJUSTMENT',
    );

  if (!card) {
    return null;
  }

  return (
    Array.from(
      card.querySelectorAll<HTMLInputElement>(
        'input',
      ),
    )
      .find(
        (input) =>
          input.type === 'number',
      )
    ?? null
  );
}

function parseCanNumber(
  select: HTMLSelectElement,
): number | null {
  const text =
    select.value
    || compactText(
      select.options[
        select.selectedIndex
      ],
    );

  const match =
    text.match(
      /(\d+)/,
    );

  if (!match) {
    return null;
  }

  const value =
    Number(
      match[1],
    );

  return Number.isInteger(
    value,
  )
    ? value
    : null;
}

function parseMotorId(
  input: HTMLInputElement,
): number | null {
  const value =
    Number(
      input.value,
    );

  return (
    Number.isInteger(
      value,
    )
    && value > 0
  )
    ? value
    : null;
}

function setReactNumberInput(
  input: HTMLInputElement,
  value: number,
): void {
  const setter =
    Object.getOwnPropertyDescriptor(
      HTMLInputElement.prototype,
      'value',
    )?.set;

  setter?.call(
    input,
    value.toFixed(
      6,
    ),
  );

  input.dispatchEvent(
    new Event(
      'input',
      {
        bubbles: true,
      },
    ),
  );

  input.dispatchEvent(
    new Event(
      'change',
      {
        bubbles: true,
      },
    ),
  );
}

function extractDirection(
  value: unknown,
  depth = 0,
): number | null {
  if (
    depth > 5
    || !value
    || typeof value !== 'object'
  ) {
    return null;
  }

  const record =
    value as Record<
      string,
      unknown
    >;

  if (
    record.direction === 1
    || record.direction === -1
  ) {
    return record.direction;
  }

  for (
    const child
    of Object.values(
      record,
    )
  ) {
    const result =
      extractDirection(
        child,
        depth + 1,
      );

    if (
      result !== null
    ) {
      return result;
    }
  }

  return null;
}

function ensureStyles(): void {
  if (
    document.getElementById(
      STYLE_ID,
    )
  ) {
    return;
  }

  const style =
    document.createElement(
      'style',
    );

  style.id =
    STYLE_ID;

  style.textContent = `
.calibration-live-direction-field {
  display: grid;
  gap: 7px;
  margin-top: 14px;
}

.calibration-live-direction-field > label {
  color: #8ea4b8;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: .04em;
}

.calibration-live-direction-control {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 9px;
}

.calibration-live-direction-control select {
  width: 100%;
  min-height: 38px;
  padding: 0 12px;
  border: 1px solid #225d7d;
  border-radius: 8px;
  background: #071725;
  color: #edf8ff;
}

.calibration-live-direction-help {
  color: #8298aa;
  font-size: 10px;
  line-height: 1.45;
}

.calibration-live-motor-status {
  margin-top: 8px;
  padding: 8px 10px;
  border: 1px solid #29404f;
  border-radius: 7px;
  background: rgba(7, 20, 31, .75);
  color: #91a8ba;
  font-size: 10px;
}

.calibration-live-motor-status.is-live {
  border-color: rgba(74, 203, 151, .45);
  color: #74deb2;
}

.calibration-live-motor-status.is-waiting {
  border-color: rgba(255, 193, 73, .38);
  color: #e7bd65;
}

.calibration-live-motor-status.is-error {
  border-color: rgba(255, 104, 104, .42);
  color: #ff9b9b;
}

[data-live-encos-position="true"] {
  border-color: #2b769d !important;
}
`;

  document.head.appendChild(
    style,
  );
}

async function loadDirection(
  jointName: string,
  select: HTMLSelectElement,
): Promise<void> {
  try {
    const response =
      await fetch(
        `${API_BASE}/api/calibration/joints/${
          encodeURIComponent(
            jointName,
          )
        }`,
        {
          cache: 'no-store',
        },
      );

    if (!response.ok) {
      return;
    }

    const data =
      await response.json();

    const direction =
      extractDirection(
        data,
      );

    if (
      direction === 1
      || direction === -1
    ) {
      select.value =
        String(
          direction,
        );
    }
  } catch {
    // Keep current UI value when backend is temporarily unavailable.
  }
}

function ensureDirectionEditor(
  controls: MappingControls,
): void {
  ensureStyles();

  let wrapper =
    controls.card.querySelector<HTMLElement>(
      '[data-calibration-direction-editor="true"]',
    );

  if (!wrapper) {
    wrapper =
      document.createElement(
        'div',
      );

    wrapper.className =
      'calibration-live-direction-field';

    wrapper.dataset.calibrationDirectionEditor =
      'true';

    wrapper.innerHTML = `
      <label>DIRECTION</label>
      <div class="calibration-live-direction-control">
        <select
          data-calibration-direction-select="true"
          aria-label="Calibration direction"
        >
          <option value="1">+1 — motor positive = ROS positive</option>
          <option value="-1">-1 — motor positive = ROS negative</option>
        </select>
        <button
          type="button"
          data-calibration-direction-save="true"
        >Save direction</button>
      </div>
      <div class="calibration-live-direction-help">
        q = direction × q_raw + adjust. Changing direction resets the previous adjustment and requires CALIBRATE again.
      </div>
    `;

    const buttonArea =
      Array.from(
        controls.card.querySelectorAll<HTMLElement>(
          'div',
        ),
      )
        .find(
          (node) =>
            compactText(
              node,
            )
              .includes(
                'Save mapping',
              )
            && node.querySelector(
              'button',
            ),
        );

    if (buttonArea) {
      buttonArea.insertAdjacentElement(
        'beforebegin',
        wrapper,
      );
    } else {
      controls.card.appendChild(
        wrapper,
      );
    }
  }

  const select =
    wrapper.querySelector<HTMLSelectElement>(
      '[data-calibration-direction-select="true"]',
    );

  const save =
    wrapper.querySelector<HTMLButtonElement>(
      '[data-calibration-direction-save="true"]',
    );

  if (
    !select
    || !save
  ) {
    return;
  }

  const selectedJoint =
    findSelectedJoint();

  if (
    selectedJoint
    && selectedJoint !== lastDirectionJoint
  ) {
    lastDirectionJoint =
      selectedJoint;

    void loadDirection(
      selectedJoint,
      select,
    );
  }

  if (
    save.dataset.handlerInstalled
    === 'true'
  ) {
    return;
  }

  save.dataset.handlerInstalled =
    'true';

  save.addEventListener(
    'click',
    async () => {
      const jointName =
        findSelectedJoint();

      if (!jointName) {
        window.alert(
          'Selected joint could not be determined.',
        );
        return;
      }

      const direction =
        Number(
          select.value,
        );

      const original =
        save.textContent
        ?? 'Save direction';

      save.disabled =
        true;

      save.textContent =
        'Saving...';

      try {
        const response =
          await fetch(
            `${API_BASE}/api/calibration/joints/${
              encodeURIComponent(
                jointName,
              )
            }/direction`,
            {
              method: 'PUT',
              headers: {
                'Content-Type':
                  'application/json',
              },
              body: JSON.stringify(
                {
                  direction,
                },
              ),
            },
          );

        const data =
          await response.json();

        if (!response.ok) {
          throw new Error(
            typeof data?.detail === 'string'
              ? data.detail
              : JSON.stringify(
                  data?.detail
                  ?? data,
                ),
          );
        }

        save.textContent =
          data.changed
            ? 'Saved · recalibrate'
            : 'Saved';

        window.setTimeout(
          () => {
            save.textContent =
              original;
          },
          1800,
        );

      } catch (error) {
        save.textContent =
          'Save failed';

        window.alert(
          `Direction save failed: ${
            error instanceof Error
              ? error.message
              : String(error)
          }`,
        );

        window.setTimeout(
          () => {
            save.textContent =
              original;
          },
          1800,
        );

      } finally {
        save.disabled =
          false;
      }
    },
  );
}

function ensureLiveStatus(
  rawInput: HTMLInputElement,
): HTMLElement {
  const existing =
    document.querySelector<HTMLElement>(
      '[data-calibration-live-motor-status="true"]',
    );

  if (existing) {
    return existing;
  }

  const status =
    document.createElement(
      'div',
    );

  status.className =
    'calibration-live-motor-status is-waiting';

  status.dataset.calibrationLiveMotorStatus =
    'true';

  status.textContent =
    'Select CAN number and motor ID to read raw ENCOS position.';

  const holder =
    rawInput.parentElement
    ?? rawInput;

  holder.insertAdjacentElement(
    'afterend',
    status,
  );

  return status;
}

function replaceManualNote(): void {
  const card =
    findSmallestCard(
      'CALIBRATE ADJUSTMENT',
    );

  if (!card) {
    return;
  }

  const candidates =
    Array.from(
      card.querySelectorAll<HTMLElement>(
        'p, small, div',
      ),
    )
      .filter(
        (node) =>
          node.children.length === 0,
      );

  const note =
    candidates.find(
      (node) =>
        compactText(
          node,
        )
          .toLowerCase()
          .includes(
            'entered manually because',
          ),
    );

  if (note) {
    note.textContent =
      'Raw ENCOS position is read automatically from the selected CAN + motor ID using passive feedback only.';
  }
}

async function updateLivePosition(): Promise<void> {
  if (pollingBusy) {
    return;
  }

  const controls =
    getMappingControls();

  const rawInput =
    getRawPositionInput();

  if (
    !controls
    || !rawInput
  ) {
    return;
  }

  ensureDirectionEditor(
    controls,
  );

  replaceManualNote();

  const status =
    ensureLiveStatus(
      rawInput,
    );

  const canNumber =
    parseCanNumber(
      controls.canSelect,
    );

  const motorId =
    parseMotorId(
      controls.motorInput,
    );

  if (
    canNumber === null
    || motorId === null
  ) {
    status.className =
      'calibration-live-motor-status is-waiting';

    status.textContent =
      'Select a valid CAN number and motor ID.';

    return;
  }

  pollingBusy =
    true;

  try {
    const response =
      await fetch(
        `${API_BASE}/api/calibration/live-motor`
        + `?can_number=${encodeURIComponent(canNumber)}`
        + `&motor_id=${encodeURIComponent(motorId)}`,
        {
          cache: 'no-store',
        },
      );

    const data =
      (await response.json()) as LiveMotorResponse;

    if (!response.ok) {
      throw new Error(
        JSON.stringify(
          data,
        ),
      );
    }

    rawInput.readOnly =
      true;

    rawInput.dataset.liveEncosPosition =
      'true';

    if (
      data.available
      && typeof data.raw_position_rad === 'number'
      && Number.isFinite(
        data.raw_position_rad,
      )
    ) {
      setReactNumberInput(
        rawInput,
        data.raw_position_rad,
      );

      const ageMs =
        typeof data.age_sec === 'number'
          ? Math.round(
              data.age_sec
              * 1000,
            )
          : null;

      status.className =
        data.fresh
          ? 'calibration-live-motor-status is-live'
          : 'calibration-live-motor-status is-waiting';

      status.textContent =
        `${
          data.fresh
            ? 'LIVE'
            : 'STALE'
        } · CAN ${canNumber}`
        + ` · ${data.can_interface ?? 'interface ?'}`
        + ` · ID ${motorId}`
        + ` · ${data.raw_position_rad.toFixed(6)} rad`
        + (
          ageMs === null
            ? ''
            : ` · age ${ageMs} ms`
        );

    } else {
      status.className =
        data.observer_error
          ? 'calibration-live-motor-status is-error'
          : 'calibration-live-motor-status is-waiting';

      status.textContent =
        `NO LIVE FEEDBACK · CAN ${canNumber}`
        + ` · ${data.can_interface ?? 'no interface'}`
        + ` · ID ${motorId}`
        + (
          data.observer_error
            ? ` · ${data.observer_error}`
            : ''
        );
    }

  } catch (error) {
    status.className =
      'calibration-live-motor-status is-error';

    status.textContent =
      `LIVE POSITION ERROR · ${
        error instanceof Error
          ? error.message
          : String(error)
      }`;

  } finally {
    pollingBusy =
      false;
  }
}

function installSelectionTriggers(): void {
  const controls =
    getMappingControls();

  if (!controls) {
    return;
  }

  ensureDirectionEditor(
    controls,
  );

  if (
    controls.canSelect.dataset.liveCanHandler
    !== 'true'
  ) {
    controls.canSelect.dataset.liveCanHandler =
      'true';

    controls.canSelect.addEventListener(
      'change',
      () => {
        void updateLivePosition();
      },
    );
  }

  if (
    controls.motorInput.dataset.liveMotorHandler
    !== 'true'
  ) {
    controls.motorInput.dataset.liveMotorHandler =
      'true';

    controls.motorInput.addEventListener(
      'input',
      () => {
        void updateLivePosition();
      },
    );

    controls.motorInput.addEventListener(
      'change',
      () => {
        void updateLivePosition();
      },
    );
  }
}

function tick(): void {
  installSelectionTriggers();

  void updateLivePosition();
}

function start(): void {
  ensureStyles();

  tick();

  window.setInterval(
    tick,
    250,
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
