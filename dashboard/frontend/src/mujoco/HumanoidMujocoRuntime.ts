import loadMujoco from '@mujoco/mujoco';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { CapsuleGeometry } from 'three';
import type { BaseState, JointState } from '../types';
import { preloadAsimoAssets } from "./preloadAsimoAssets";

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

    // Dashboard 02-80.6G — physically readable real-robot lighting
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.15;

    const ambient = new THREE.AmbientLight(
      0xffffff,
      1.25,
    );

    const hemisphere = new THREE.HemisphereLight(
      0xbfe7ff,
      0x18202a,
      1.45,
    );

    const keyLight = new THREE.DirectionalLight(
      0xffffff,
      2.4,
    );

    keyLight.position.set(
      3.0,
      -3.0,
      5.0,
    );

    keyLight.castShadow = true;

    const fillLight = new THREE.DirectionalLight(
      0x9ccfff,
      1.25,
    );

    fillLight.position.set(
      -3.0,
      2.0,
      2.5,
    );

    const rimLight = new THREE.DirectionalLight(
      0xa788ff,
      0.85,
    );

    rimLight.position.set(
      0.0,
      3.0,
      4.0,
    );

    this.scene.add(
      ambient,
      hemisphere,
      keyLight,
      fillLight,
      rimLight,
    );

    this.resizeObserver = new ResizeObserver(() => this.resize());
    this.resizeObserver.observe(container);
    this.resize();
  }

  async initialize(xml: string) {
    this.module = await loadMujoco();
    // Dashboard 02-80.6C preload real robot meshes into MuJoCo WASM
    await preloadAsimoAssets(this.module);

    this.model = this.module.MjModel.from_xml_string(xml);
    if (!this.model) throw new Error('MuJoCo failed to load MJCF');
    this.data = new this.module.MjData(this.model);
    this.mjvPerturb = new this.module.MjvPerturb();
    this.mjvOption = new this.module.MjvOption();
    this.mjvCamera = new this.module.MjvCamera();
    this.mjvScene = new this.module.MjvScene(this.model, 2000);
    this.indexJoints();
    this.module.mj_forward(this.model, this.data);

    // Build the first real visual frame before fitting camera.
    this.updateScene();
    this.fitCameraToRobot();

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

  private arrayValue(
    source: any,
    index: number,
  ): number {

    if (
      source === null
      ||
      source === undefined
    ) {

      throw new Error(
        `MuJoCo array unavailable at index ${index}`
      );
    }


    if (
      !Number.isInteger(index)
      ||
      index < 0
    ) {

      throw new Error(
        `Invalid MuJoCo array index ${index}`
      );
    }


    /*
     * Some generated WASM bindings expose model arrays as
     * functions rather than direct TypedArray properties.
     *
     * First try an indexed function call:
     *
     *     source(index)
     */

    if (
      typeof source
      ===
      'function'
    ) {

      try {

        const indexed =
          source.call(
            this.model,
            index,
          );


        if (
          indexed !== undefined
          &&
          indexed !== null
          &&
          typeof indexed !== 'object'
        ) {

          const value =
            Number(
              indexed
            );


          if (
            Number.isFinite(
              value
            )
          ) {

            return value;
          }
        }

      } catch {
        // Continue to zero-argument array accessor.
      }


      try {

        source =
          source.call(
            this.model
          );

      } catch {
        // Leave source unchanged and try other forms.
      }
    }


    /*
     * TypedArray / normal JS array.
     */

    try {

      const direct =
        source[
          index
        ];


      if (
        direct !== undefined
        &&
        direct !== null
      ) {

        const value =
          Number(
            direct
          );


        if (
          Number.isFinite(
            value
          )
        ) {

          return value;
        }
      }

    } catch {
      // Continue.
    }


    /*
     * Array.at(index)
     */

    if (
      typeof source?.at
      ===
      'function'
    ) {

      try {

        const value =
          Number(
            source.at(
              index
            )
          );


        if (
          Number.isFinite(
            value
          )
        ) {

          return value;
        }

      } catch {
        // Continue.
      }
    }


    /*
     * Emscripten vector-style get(index).
     */

    if (
      typeof source?.get
      ===
      'function'
    ) {

      try {

        const value =
          Number(
            source.get(
              index
            )
          );


        if (
          Number.isFinite(
            value
          )
        ) {

          return value;
        }

      } catch {
        // Continue.
      }
    }


    /*
     * Some wrappers expose value(index).
     */

    if (
      typeof source?.value
      ===
      'function'
    ) {

      try {

        const value =
          Number(
            source.value(
              index
            )
          );


        if (
          Number.isFinite(
            value
          )
        ) {

          return value;
        }

      } catch {
        // Continue.
      }
    }


    const length =
      typeof source?.length
      ===
      'number'
        ?
        source.length
        :
        undefined;


    let size:
      unknown =
        undefined;


    try {

      if (
        typeof source?.size
        ===
        'function'
      ) {

        size =
          source.size();

      } else {

        size =
          source?.size;
      }

    } catch {
      // diagnostic only
    }


    throw new Error(
      `Cannot access MuJoCo array index ${index}`
      +
      `; length=${String(length)}`
      +
      `; size=${String(size)}`
      +
      `; type=${source?.constructor?.name ?? typeof source}`
    );
  }


  private meshGeometry(
    meshId: number,
  ): THREE.BufferGeometry {

    const key =
      `mjmesh:${meshId}`;

    const cached =
      this.geometryCache.get(key);

    if (cached) {
      return cached;
    }


    const vertAdr =
      this.arrayValue(
        this.model.mesh_vertadr,
        meshId,
      );

    const vertNum =
      this.arrayValue(
        this.model.mesh_vertnum,
        meshId,
      );

    const faceAdr =
      this.arrayValue(
        this.model.mesh_faceadr,
        meshId,
      );

    const faceNum =
      this.arrayValue(
        this.model.mesh_facenum,
        meshId,
      );


    const vertices =
      new Float32Array(
        vertNum * 3
      );


    for (
      let vertex = 0;
      vertex < vertNum;
      vertex += 1
    ) {

      const source =
        3 * (
          vertAdr
          +
          vertex
        );

      const target =
        3 * vertex;


      vertices[
        target
      ] =
        this.arrayValue(
          this.model.mesh_vert,
          source,
        );

      vertices[
        target + 1
      ] =
        this.arrayValue(
          this.model.mesh_vert,
          source + 1,
        );

      vertices[
        target + 2
      ] =
        this.arrayValue(
          this.model.mesh_vert,
          source + 2,
        );
    }


    const indices =
      new Uint32Array(
        faceNum * 3
      );


    for (
      let face = 0;
      face < faceNum;
      face += 1
    ) {

      const source =
        3 * (
          faceAdr
          +
          face
        );

      const target =
        3 * face;


      indices[
        target
      ] =
        this.arrayValue(
          this.model.mesh_face,
          source,
        );

      indices[
        target + 1
      ] =
        this.arrayValue(
          this.model.mesh_face,
          source + 1,
        );

      indices[
        target + 2
      ] =
        this.arrayValue(
          this.model.mesh_face,
          source + 2,
        );
    }


    const geometry =
      new THREE.BufferGeometry();


    geometry.setAttribute(
      'position',
      new THREE.BufferAttribute(
        vertices,
        3,
      ),
    );


    geometry.setIndex(
      new THREE.BufferAttribute(
        indices,
        1,
      ),
    );


    geometry.computeVertexNormals();

    geometry.computeBoundingBox();

    geometry.computeBoundingSphere();


    this.geometryCache.set(
      key,
      geometry,
    );


    return geometry;
  }


  private geometryFor(
    geom: any,
  ): THREE.BufferGeometry {

    const t =
      this.module.mjtGeom;


    if (
      geom.type
      ===
      t.mjGEOM_MESH.value
    ) {

      const meshId =
        Number(
          geom.dataid
        );

      // Dashboard 02-80.6H1 mesh-id bounds
      const nmesh =
        Number(
          this.model?.nmesh
          ??
          0
        );


      if (
        !Number.isInteger(meshId)
        ||
        meshId < 0
        ||
        (
          nmesh > 0
          &&
          meshId >= nmesh
        )
      ) {

        console.warn(
          '[MuJoCo] skipping invalid mesh geom',
          {
            meshId,
            nmesh,
          },
        );


        return new THREE.BufferGeometry();
      }



      if (
        !Number.isFinite(meshId)
        ||
        meshId < 0
      ) {

        throw new Error(
          `Invalid MuJoCo mesh dataid: ${geom.dataid}`
        );
      }


      return this.meshGeometry(
        meshId
      );
    }


    const key =
      JSON.stringify(
        [
          geom.type,
          ...geom.size,
        ]
      );


    const cached =
      this.geometryCache.get(
        key
      );


    if (cached) {
      return cached;
    }


    let geometry:
      THREE.BufferGeometry;


    if (
      geom.type
      ===
      t.mjGEOM_PLANE.value
    ) {

      geometry =
        new THREE.PlaneGeometry(
          20,
          20,
        );

    } else if (
      geom.type
      ===
      t.mjGEOM_SPHERE.value
    ) {

      geometry =
        new THREE.SphereGeometry(
          geom.size[0],
          24,
          16,
        );

    } else if (
      geom.type
      ===
      t.mjGEOM_CAPSULE.value
    ) {

      geometry =
        new CapsuleGeometry(
          geom.size[0],
          2 * geom.size[2],
          12,
          20,
        );

      geometry.rotateX(
        Math.PI / 2
      );

    } else if (
      geom.type
      ===
      t.mjGEOM_BOX.value
    ) {

      geometry =
        new THREE.BoxGeometry(
          2 * geom.size[0],
          2 * geom.size[1],
          2 * geom.size[2],
        );

    } else if (
      geom.type
      ===
      t.mjGEOM_CYLINDER.value
    ) {

      geometry =
        new THREE.CylinderGeometry(
          geom.size[0],
          geom.size[0],
          2 * geom.size[2],
          24,
        );

      geometry.rotateX(
        Math.PI / 2
      );

    } else if (
      geom.type
      ===
      t.mjGEOM_ELLIPSOID.value
    ) {

      geometry =
        new THREE.SphereGeometry(
          1,
          24,
          16,
        );

      geometry.scale(
        geom.size[0],
        geom.size[1],
        geom.size[2],
      );

    } else {

      geometry =
        new THREE.BufferGeometry();
    }


    this.geometryCache.set(
      key,
      geometry,
    );


    return geometry;
  }

  private updateScene() {

    if (!this.mjvScene) {
      return;
    }


    this.module.mjv_updateScene(
      this.model,
      this.data,
      this.mjvOption,
      this.mjvPerturb,
      this.mjvCamera,
      this.module.mjtCatBit.mjCAT_ALL.value,
      this.mjvScene,
    );


    const geoms =
      this.mjvScene.geoms;


    const geomObjectType =
      this.module.mjtObj.mjOBJ_GEOM.value;


    for (
      let i = 0;
      i < geoms.size();
      i += 1
    ) {

      const g =
        geoms.get(i);


      let geomGroup =
        -1;


      if (
        Number(g.objtype)
        ===
        geomObjectType
        &&
        Number(g.objid)
        >=
        0
        &&
        this.model.geom_group
      ) {

        try {

          geomGroup =
            this.arrayValue(
              this.model.geom_group,
              Number(g.objid),
            );

        } catch {

          geomGroup =
            -1;
        }
      }


      /*
       * The real MJCF uses:
       *
       *   group 2 = visual meshes
       *   group 3 = collision geometry
       *
       * Do not overlay collision capsules on the real body.
       */

      if (
        geomGroup
        ===
        3
      ) {

        const existing =
          this.meshes[i];


        if (existing) {
          existing.visible = false;
        }


        g.delete();

        continue;
      }


      let mesh =
        this.meshes[i];


      if (!mesh) {

        const geometry =
          this.geometryFor(g);


        const positionAttribute =
          geometry.getAttribute(
            'position'
          );


        if (
          !positionAttribute
          ||
          positionAttribute.count
          ===
          0
        ) {

          g.delete();

          continue;
        }


        const material =
          new THREE.MeshStandardMaterial(
            {
              roughness:
                0.58,

              metalness:
                0.08,

              transparent:
                g.rgba[3]
                <
                0.999,

              opacity:
                g.rgba[3],

              side:
                THREE.DoubleSide,
            }
          );


        material.color.setRGB(
          g.rgba[0],
          g.rgba[1],
          g.rgba[2],
        );


        mesh =
          new THREE.Mesh(
            geometry,
            material,
          );


        mesh.matrixAutoUpdate =
          false;

        mesh.castShadow =
          true;

        mesh.receiveShadow =
          true;


        mesh.userData.mujocoGeomType =
          Number(
            g.type
          );


        mesh.userData.mujocoGeomGroup =
          geomGroup;


        this.meshes[
          i
        ] =
          mesh;


        this.scene.add(
          mesh
        );
      }


      mesh.visible =
        true;


      mesh.matrix.set(
        g.mat[0],
        g.mat[1],
        g.mat[2],
        g.pos[0],

        g.mat[3],
        g.mat[4],
        g.mat[5],
        g.pos[1],

        g.mat[6],
        g.mat[7],
        g.mat[8],
        g.pos[2],

        0,
        0,
        0,
        1,
      );


      mesh.matrixWorldNeedsUpdate =
        true;


      g.delete();
    }


    for (
      let i = geoms.size();
      i < this.meshes.length;
      i += 1
    ) {

      if (
        this.meshes[i]
      ) {

        this.meshes[
          i
        ].visible =
          false;
      }
    }


    geoms.delete();
  }

  private fitCameraToRobot() {

    const bounds =
      new THREE.Box3();


    const meshType =
      this.module.mjtGeom.mjGEOM_MESH.value;


    for (
      const mesh
      of
      this.meshes
    ) {

      if (
        !mesh
        ||
        !mesh.visible
      ) {

        continue;
      }


      /*
       * Frame around the real STL robot, not the floor.
       */

      if (
        mesh.userData.mujocoGeomType
        !==
        meshType
      ) {

        continue;
      }


      mesh.updateMatrixWorld(
        true
      );


      bounds.expandByObject(
        mesh
      );
    }


    if (
      bounds.isEmpty()
    ) {

      return;
    }


    const center =
      bounds.getCenter(
        new THREE.Vector3()
      );


    const size =
      bounds.getSize(
        new THREE.Vector3()
      );


    const largest =
      Math.max(
        size.x,
        size.y,
        size.z,
      );


    const halfFov =
      THREE.MathUtils.degToRad(
        this.camera.fov
        *
        0.5
      );


    const distance =
      Math.max(
        1.0,
        (
          largest
          *
          0.68
        )
        /
        Math.tan(
          halfFov
        ),
      );


    const direction =
      new THREE.Vector3(
        1.15,
        -1.45,
        0.68,
      ).normalize();


    this.controls.target.copy(
      center
    );


    this.camera.position.copy(
      center
    ).addScaledVector(
      direction,
      distance,
    );


    this.camera.near =
      Math.max(
        0.005,
        distance
        /
        200,
      );


    this.camera.far =
      Math.max(
        50,
        distance
        *
        20,
      );


    this.camera.updateProjectionMatrix();

    this.controls.update();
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
