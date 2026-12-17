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
  // View-dependent rim lighting keeps the glass silhouette legible on a dark panel.
  const tissue = new T.ShaderMaterial({
    transparent: true,
    side: T.DoubleSide,
    forceSinglePass: true,
    uniforms: {
      tint: { value: new T.Vector3(0.025, 0.66, 0.6) },
      pulse: { value: 0 },
    },
    vertexShader: `
      varying vec3 n, p;
      void main(){
        n=normalMatrix*normal;
        p=position;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }`,
    fragmentShader: `
      varying vec3 n,p;
      uniform vec3 tint;
      uniform float pulse;
      void main(){
        vec3 N=normalize(n);
        float rim=pow(1.-abs(N.z),2.9);
        float edge=pow(1.-abs(N.z),.56);
        float light=max(dot(N,normalize(vec3(.6,.75,.45))),0.);
        float spec=pow(max(0.,dot(N,normalize(vec3(-.55,.56,.64)))),28.);
        float sheen=pow(max(0.,dot(N,normalize(vec3(.75,.18,.64)))),16.);
        float fiber=sin(52.*(p.x+.65*p.y+.34*sin(p.y*3.+p.z*2.))+sin(17.*p.z));
        vec3 col=tint*(.23+.42*light+.50*edge+.012*fiber+.07*pulse);
        col+=vec3(.76,1.,.98)*(rim*1.55+.73*spec+.28*sheen);
        gl_FragColor=vec4(col,min(1.,.83+.17*edge));
      }`,
  });
  const vessel = new T.MeshStandardMaterial({
    color: 0x65efd9,
    emissive: 0x0d675e,
    roughness: 0.3,
    metalness: 0.25,
    transparent: true,
  });
  const vein = tissue.clone();
  vein.uniforms.tint.value.set(0.04, 0.47, 0.59);
  const muscle = new T.Group();
  heart.add(muscle);
  // Taper the ventricles to an offset apex and trace the coronary branches on the same surface.
  function wall(t: number, angle: number, lift = 0) {
    const width =
      Math.pow(Math.max(0, Math.sin(t * Math.PI)), 0.49) * (1.27 - 0.64 * t);
    const r =
      width *
        (1 +
          0.068 * Math.sin(3 * angle + 2 * t) +
          0.018 * Math.cos(7 * angle - 8 * t) -
          0.07 * Math.exp(-((Math.sin(angle - 0.66 + 1.38 * t) * 7) ** 2))) +
      lift;
    return new T.Vector3(
      0.93 * t ** 1.75 - 0.22 + r * Math.sin(angle),
      0.99 - 2.64 * t + 0.13 * r * Math.sin(angle),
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
  const lumen = new T.MeshBasicMaterial({
    color: 0x053638,
    side: T.DoubleSide,
    transparent: true,
  });
  function tube(
    points: T.Vector3[],
    radius: number,
    material: T.Material,
    parent = heart,
  ) {
    const curve = new T.CatmullRomCurve3(points);
    parent.add(
      new T.Mesh(new T.TubeGeometry(curve, 40, radius, 24, false), material),
    );
    if (radius < 0.24) {
      const lip = new T.Mesh(
        new T.TorusGeometry(radius * 0.92, radius * 0.085, 8, 32),
        vessel,
      );
      const opening = new T.Mesh(
        new T.CircleGeometry(radius * 0.89, 32),
        lumen,
      );
      const axis = curve.getTangentAt(1);
      lip.position.copy(curve.getPointAt(1));
      lip.quaternion.setFromUnitVectors(new T.Vector3(0, 0, 1), axis);
      opening.position.copy(lip.position).addScaledVector(axis, -radius * 0.07);
      opening.quaternion.copy(lip.quaternion);
      parent.add(lip, opening);
    }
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
    atrium.scale.set(0.46, 0.55, 0.56);
    atrium.position.set(side * 0.57, 0.44, -0.11);
    muscle.add(atrium);
  }
  artery(
    [
      [-0.32, 0.36, 0.24],
      [-0.36, 1.04, 0.12],
      [-0.13, 1.27, 0],
      [0.32, 1.27, -0.18],
      [0.46, 0.5, -0.46],
    ],
    0.257,
  );
  for (let i = 0; i < 3; i++) {
    const x = -0.29 + i * 0.24;
    artery(
      [
        [x, 1.21, -0.04],
        [x + 0.03, 1.49, -0.09],
        [x + 0.16 * (i - 1), 1.7 - 0.055 * i, 0.08],
      ],
      0.105,
    );
  }
  artery(
    [
      [-0.76, 0.35, -0.19],
      [-0.84, 0.89, -0.21],
      [-0.92, 1.38, 0.02],
    ],
    0.174,
    vein,
  );
  artery(
    [
      [0.02, 0.26, 0.5],
      [0.08, 0.78, 0.43],
      [0.47, 1, 0.26],
      [1.13, 1.12, 0.59],
    ],
    0.203,
    tissue,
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
      [-1.22, 0.93, -0.21],
    ],
    0.12,
    vein,
  );
  // Tapered coronary vessels follow the same contours as the contracting wall.
  function branch(path: (u: number) => T.Vector3, radius: number) {
    const curve = new T.CatmullRomCurve3(
      Array.from({ length: 21 }, (_, j) => path(j / 20)),
    );
    const shape = new T.TubeGeometry(curve, 24, radius, 7, false);
    const pos = shape.attributes.position;
    for (let i = 0; i <= 24; i++) {
      const center = curve.getPointAt(i / 24);
      for (let j = 0; j < 8; j++) {
        const idx = i * 8 + j;
        const v = new T.Vector3()
          .fromBufferAttribute(pos, idx)
          .lerp(center, (0.86 * i) / 24);
        pos.setXYZ(idx, v.x, v.y, v.z);
      }
    }
    const mesh = new T.Mesh(shape, vessel);
    mesh.renderOrder = 2;
    muscle.add(mesh);
  }
  for (const offset of [0, Math.PI]) {
    const course = (t: number) =>
      offset +
      0.66 -
      1.38 * t +
      0.08 * Math.sin(t * 10) +
      0.025 * Math.sin(t * 39);
    branch((u) => {
      const t = 0.18 + 0.79 * u;
      return wall(t, course(t), 0.012);
    }, 0.046);
    for (let i = 0; i < 11; i++) {
      const start = 0.23 + i * 0.055,
        dir = i % 2 ? 1 : -1;
      const length = (0.22 + 0.09 * Math.cos(4 * i)) * (1 - start);
      const angle = (u: number) =>
        course(start) +
        dir * ((1.65 - 0.09 * i) * u + 0.065 * Math.sin(7 * u + i) * u);
      const depth = (u: number) =>
        start + length * u + 0.024 * Math.sin(6 * u + i) * u;
      branch((u) => wall(depth(u), angle(u), 0.007), 0.023 - 0.001 * i);
      for (const j of [0.34, 0.64]) {
        branch(
          (u) =>
            wall(
              depth(j) + (0.12 - 0.005 * i) * u,
              angle(j) + dir * (j - 0.45) * 2.5 * u + 0.025 * Math.sin(9 * u),
              0.004,
            ),
          0.009,
        );
      }
    }
  }
  // Stylized pulse trace behind the model, using the same clock as the muscle.
  const traceMaterial = new T.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    uniforms: { beat: { value: 0 } },
    vertexShader: `varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.98,1.);}`,
    fragmentShader: `
      varying vec2 v;
      uniform float beat;
      float bell(float x,float w){return exp(-x*x/(w*w));}
      void main(){
        float x=fract(2.*v.x+.14);
        float f=.024*bell(x-.24,.046)-.04*bell(x-.34,.022)+.138*bell(x-.38,.016)-.072*bell(x-.42,.019)+.035*bell(x-.54,.056);
        float d=abs(v.y-.5-f);
        float a=1.-smoothstep(.0006,.0016+fwidth(d),d);
        float fade=smoothstep(0.,.14,min(v.x,1.-v.x));
        gl_FragColor=vec4(.24,1.,.84,fade*(.38+.48*beat)*(a+.35*exp(-70.*d)));
      }`,
  });
  const trace = new T.Mesh(new T.PlaneGeometry(2, 2), traceMaterial);
  trace.renderOrder = -2;
  scene.add(trace);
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
    tissue.uniforms.pulse.value = beat;
    traceMaterial.uniforms.beat.value = beat;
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
      trace.geometry.dispose();
      traceMaterial.dispose();
      tissue.dispose();
      vein.dispose();
      vessel.dispose();
      lumen.dispose();
      renderer.dispose();
    },
    { once: true },
  );
  sync();
}
