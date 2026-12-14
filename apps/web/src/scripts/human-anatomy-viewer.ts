import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
export async function mountHumanAnatomyViewer(container: HTMLElement, onProgress?: (loaded: number, total: number) => void): Promise<{ dispose: () => void }> {
  onProgress?.(0, 0);
  const canvas = document.createElement("canvas"); container.appendChild(canvas); const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(32, 1, .1, 100); camera.position.set(0, .35, 3.05);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true }); renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 1.5)); renderer.outputColorSpace = THREE.SRGBColorSpace;
  const controls = new OrbitControls(camera, canvas); controls.enableDamping = true; controls.dampingFactor = .08; controls.minDistance = 1.7; controls.maxDistance = 6; controls.target.set(0, .1, 0);
  const hemi = new THREE.HemisphereLight(0xdbeafe, 0x071225, 1.7); const key = new THREE.DirectionalLight(0xf4f7ff, 2.4); key.position.set(1.5, 3, 3); const rim = new THREE.PointLight(0x2f80ff, 2.5, 8); rim.position.set(-2, 1.2, -2); scene.add(hemi, key, rim);
  const platform = new THREE.Mesh(new THREE.RingGeometry(1.05, 1.42, 96), new THREE.MeshBasicMaterial({ color: 0x2583ff, transparent: true, opacity: .2, side: THREE.DoubleSide })); platform.rotation.x = -Math.PI / 2; platform.position.y = -1.34; scene.add(platform);
  const platformCore = new THREE.Mesh(new THREE.RingGeometry(.45, .48, 96), new THREE.MeshBasicMaterial({ color: 0x63d9ff, transparent: true, opacity: .32, side: THREE.DoubleSide })); platformCore.rotation.x = -Math.PI / 2; platformCore.position.y = -1.335; scene.add(platformCore);
  const gltfLoader = new GLTFLoader();
  gltfLoader.setMeshoptDecoder(MeshoptDecoder);
  const response = await fetch("/models/body.glb", { cache: "force-cache" });
  if (!response.ok) throw new Error(`Anatomy model request failed (${response.status})`);
  const total = Number(response.headers.get("content-length")) || 0;
  const buffer = await response.arrayBuffer();
  onProgress?.(buffer.byteLength, total || buffer.byteLength);
  const loaded = await new Promise<THREE.Object3D>((resolve, reject) => {
    gltfLoader.parse(buffer, "/models/", (gltf) => resolve(gltf.scene), reject);
  });
  const model = loaded;
  model.scale.setScalar(1.35); model.position.y = -1.3; model.traverse((o) => { if (o instanceof THREE.Mesh) o.userData.originalEmissive = o.material instanceof THREE.MeshStandardMaterial ? o.material.emissive.clone() : null; }); scene.add(model); container.dataset.ready = "true"; if (container.parentElement) container.parentElement.dataset.ready = "true";
  const status = container.querySelector<HTMLElement>("[data-anatomy-status]"); if (status) status.textContent = "Drag to rotate · scroll or pinch to zoom · select a structure";
  const raycaster = new THREE.Raycaster(); const pointer = new THREE.Vector2(); let selected: THREE.Mesh | null = null; let frame = 0; let visible = true; let idle = true; let resumeTimer = 0; const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const resize = () => { const r = container.getBoundingClientRect(); camera.aspect = Math.max(r.width, 1) / Math.max(r.height, 1); camera.updateProjectionMatrix(); renderer.setSize(r.width, r.height, false); }; const down = () => { idle = false; window.clearTimeout(resumeTimer); }; const up = () => { window.clearTimeout(resumeTimer); resumeTimer = window.setTimeout(() => { idle = true; }, 1200); }; const click = (e: MouseEvent) => { const r = canvas.getBoundingClientRect(); pointer.set(((e.clientX-r.left)/r.width)*2-1,-((e.clientY-r.top)/r.height)*2+1); raycaster.setFromCamera(pointer,camera); const hit = raycaster.intersectObject(model,true)[0]; if (selected?.material instanceof THREE.MeshStandardMaterial) selected.material.emissive.copy(selected.userData.originalEmissive ?? new THREE.Color()); selected = hit?.object instanceof THREE.Mesh ? hit.object : null; if (selected?.material instanceof THREE.MeshStandardMaterial) selected.material.emissive.set(0x2583ff); if (status && selected) status.textContent = `Selected structure: ${selected.name || "anatomical structure"}`; }; const reset = () => { camera.position.set(0,.35,3.05); controls.target.set(0,.1,0); controls.update(); idle = true; };
  const observer = new IntersectionObserver(([e]) => { visible = e.isIntersecting; }, { threshold: .05 }); observer.observe(container); const animate = () => { frame = requestAnimationFrame(animate); if (!visible) return; if (idle && !reduced) model.rotation.y += .002; controls.update(); renderer.render(scene,camera); }; resize(); animate(); addEventListener("resize",resize); canvas.addEventListener("pointerdown",down); canvas.addEventListener("pointerup",up); canvas.addEventListener("pointercancel",up); canvas.addEventListener("click",click); container.parentElement?.parentElement?.querySelector<HTMLButtonElement>("[data-anatomy-reset]")?.addEventListener("click",reset);
  return { dispose: () => { cancelAnimationFrame(frame); observer.disconnect(); removeEventListener("resize",resize); canvas.removeEventListener("pointerdown",down); canvas.removeEventListener("pointerup",up); canvas.removeEventListener("pointercancel",up); canvas.removeEventListener("click",click); controls.dispose(); model.traverse((o) => { if (o instanceof THREE.Mesh) { o.geometry.dispose(); (Array.isArray(o.material)?o.material:[o.material]).forEach((m) => m.dispose()); } }); platform.geometry.dispose(); (platform.material as THREE.Material).dispose(); platformCore.geometry.dispose(); (platformCore.material as THREE.Material).dispose(); renderer.dispose(); canvas.remove(); } };
}
