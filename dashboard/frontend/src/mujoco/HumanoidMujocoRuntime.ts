import loadMujoco from '@mujoco/mujoco';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { CapsuleGeometry } from 'three/addons/geometries/CapsuleGeometry.js';
import type { BaseState, JointState } from '../types';

type RuntimeMode = 'MIRROR' | 'SIM_PREVIEW';

export class HumanoidMujocoRuntime {
  private module: any;
  private model: any;
  private data: any;
  private mjvScene: any;
  private mjvOption: any;
  private mjvPerturb: any;
  private mjvCamera: any;
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private camera = new THREE.PerspectiveCamera(42, 1, 0.01, 50);
  private controls: OrbitControls;
  private meshes: THREE.Mesh[] = [];
  private geometryCache = new Map<string, THREE.BufferGeometry>();
  private jointQpos = new Map<string, number>();
  private frame = 0;
  private resizeObserver: ResizeObserver;
  private mode: RuntimeMode = 'MIRROR';

  constructor(private container: HTMLElement) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.shadowMap.enabled = true;
    this.container.appendChild(this.renderer.domElement);
    this.camera.position.set(2.2, -2.5, 1.6);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.target.set(0, 0, 0.8);
    this.controls.enableDamping = true;
    this.scene.background = new THREE.Color(0x0d1117);
    this.resizeObserver = new ResizeObserver(() => this.resize());
    this.resizeObserver.observe(container);
    this.resize();
  }

  async initialize(xml: string) {
    this.module = await loadMujoco();
    this.model = this.module.MjModel.from_xml_string(xml);
    if (!this.model) throw new Error('MuJoCo failed to load MJCF');
    this.data = new this.module.MjData(this.model);
    this.mjvPerturb = new this.module.MjvPerturb();
    this.mjvOption = new this.module.MjvOption();
    this.mjvCamera = new this.module.MjvCamera();
    this.mjvScene = new this.module.MjvScene(this.model, 2000);
    this.indexJoints();
    this.module.mj_forward(this.model, this.data);
    this.animate();
  }

  setMode(mode: RuntimeMode) { this.mode = mode; }

  applyMirrorState(base: BaseState, joints: JointState[]) {
    if (!this.data || this.mode !== 'MIRROR') return;
    if (this.data.qpos.length >= 7) {
      this.data.qpos[0] = base.position[0];
      this.data.qpos[1] = base.position[1];
      this.data.qpos[2] = base.position[2];
      this.data.qpos[3] = base.quaternion[0];
      this.data.qpos[4] = base.quaternion[1];
      this.data.qpos[5] = base.quaternion[2];
      this.data.qpos[6] = base.quaternion[3];
    }
    for (const joint of joints) {
      const address = this.jointQpos.get(joint.name);
      if (address !== undefined) this.data.qpos[address] = joint.q;
    }
    this.module.mj_forward(this.model, this.data);
  }

  applyTargetPose(targets: Record<string, number>) {
    if (!this.data) return;
    this.mode = 'SIM_PREVIEW';
    for (const [name, position] of Object.entries(targets)) {
      const address = this.jointQpos.get(name);
      if (address !== undefined) this.data.qpos[address] = position;
    }
    this.module.mj_forward(this.model, this.data);
  }

  resetMirrorMode() { this.mode = 'MIRROR'; }

  private indexJoints() {
    const obj = this.module.mjtObj.mjOBJ_JOINT.value;
    const names = [
      'left_hip_yaw','left_hip_roll','left_hip_pitch','left_knee','left_ankle_pitch','left_ankle_roll',
      'right_hip_yaw','right_hip_roll','right_hip_pitch','right_knee','right_ankle_pitch','right_ankle_roll',
      'left_shoulder_pitch','left_shoulder_roll','left_elbow',
      'right_shoulder_pitch','right_shoulder_roll','right_elbow','neck_yaw','neck_pitch',
    ];
    for (const name of names) {
      const id = this.module.mj_name2id(this.model, obj, name);
      if (id >= 0) this.jointQpos.set(name, this.model.jnt_qposadr[id]);
    }
  }

  private geometryFor(geom: any): THREE.BufferGeometry {
    const key = JSON.stringify([geom.type, ...geom.size]);
    const cached = this.geometryCache.get(key);
    if (cached) return cached;
    const t = this.module.mjtGeom;
    let geometry: THREE.BufferGeometry;
    if (geom.type === t.mjGEOM_PLANE.value) geometry = new THREE.PlaneGeometry(20, 20);
    else if (geom.type === t.mjGEOM_SPHERE.value) geometry = new THREE.SphereGeometry(geom.size[0], 24, 16);
    else if (geom.type === t.mjGEOM_CAPSULE.value) { geometry = new CapsuleGeometry(geom.size[0], 2 * geom.size[2], 12, 20); geometry.rotateX(Math.PI / 2); }
    else if (geom.type === t.mjGEOM_BOX.value) geometry = new THREE.BoxGeometry(2 * geom.size[0], 2 * geom.size[1], 2 * geom.size[2]);
    else if (geom.type === t.mjGEOM_CYLINDER.value) { geometry = new THREE.CylinderGeometry(geom.size[0], geom.size[0], 2 * geom.size[2], 24); geometry.rotateX(Math.PI / 2); }
    else if (geom.type === t.mjGEOM_ELLIPSOID.value) { geometry = new THREE.SphereGeometry(1, 24, 16); geometry.scale(geom.size[0], geom.size[1], geom.size[2]); }
    else geometry = new THREE.BufferGeometry();
    this.geometryCache.set(key, geometry);
    return geometry;
  }

  private updateScene() {
    if (!this.mjvScene) return;
    this.module.mjv_updateScene(this.model, this.data, this.mjvOption, this.mjvPerturb, this.mjvCamera, this.module.mjtCatBit.mjCAT_ALL.value, this.mjvScene);
    const geoms = this.mjvScene.geoms;
    for (let i = 0; i < geoms.size(); i++) {
      const g = geoms.get(i);
      let mesh = this.meshes[i];
      if (!mesh) {
        const material = new THREE.MeshStandardMaterial({ roughness: 0.65, metalness: 0.05, transparent: g.rgba[3] < 0.999, opacity: g.rgba[3] });
        material.color.setRGB(g.rgba[0], g.rgba[1], g.rgba[2]);
        mesh = new THREE.Mesh(this.geometryFor(g), material);
        mesh.matrixAutoUpdate = false;
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        this.meshes.push(mesh);
        this.scene.add(mesh);
      }
      mesh.visible = true;
      mesh.matrix.set(
        g.mat[0], g.mat[1], g.mat[2], g.pos[0],
        g.mat[3], g.mat[4], g.mat[5], g.pos[1],
        g.mat[6], g.mat[7], g.mat[8], g.pos[2],
        0, 0, 0, 1,
      );
      mesh.matrixWorldNeedsUpdate = true;
      g.delete();
    }
    for (let i = geoms.size(); i < this.meshes.length; i++) this.meshes[i].visible = false;
    geoms.delete();
  }

  private animate = () => {
    this.controls.update();
    this.updateScene();
    this.renderer.render(this.scene, this.camera);
    this.frame = requestAnimationFrame(this.animate);
  };

  private resize() {
    const width = Math.max(1, this.container.clientWidth);
    const height = Math.max(280, this.container.clientHeight);
    this.renderer.setSize(width, height, false);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
  }

  dispose() {
    cancelAnimationFrame(this.frame);
    this.resizeObserver.disconnect();
    this.controls.dispose();
    this.renderer.dispose();
    this.meshes.forEach((mesh) => (mesh.material as THREE.Material).dispose());
    this.geometryCache.forEach((geometry) => geometry.dispose());
    this.mjvScene?.delete?.();
    this.data?.delete?.();
    this.model?.delete?.();
    this.container.replaceChildren();
  }
}
