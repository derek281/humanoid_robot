export {};

/*
 * ACTUAL hardware calibration workflow.
 *
 * MuJoCo: hardware calibration is not required.
 *
 * 01 · CAN / Motor Mapping:
 *   select CAN port + motor ID and immediately display RAW ENCOS state.
 *   Direction is intentionally NOT here.
 *
 * 02 · Calibrator Adjustment:
 *   POSITION MODE raw-space jog:
 *       INCREASE => latest raw + step
 *       DECREASE => latest raw - step
 *   Observe physical motion, choose Direction, move to the physical
 *   initial/reference pose, then press SET ZERO / INITIAL POINT.
 */

type RuntimeModeResponse = {
  mode: 'mujoco' | 'actual' | 'unknown';
  command_mode: string;
  encos_fresh_sample_count: number;
};

type MotorStateResponse = {
  available: boolean;
  fresh: boolean;
  can_number: number;
  motor_id: number;
  raw_position_rad?: number | null;
  raw_velocity_rad_s?: number | null;
  raw_current_a?: number | null;
  motor_temperature_c?: number | null;
  mos_temperature_c?: number | null;
  fault_code?: number | null;
  age_sec?: number | null;
  observer_error?: string | null;
};

type JogResponse = {
  submitted: boolean;
  command_mode: string;
  raw_position_before_rad: number;
  delta_raw_rad: number;
  raw_position_target_rad: number;
  joint_position_before_rad: number;
  joint_position_target_rad: number;
};

type SetZeroResponse = {
  joint_name: string;
  direction: number;
  raw_position_at_zero_rad: number;
};

type MappingControls = {
  card: HTMLElement;
  canSelect: HTMLSelectElement;
  motorInput: HTMLInputElement;
};

const API_BASE =
  `${window.location.protocol}//${window.location.hostname}:8000`;
const STYLE_ID = 'actual-position-calibration-style-v1';

let runtimeMode: 'mujoco' | 'actual' | 'unknown' = 'unknown';
let latestMotor: MotorStateResponse | null = null;
let lastRawTarget: number | null = null;
let requestBusy = false;

function text(node: Element | null): string {
  return (node?.textContent ?? '').replace(/\s+/g, ' ').trim();
}

function smallestCard(phrase: string): HTMLElement | null {
  const key = phrase.toUpperCase();
  return (
    Array.from(document.querySelectorAll<HTMLElement>('section, article, div'))
      .filter((node) => text(node).toUpperCase().includes(key))
      .sort(
        (a, b) =>
          a.querySelectorAll('*').length - b.querySelectorAll('*').length,
      )[0] ?? null
  );
}

function selectedJoint(): string {
  /*
   * Prefer an explicit selected-joint value from the currently
   * rendered calibration workspace.
   *
   * Do not depend only on h1/h2/h3/strong/code markup because
   * the Calibration UI structure may change while the selected
   * joint remains visible elsewhere in the card.
   */

  const allNodes = Array.from(
    document.querySelectorAll<HTMLElement>(
      '[data-selected-joint], [data-joint-name], h1, h2, h3, h4, span, div, strong, code',
    ),
  );

  // 1. Explicit data attributes are authoritative when present.
  for (const node of allNodes) {
    const explicit =
      node.dataset.selectedJoint
      ??
      node.dataset.jointName
      ??
      '';

    if (/^[a-z][a-z0-9_]*_joint$/.test(explicit)) {
      return explicit;
    }
  }

  // 2. Search the Selected-Joint Calibration region broadly.
  const holders = Array.from(
    document.querySelectorAll<HTMLElement>(
      'section, article, div',
    ),
  ).filter(
    (node) =>
      text(node)
        .toUpperCase()
        .includes('SELECTED-JOINT CALIBRATION'),
  );

  for (const holder of holders) {
    const candidates = Array.from(
      holder.querySelectorAll<HTMLElement>(
        'h1, h2, h3, h4, span, div, strong, code',
      ),
    );

    for (const node of candidates) {
      const value = text(node);

      if (/^[a-z][a-z0-9_]*_joint$/.test(value)) {
        return value;
      }
    }

    // 3. Last fallback: extract a *_joint token from visible text.
    const match = text(holder).match(
      /\b[a-z][a-z0-9_]*_joint\b/,
    );

    if (match) {
      return match[0];
    }
  }

  return '';
}

function mappingControls(): MappingControls | null {
  const card = smallestCard('CAN / MOTOR MAPPING');
  if (!card) return null;

  const canSelect = card.querySelector<HTMLSelectElement>('select');
  const inputs = Array.from(card.querySelectorAll<HTMLInputElement>('input'));
  const motorInput =
    inputs.find((input) => text(input.parentElement).toUpperCase().includes('MOTOR ID')) ??
    inputs.find((input) => input.type === 'number') ??
    inputs[0];

  if (!canSelect || !motorInput) return null;
  return { card, canSelect, motorInput };
}

function canNumber(select: HTMLSelectElement): number | null {
  const source = select.value || text(select.options[select.selectedIndex]);
  const match = source.match(/(\d+)/);
  if (!match) return null;
  const value = Number(match[1]);
  return Number.isInteger(value) ? value : null;
}

function motorId(input: HTMLInputElement): number | null {
  const value = Number(input.value);
  return Number.isInteger(value) && value > 0 ? value : null;
}

function fmt(value: number | null | undefined, digits = 6): string {
  return typeof value === 'number' && Number.isFinite(value)
    ? value.toFixed(digits)
    : '—';
}

function ensureStyles(): void {
  if (document.getElementById(STYLE_ID)) return;

  const style = document.createElement('style');
  style.id = STYLE_ID;
  style.textContent = `
.actual-cal-mode { grid-column:1 / -1; display:flex; align-items:center; min-height:34px; margin:0; padding:7px 11px; border:1px solid #2b5571; border-radius:8px; background:rgba(7,24,37,.82); color:#ccecff; font-size:10px; font-weight:700; line-height:1.35; }
.actual-cal-mode.actual { border-color:rgba(70,205,147,.45); color:#81dfb6; }
.actual-cal-mode.mujoco { border-color:rgba(71,158,213,.45); color:#9edaff; }
.actual-cal-mode.unknown { border-color:rgba(255,193,73,.40); color:#e8bf69; }
.actual-cal-live,.actual-cal-adjuster { display:grid; gap:10px; margin-top:13px; padding:11px; border:1px solid #263f50; border-radius:8px; background:rgba(5,17,27,.74); }
.actual-cal-live.live { border-color:rgba(70,205,147,.43); }
.actual-cal-live.error { border-color:rgba(255,99,99,.42); }
.actual-cal-title { color:#9db6c9; font-size:10px; font-weight:800; letter-spacing:.05em; text-transform:uppercase; }
.actual-cal-grid,.actual-cal-fields,.actual-cal-jog,.actual-cal-command { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:7px; }
.actual-cal-value,.actual-cal-command>div { padding:7px 8px; border:1px solid #203949; border-radius:6px; background:rgba(8,25,38,.82); }
.actual-cal-value span,.actual-cal-command span { display:block; color:#71899c; font-size:9px; text-transform:uppercase; }
.actual-cal-value strong,.actual-cal-command strong { display:block; margin-top:3px; color:#dbeefa; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:11px; }
.actual-cal-field { display:grid; gap:5px; }
.actual-cal-field label { color:#8299ab; font-size:9px; font-weight:800; text-transform:uppercase; }
.actual-cal-field select { width:100%; min-height:37px; border:1px solid #245b7b; border-radius:7px; padding:0 9px; background:#071725; color:#edf8ff; }
.actual-cal-jog button,.actual-cal-zero { min-height:42px; font-weight:900; }
.actual-cal-note { color:#8198aa; font-size:10px; line-height:1.45; }
.actual-cal-status { padding:8px 9px; border:1px solid #2b4251; border-radius:6px; color:#8da5b7; font-size:10px; line-height:1.45; }
.actual-cal-status.ok { border-color:rgba(70,205,147,.43); color:#7cddb3; }
.actual-cal-status.warn { border-color:rgba(255,193,73,.40); color:#e8bd65; }
.actual-cal-status.error { border-color:rgba(255,99,99,.42); color:#ff9d9d; }
[data-actual-cal-disabled="true"] { opacity:.46; pointer-events:none; }
`;
  document.head.appendChild(style);
}

async function requestJson<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(API_BASE + path, {
    cache: 'no-store',
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(options?.headers ?? {}),
    },
  });

  const body = await response.json();
  if (!response.ok) {
    const detail = body?.detail ?? body;
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
  }
  return body as T;
}

function ensureModeBanner(card: HTMLElement): HTMLElement {
  let banner = document.querySelector<HTMLElement>('[data-actual-cal-mode]');
  if (banner) return banner;

  banner = document.createElement('div');
  banner.dataset.actualCalMode = 'true';
  banner.className = 'actual-cal-mode unknown';
  banner.textContent = 'Detecting runtime mode...';
  card.insertAdjacentElement('beforebegin', banner);
  return banner;
}

function ensureLivePanel(card: HTMLElement): HTMLElement {
  let panel = card.querySelector<HTMLElement>('[data-actual-cal-live]');
  if (panel) return panel;

  panel = document.createElement('div');
  panel.dataset.actualCalLive = 'true';
  panel.className = 'actual-cal-live';
  panel.innerHTML = `
    <div class="actual-cal-title">Live raw ENCOS motor state</div>
    <div class="actual-cal-grid">
      <div class="actual-cal-value"><span>Raw position</span><strong data-raw-pos>—</strong></div>
      <div class="actual-cal-value"><span>Raw velocity</span><strong data-raw-vel>—</strong></div>
      <div class="actual-cal-value"><span>Raw current</span><strong data-raw-cur>—</strong></div>
      <div class="actual-cal-value"><span>Communication</span><strong data-raw-com>WAITING</strong></div>
      <div class="actual-cal-value"><span>Motor temperature</span><strong data-motor-temp>—</strong></div>
      <div class="actual-cal-value"><span>MOS temperature</span><strong data-mos-temp>—</strong></div>
      <div class="actual-cal-value"><span>State source</span><strong data-state-source>—</strong></div>
      <div class="actual-cal-value"><span>Feedback age</span><strong data-age>—</strong></div>
    </div>
    <div class="actual-cal-note">
      CAN number + Motor ID are logical motor identity only.
      Dashboard reads decoded ROS state; Linux CAN/VCAN transport is owned
      by the NanoPC ENCOS backend. Direction belongs to
      02 · Calibrator Adjustment.
    </div>
  `;
  card.appendChild(panel);
  return panel;
}

function setText(panel: HTMLElement, selector: string, value: string): void {
  const node = panel.querySelector<HTMLElement>(selector);
  if (node) node.textContent = value;
}

function adjustmentCard(): HTMLElement | null {
  return smallestCard('CALIBRATE ADJUSTMENT');
}

function prepareLegacyCard(card: HTMLElement): void {
  const input = Array.from(card.querySelectorAll<HTMLInputElement>('input'))
    .find((item) => item.type === 'number');

  if (input) {
    input.readOnly = true;
    input.dataset.actualRawMirror = 'true';
  }

  for (const button of Array.from(card.querySelectorAll<HTMLButtonElement>('button'))) {
    if (text(button).toUpperCase() === 'CALIBRATE') {
      button.style.display = 'none';
    }
  }
}

function ensureAdjuster(card: HTMLElement): HTMLElement {
  let panel = card.querySelector<HTMLElement>('[data-actual-cal-adjuster]');
  if (panel) return panel;

  panel = document.createElement('div');
  panel.dataset.actualCalAdjuster = 'true';
  panel.className = 'actual-cal-adjuster';
  panel.innerHTML = `
    <div class="actual-cal-title">Position-mode direction / zero adjustment</div>

    <div class="actual-cal-fields">
      <div class="actual-cal-field">
        <label>Jog step [rad]</label>
        <select data-jog-step>
          <option value="0.001">0.001</option>
          <option value="0.005">0.005</option>
          <option value="0.010" selected>0.010</option>
          <option value="0.020">0.020</option>
        </select>
      </div>

      <div class="actual-cal-field">
        <label>Direction</label>
        <select data-direction>
          <option value="1">+1 · raw increase = ROS positive</option>
          <option value="-1">-1 · raw increase = ROS negative</option>
        </select>
      </div>
    </div>

    <div class="actual-cal-jog">
      <button type="button" data-jog-dec>− DECREASE POSITION</button>
      <button type="button" data-jog-inc>+ INCREASE POSITION</button>
    </div>

    <div class="actual-cal-note">
      Each click uses POSITION MODE. The raw target is calculated from the
      latest measured ENCOS raw position. The staged Direction does not affect
      jogging; it is saved only when Set Zero is accepted.
    </div>

    <div class="actual-cal-command">
      <div><span>Raw before</span><strong data-cmd-before>—</strong></div>
      <div><span>Jog delta</span><strong data-cmd-delta>—</strong></div>
      <div><span>Raw target</span><strong data-cmd-target>—</strong></div>
      <div><span>Raw actual</span><strong data-cmd-actual>—</strong></div>
      <div><span>Raw error</span><strong data-cmd-error>—</strong></div>
      <div><span>Command mode</span><strong>POSITION</strong></div>
    </div>

    <button type="button" class="actual-cal-zero" data-set-zero>
      SET ZERO / INITIAL POINT
    </button>

    <div class="actual-cal-status warn" data-cal-status>
      Save the CAN/ID mapping, then use small position jogs to identify
      Direction and reach the physical reference pose.
    </div>
  `;
  card.appendChild(panel);
  return panel;
}

function status(
  panel: HTMLElement,
  kind: 'ok' | 'warn' | 'error',
  message: string,
): void {
  const node = panel.querySelector<HTMLElement>('[data-cal-status]');
  if (!node) return;
  node.className = `actual-cal-status ${kind}`;
  node.textContent = message;
}

function mirrorRaw(value: number | null | undefined): void {
  const input = adjustmentCard()
    ?.querySelector<HTMLInputElement>('[data-actual-raw-mirror]');

  if (!input || typeof value !== 'number' || !Number.isFinite(value)) return;

  const setter = Object.getOwnPropertyDescriptor(
    HTMLInputElement.prototype,
    'value',
  )?.set;

  setter?.call(input, value.toFixed(6));
  input.dispatchEvent(new Event('input', { bubbles: true }));
}

async function updateMotor(controls: MappingControls): Promise<void> {
  const panel = ensureLivePanel(controls.card);
  const can = canNumber(controls.canSelect);
  const id = motorId(controls.motorInput);

  if (can === null || id === null) {
    latestMotor = null;
    setText(panel, '[data-raw-com]', 'SELECT CAN / ID');
    return;
  }

  try {
    const data = await requestJson<MotorStateResponse>(
      '/api/calibration/actual/motor-state'
        + `?can_number=${can}`
        + `&motor_id=${id}`,
    );

    latestMotor = data;
    panel.className = data.fresh
      ? 'actual-cal-live live'
      : data.observer_error
        ? 'actual-cal-live error'
        : 'actual-cal-live';

    setText(panel, '[data-raw-pos]', `${fmt(data.raw_position_rad)} rad`);
    setText(panel, '[data-raw-vel]', `${fmt(data.raw_velocity_rad_s)} rad/s`);
    setText(panel, '[data-raw-cur]', `${fmt(data.raw_current_a, 3)} A`);
    setText(panel, '[data-motor-temp]', `${fmt(data.motor_temperature_c, 1)} °C`);
    setText(panel, '[data-mos-temp]', `${fmt(data.mos_temperature_c, 1)} °C`);
    setText(panel, '[data-state-source]', 'ROS decoded');
    setText(
      panel,
      '[data-age]',
      typeof data.age_sec === 'number'
        ? `${Math.round(data.age_sec * 1000)} ms`
        : '—',
    );
    setText(
      panel,
      '[data-raw-com]',
      data.fresh ? 'LIVE' : data.available ? 'STALE' : 'NO FEEDBACK',
    );

    mirrorRaw(data.raw_position_rad);

    const adjuster = adjustmentCard()
      ?.querySelector<HTMLElement>('[data-actual-cal-adjuster]');

    if (adjuster) {
      setText(adjuster, '[data-cmd-actual]', `${fmt(data.raw_position_rad)} rad`);
      setText(
        adjuster,
        '[data-cmd-error]',
        typeof data.raw_position_rad === 'number' && lastRawTarget !== null
          ? `${fmt(lastRawTarget - data.raw_position_rad)} rad`
          : '—',
      );
    }
  } catch (error) {
    latestMotor = null;
    panel.className = 'actual-cal-live error';
    setText(
      panel,
      '[data-raw-com]',
      error instanceof Error ? error.message : String(error),
    );
  }
}

async function updateMode(controls: MappingControls): Promise<void> {
  const can = canNumber(controls.canSelect);
  const id = motorId(controls.motorInput);
  const query = can !== null && id !== null
    ? `?can_number=${can}&motor_id=${id}`
    : '';

  try {
    const data = await requestJson<RuntimeModeResponse>(
      '/api/calibration/actual/runtime-mode' + query,
    );

    runtimeMode = data.mode;
    const banner = ensureModeBanner(controls.card);
    banner.className = `actual-cal-mode ${data.mode}`;

    if (data.mode === 'mujoco') {
      banner.textContent =
        'MUJOCO MODE · Hardware calibration is not required. Mapping jog, Direction and Set Zero are disabled.';
    } else if (data.mode === 'actual') {
      banner.textContent =
        'ACTUAL MODE · Hardware calibration enabled · command mode = POSITION · controller = position_trajectory_controller.';
    } else {
      banner.textContent =
        'MODE UNKNOWN · Select CAN/ID and wait for fresh ENCOS feedback. Jogging remains unavailable until ACTUAL is confirmed.';
    }

    const adjust = adjustmentCard();

    if (data.mode === 'mujoco') {
      controls.card.dataset.actualCalDisabled = 'true';
      if (adjust) adjust.dataset.actualCalDisabled = 'true';
    } else {
      delete controls.card.dataset.actualCalDisabled;
      if (adjust) delete adjust.dataset.actualCalDisabled;
    }
  } catch {
    runtimeMode = 'unknown';
  }
}

async function jog(
  sign: 1 | -1,
  controls: MappingControls,
  panel: HTMLElement,
): Promise<void> {
  status(
    panel,
    'warn',
    `JOG FUNCTION ENTERED: ${sign < 0 ? 'DECREASE' : 'INCREASE'}`,
  );

  if (requestBusy) return;

  if (runtimeMode !== 'actual') {
    status(panel, 'error', 'Jogging is available only in ACTUAL mode.');
    return;
  }

  const joint = selectedJoint();
  const can = canNumber(controls.canSelect);
  const id = motorId(controls.motorInput);
  const step = Number(
    panel.querySelector<HTMLSelectElement>('[data-jog-step]')?.value
      ?? '0.010',
  );

  if (!joint || can === null || id === null || !Number.isFinite(step)) {
    status(
      panel,
      'error',
      [
        'Jog blocked before POST.',
        `joint=${joint || '<EMPTY>'}`,
        `can=${can === null ? '<NULL>' : can}`,
        `motor_id=${id === null ? '<NULL>' : id}`,
        `step=${Number.isFinite(step) ? step : '<INVALID>'}`,
      ].join(' '),
    );
    return;
  }

  const delta = sign * Math.abs(step);
  requestBusy = true;

  status(
    panel,
    'warn',
    `Submitting ${sign > 0 ? 'INCREASE' : 'DECREASE'} POSITION ${delta.toFixed(3)} rad...`,
  );

  try {
    status(
      panel,
      'warn',
      [
        'JOG POST STARTING',
        `joint=${joint}`,
        `can=${can}`,
        `motor_id=${id}`,
        `delta=${delta}`,
      ].join(' '),
    );

    const result = await requestJson<JogResponse>(
      `/api/calibration/actual/joints/${encodeURIComponent(joint)}/jog`,
      {
        method: 'POST',
        body: JSON.stringify({
          can_number: can,
          motor_id: id,
          delta_raw_rad: delta,
          transition_duration_sec: 0.35,
        }),
      },
    );

    lastRawTarget = result.raw_position_target_rad;

    setText(panel, '[data-cmd-before]', `${fmt(result.raw_position_before_rad)} rad`);
    setText(panel, '[data-cmd-delta]', `${fmt(result.delta_raw_rad)} rad`);
    setText(panel, '[data-cmd-target]', `${fmt(result.raw_position_target_rad)} rad`);

    status(
      panel,
      'ok',
      `${sign > 0 ? 'INCREASE' : 'DECREASE'} RAW MOTOR POSITION submitted through EncosSystemInterface/DriverCore.`,
    );
  } catch (error) {
    status(
      panel,
      'error',
      error instanceof Error ? error.message : String(error),
    );
  } finally {
    requestBusy = false;
  }
}

async function setZero(
  controls: MappingControls,
  panel: HTMLElement,
): Promise<void> {
  if (requestBusy) return;

  if (runtimeMode !== 'actual') {
    status(panel, 'error', 'Set Zero is available only in ACTUAL mode.');
    return;
  }

  const joint = selectedJoint();
  const can = canNumber(controls.canSelect);
  const id = motorId(controls.motorInput);
  const direction = Number(
    panel.querySelector<HTMLSelectElement>('[data-direction]')?.value ?? '1',
  );

  if (
    !joint
    || can === null
    || id === null
    || !(direction === 1 || direction === -1)
  ) {
    status(panel, 'error', 'Joint, CAN/ID or Direction is invalid.');
    return;
  }

  if (!latestMotor?.fresh || typeof latestMotor.raw_position_rad !== 'number') {
    status(panel, 'error', 'Fresh raw ENCOS position is required.');
    return;
  }

  requestBusy = true;
  status(
    panel,
    'warn',
    `Saving Direction ${direction > 0 ? '+1' : '-1'} and current physical reference point...`,
  );

  try {
    const result = await requestJson<SetZeroResponse>(
      `/api/calibration/actual/joints/${encodeURIComponent(joint)}/set-zero`,
      {
        method: 'POST',
        body: JSON.stringify({
          can_number: can,
          motor_id: id,
          direction,
        }),
      },
    );

    lastRawTarget = null;

    window.dispatchEvent(
      new CustomEvent(
        'humanoid-calibration-updated',
        {
          detail: {
            joint_name: result.joint_name,
            reason: 'set-zero',
          },
        },
      ),
    );

    status(
      panel,
      'ok',
      `ZERO SET · Direction ${result.direction > 0 ? '+1' : '-1'} · raw reference ${result.raw_position_at_zero_rad.toFixed(6)} rad.`,
    );
  } catch (error) {
    status(
      panel,
      'error',
      error instanceof Error ? error.message : String(error),
    );
  } finally {
    requestBusy = false;
  }
}

function install(controls: MappingControls): void {
  const card = adjustmentCard();
  if (!card) return;

  prepareLegacyCard(card);
  const panel = ensureAdjuster(card);

  const dec = panel.querySelector<HTMLButtonElement>('[data-jog-dec]');
  const inc = panel.querySelector<HTMLButtonElement>('[data-jog-inc]');
  const zero = panel.querySelector<HTMLButtonElement>('[data-set-zero]');

  if (dec && dec.dataset.handler !== 'true') {
    dec.dataset.handler = 'true';

    dec.addEventListener('click', () => {
      status(
        panel,
        'warn',
        'DECREASE BUTTON CLICK RECEIVED',
      );

      void jog(
        -1,
        controls,
        panel,
      );
    });
  }

  if (inc && inc.dataset.handler !== 'true') {
    inc.dataset.handler = 'true';
    inc.addEventListener('click', () => {
      void jog(1, controls, panel);
    });
  }

  if (zero && zero.dataset.handler !== 'true') {
    zero.dataset.handler = 'true';
    zero.addEventListener('click', () => {
      void setZero(controls, panel);
    });
  }
}

let tickBusy = false;

async function calibrationTick(): Promise<void> {
  if (tickBusy) return;

  const controls = mappingControls();
  if (!controls) return;

  tickBusy = true;
  try {
    ensureStyles();
    install(controls);
    await updateMotor(controls);
    await updateMode(controls);
  } finally {
    tickBusy = false;
  }
}

function startActualPositionCalibration(): void {
  ensureStyles();
  void calibrationTick();

  window.setInterval(
    () => {
      void calibrationTick();
    },
    250,
  );
}

if (document.readyState === 'loading') {
  document.addEventListener(
    'DOMContentLoaded',
    startActualPositionCalibration,
    { once: true },
  );
} else {
  startActualPositionCalibration();
}
