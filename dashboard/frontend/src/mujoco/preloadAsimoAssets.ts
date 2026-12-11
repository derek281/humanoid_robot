/**
 * Dashboard 02-80.6A
 *
 * Preload the real humanoid MuJoCo assets into Emscripten
 * MEMFS before mj_loadXML().
 *
 * Browser URL:
 *   /mujoco/asimo/assets/...
 *
 * MuJoCo virtual FS:
 *   /assets/...
 *
 * This preserves the real MJCF:
 *
 *   meshdir="../assets/meshes"
 *
 * without modifying the source robot model.
 */


const ASIMO_HTTP_ASSET_ROOT =
  "/mujoco/asimo/assets";


const ASIMO_MANIFEST_URL =
  "/mujoco/asimo/assets-manifest.json";


const ASIMO_VFS_ASSET_ROOT =
  "/assets";


interface AsimoAssetManifest {
  schema_version: string;
  files: string[];
}


function ensureDirectory(
  fs: any,
  path: string,
): void {

  if (
    !path
    ||
    path === "/"
  ) {

    return;
  }


  const pieces =
    path
      .split("/")
      .filter(
        Boolean
      );


  let current =
    "";


  for (const piece of pieces) {

    current +=
      `/${piece}`;


    try {

      fs.mkdir(
        current
      );

    } catch {

      /*
       * Emscripten throws if the directory already exists.
       * Existing directories are expected and safe.
       */
    }
  }
}


function parentDirectory(
  path: string,
): string {

  const slash =
    path.lastIndexOf(
      "/"
    );

  if (
    slash <= 0
  ) {

    return "/";
  }


  return path.slice(
    0,
    slash
  );
}


function encodeRelativeUrl(
  relativePath: string,
): string {

  return relativePath
    .split("/")
    .map(
      part =>
        encodeURIComponent(
          part
        )
    )
    .join("/");
}


export async function preloadAsimoAssets(
  mujoco: any,
): Promise<void> {

  const manifestResponse =
    await fetch(
      ASIMO_MANIFEST_URL,
      {
        cache:
          "no-store",
      }
    );


  if (
    !manifestResponse.ok
  ) {

    throw new Error(
      `ASIMO asset manifest HTTP ${manifestResponse.status}`
    );
  }


  const manifest: AsimoAssetManifest =
    await manifestResponse.json();


  if (
    !Array.isArray(
      manifest.files
    )
  ) {

    throw new Error(
      "Invalid ASIMO asset manifest"
    );
  }


  ensureDirectory(
    mujoco.FS,
    ASIMO_VFS_ASSET_ROOT,
  );


  for (
    const relativePath
    of
    manifest.files
  ) {

    const encodedPath =
      encodeRelativeUrl(
        relativePath
      );


    const httpUrl =
      `${ASIMO_HTTP_ASSET_ROOT}/${encodedPath}`;


    const virtualPath =
      `${ASIMO_VFS_ASSET_ROOT}/${relativePath}`;


    ensureDirectory(
      mujoco.FS,
      parentDirectory(
        virtualPath
      ),
    );


    const response =
      await fetch(
        httpUrl,
        {
          cache:
            "no-store",
        }
      );


    if (
      !response.ok
    ) {

      throw new Error(
        `ASIMO asset HTTP ${response.status}: ${relativePath}`
      );
    }

    if (response.headers.get('content-type')?.includes('text/html')) {
      throw new Error(`ASIMO mesh missing: ${relativePath}`);
    }

    const bytes =
      new Uint8Array(
        await response.arrayBuffer()
      );


    mujoco.FS.writeFile(
      virtualPath,
      bytes,
    );
  }


  /*
   * Critical acceptance check.
   *
   * This is the exact file currently reported missing by
   * the real robot MJCF.
   */

  const imuOrigin =
    "/assets/meshes/IMU_ORIGIN.STL";


  const stat =
    mujoco.FS.stat(
      imuOrigin
    );


  if (
    !stat
  ) {

    throw new Error(
      "IMU_ORIGIN.STL missing from MuJoCo MEMFS"
    );
  }


  console.info(
    `[MuJoCo] ASIMO assets loaded: ${manifest.files.length}`
  );
}
