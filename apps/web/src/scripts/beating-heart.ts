import * as T from "three";

export function mountHeart(
  canvas: HTMLCanvasElement,
  toggle: HTMLButtonElement,
) {
  const renderer = new T.WebGLRenderer({
    canvas,
    alpha: true,
    antialias: true,
  });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.7));
  const scene = new T.Scene();
  const camera = new T.OrthographicCamera(-2, 2, 2, -2, 0.1, 20);
  camera.position.z = 7;
  const heart = new T.Group();
  scene.add(heart);
  const tissue = new T.MeshPhysicalMaterial({
    color: 0x0a968c,
    metalness: 0.32,
    roughness: 0.32,
    clearcoat: 0.85,
    emissive: 0x002c29,
    side: T.DoubleSide,
  });
  const vessel = tissue.clone();
  vessel.color.setHex(0x47d6bc);
  const vein = tissue.clone();
  vein.color.setHex(0x166984);
  const muscle = new T.Group();
  heart.add(muscle);
  // Taper the ventricles to an offset apex and trace the coronary branches on the same surface.
  function wall(t: number, angle: number, lift = 0) {
    const width =
      Math.pow(Math.max(0, Math.sin(t * Math.PI)), 0.51) * (1.38 - 0.85 * t);
    const r = width * (1 + 0.045 * Math.sin(3 * angle + 2 * t)) + lift;
    return new T.Vector3(
      0.78 * t * t - 0.18 + r * Math.sin(angle),
      0.99 - 2.64 * t,
      0.78 * r * Math.cos(angle),
    );
  }
  const vertices: number[] = [],
    faces: number[] = [];
  for (let i = 0; i <= 64; i++)
    for (let j = 0; j < 80; j++) {
      vertices.push(...wall(i / 64, (j * Math.PI) / 40).toArray());
      const a = i * 80 + j,
        b = i * 80 + ((j + 1) % 80);
      if (i < 64) faces.push(a, a + 80, b, b, a + 80, b + 80);
    }
  const geometry = new T.BufferGeometry();
  geometry.setAttribute("position", new T.Float32BufferAttribute(vertices, 3));
  geometry.setIndex(faces);
  geometry.computeVertexNormals();
  muscle.add(new T.Mesh(geometry, tissue));
  function tube(
    points: T.Vector3[],
    radius: number,
    material: T.Material,
    parent = heart,
  ) {
    const curve = new T.CatmullRomCurve3(points);
    parent.add(
      new T.Mesh(new T.TubeGeometry(curve, 40, radius, 14, false), material),
    );
  }
  function artery(points: number[][], radius: number, mat = tissue) {
    tube(
      points.map(([x, y, z]) => new T.Vector3(x, y, z)),
      radius,
      mat,
    );
  }
  for (const side of [-1, 1]) {
    const atrium = new T.Mesh(new T.SphereGeometry(1, 40, 24), tissue);
    atrium.scale.set(0.49, 0.59, 0.58);
    atrium.position.set(side * 0.57, 0.44, -0.11);
    muscle.add(atrium);
  }
  artery(
    [
      [-0.32, 0.36, 0.24],
      [-0.36, 1.04, 0.12],
      [-0.13, 1.32, 0],
      [0.32, 1.27, -0.18],
      [0.46, 0.5, -0.46],
    ],
    0.235,
  );
  for (let i = 0; i < 3; i++) {
    const x = -0.29 + i * 0.24;
    artery(
      [
        [x, 1.21, -0.04],
        [x + 0.03, 1.49, -0.09],
        [x + 0.09 * i, 1.77 - 0.04 * i, -0.12],
      ],
      0.092,
    );
  }
  artery(
    [
      [-0.76, 0.35, -0.19],
      [-0.84, 0.89, -0.21],
      [-0.92, 1.38, -0.29],
    ],
    0.174,
    vein,
  );
  artery(
    [
      [0.02, 0.26, 0.5],
      [0.08, 0.78, 0.43],
      [0.47, 1, 0.26],
      [1.15, 1.17, 0.07],
    ],
    0.185,
    vessel,
  );
  artery(
    [
      [0.58, 0.32, -0.23],
      [0.92, 0.6, -0.23],
      [1.31, 0.66, -0.26],
    ],
    0.12,
  );
  artery(
    [
      [-0.2, 0.4, -0.26],
      [-0.72, 0.86, -0.5],
      [-1.22, 0.93, -0.41],
    ],
    0.12,
    vein,
  );
  for (const offset of [0, Math.PI]) {
    const course = (t: number) =>
      offset + 0.42 - 0.98 * t + 0.1 * Math.sin(t * 8);
    tube(
      Array.from({ length: 40 }, (_, i) => {
        const t = 0.23 + i * 0.018;
        return wall(t, course(t), 0.016);
      }),
      0.036,
      vessel,
      muscle,
    );
    for (let i = 0; i < 9; i++) {
      const start = 0.28 + i * 0.062,
        dir = i % 2 ? 1 : -1;
      tube(
        Array.from({ length: 18 }, (_, j) => {
          const u = j / 17;
          return wall(
            start + (0.15 - 0.006 * i) * u,
            course(start) +
              dir * (1.2 - 0.085 * i) * u +
              0.04 * Math.sin(8 * u),
            0.009,
          );
        }),
        0.018 - i * 0.001,
        vessel,
        muscle,
      );
    }
  }
  scene.add(new T.HemisphereLight(0xe5ffff, 0x07546c, 1.8));
  for (const [x, y, z, power] of [
    [-3, 4, 3, 2.6],
    [3, 1, -2, 5],
    [2, -2, 3, 0.9],
  ]) {
    const light = new T.DirectionalLight(0xc0fff5, power);
    light.position.set(x, y, z);
    scene.add(light);
  }
  const media = matchMedia("(prefers-reduced-motion: reduce)");
  let paused = media.matches,
    visible = false,
    phase = 0,
    last = 0,
    frame = 0,
    drag: number | null = null;
  heart.rotation.y = -0.17;
  function draw() {
    const bump = (center: number, width: number) =>
      Math.exp(-(((phase - center) / width) ** 2));
    const beat = bump(0.14, 0.075) + 0.56 * bump(0.36, 0.085);
    muscle.scale.set(1 - 0.065 * beat, 1 - 0.048 * beat, 1 - 0.08 * beat);
    muscle.rotation.y = 0.042 * beat;
    renderer.render(scene, camera);
  }
  function tick(now: number) {
    if (now - last >= 1000 / 36) {
      phase = (phase + Math.min(now - last, 50) / 900) % 1;
      last = now;
      draw();
    }
    frame = requestAnimationFrame(tick);
  }
  function sync() {
    cancelAnimationFrame(frame);
    toggle.textContent = paused ? "Play heartbeat" : "Pause heartbeat";
    if (visible && !document.hidden && !paused)
      frame = requestAnimationFrame(tick);
  }
  const resize = new ResizeObserver(() => {
    const w = canvas.clientWidth,
      h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    const y = Math.max(1.97, (1.75 * h) / w);
    camera.top = y;
    camera.bottom = -y;
    camera.right = (y * w) / h;
    camera.left = -camera.right;
    camera.updateProjectionMatrix();
    draw();
  });
  resize.observe(canvas);
  const observer = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    sync();
  });
  observer.observe(canvas);
  toggle.hidden = false;
  toggle.onclick = () => {
    paused = !paused;
    sync();
  };
  canvas.onpointerdown = (e) => {
    drag = e.clientX;
    canvas.setPointerCapture(e.pointerId);
  };
  canvas.onpointermove = (e) => {
    if (drag === null) return;
    heart.rotation.y += (e.clientX - drag) * 0.014;
    drag = e.clientX;
    draw();
  };
  canvas.onlostpointercapture = () => {
    drag = null;
  };
  canvas.onkeydown = (e) => {
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      e.preventDefault();
      heart.rotation.y += e.key === "ArrowRight" ? 0.2 : -0.2;
      draw();
    }
  };
  const motion = () => {
    paused = media.matches;
    sync();
  };
  media.addEventListener("change", motion);
  document.addEventListener("visibilitychange", sync);
  window.addEventListener(
    "pagehide",
    (event) => {
      if (event.persisted) return;
      visible = false;
      sync();
      resize.disconnect();
      observer.disconnect();
      media.removeEventListener("change", motion);
      document.removeEventListener("visibilitychange", sync);
      heart.traverse((obj) => {
        if (obj instanceof T.Mesh) obj.geometry.dispose();
      });
      tissue.dispose();
      vein.dispose();
      vessel.dispose();
      renderer.dispose();
    },
    { once: true },
  );
  sync();
}
