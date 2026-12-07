import * as T from "three";

export function mountMedicalScene(container: HTMLElement) {
  const scene = new T.Scene();
  const camera = new T.PerspectiveCamera(42, 1, .1, 100);
  camera.position.set(0, 0, 10);
  const renderer = new T.WebGLRenderer({ alpha: true, antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  container.append(renderer.domElement);
  container.dataset.ready = "true";
  scene.add(new T.AmbientLight(0xc7eaff, 2));
  const light = new T.PointLight(0x8affed, 70); light.position.set(3, 4, 5); scene.add(light);
  const violet = new T.PointLight(0x9988ff, 45); violet.position.set(-4, -2, 4); scene.add(violet);
  const atom = new T.Group(); scene.add(atom);
  const teal = new T.MeshStandardMaterial({color:0x5eead4, metalness:.65, roughness:.23, emissive:0x0c6a62, emissiveIntensity:.5});
  const blue = new T.MeshStandardMaterial({color:0x80c8ff, metalness:.5, roughness:.25, emissive:0x183754});
  const sphere = new T.SphereGeometry(.23, 20, 16);
  for(let i=0;i<9;i++){ const n=new T.Mesh(sphere,i%2?teal:blue); n.position.set(Math.sin(i*2.4)*.35,Math.cos(i*2.4)*.35,(i%3-1)*.24);atom.add(n); }
  const electrons: T.Mesh[]=[];
  for(let i=0;i<3;i++){
    const orbit = new T.Group(); orbit.rotation.set(i*.8,.5+i*.45,i*.7);atom.add(orbit);
    orbit.add(new T.Mesh(new T.TorusGeometry(2,.012,6,100),new T.MeshBasicMaterial({color:i===2?0xa995ff:0x5eead4,transparent:true,opacity:.7})));
    const electron=new T.Mesh(new T.SphereGeometry(.1,12,10),new T.MeshBasicMaterial({color:0xbcfff5}));orbit.add(electron);electrons.push(electron);
  }
  const dna=new T.Group();dna.position.set(2.5,-.3,-1.5);dna.rotation.z=-.3;scene.add(dna);
  const points:T.Vector3[]=[];
  for(let i=0;i<18;i++){
    const y=(i-9)*.19,a=i*.48;
    const left=new T.Vector3(Math.cos(a)*.4,y,Math.sin(a)*.4),right=new T.Vector3(-left.x,y,-left.z);
    for(const p of [left,right]){const dot=new T.Mesh(new T.SphereGeometry(.06,8,6),teal);dot.position.copy(p);dna.add(dot);}
    points.push(left,right);
  }
  dna.add(new T.LineSegments(new T.BufferGeometry().setFromPoints(points),new T.LineBasicMaterial({color:0x9a9ded,transparent:true,opacity:.65})));
  const cross=new T.Group();cross.position.set(-2.7,1.3,-1);cross.rotation.z=.2;scene.add(cross);
  cross.add(new T.Mesh(new T.BoxGeometry(.25,.85,.2),teal),new T.Mesh(new T.BoxGeometry(.85,.25,.2),teal));
  const network=new T.Group();network.position.set(-2.5,-1.7,-1);scene.add(network);
  const vertices=[new T.Vector3(0,0,0),new T.Vector3(.7,.3,.3),new T.Vector3(.2,.8,0),new T.Vector3(-.5,.4,.3)];
  vertices.forEach(p=>{const dot=new T.Mesh(new T.SphereGeometry(.08,10,8),blue);dot.position.copy(p);network.add(dot);});
  network.add(new T.LineLoop(new T.BufferGeometry().setFromPoints(vertices),new T.LineBasicMaterial({color:0x5eead4})));
  const dust=new Float32Array(90*3);for(let i=0;i<dust.length;i++)dust[i]=(Math.random()-.5)*12;
  const particles=new T.Points(new T.BufferGeometry().setAttribute("position",new T.BufferAttribute(dust,3)),new T.PointsMaterial({color:0x6faaca,size:.025,transparent:true,opacity:.6}));scene.add(particles);
  const reduced=matchMedia("(prefers-reduced-motion: reduce)");
  let visible=true,disposed=false,time=0,last=performance.now(),px=0,py=0;
  const resize=()=>{const {width,height}=container.getBoundingClientRect();if(width&&height){renderer.setSize(width,height,false);camera.aspect=width/height;camera.updateProjectionMatrix();renderer.render(scene,camera);}};
  const sizeObserver=new ResizeObserver(resize);sizeObserver.observe(container);resize();
  const pointer=(event:PointerEvent)=>{const r=container.getBoundingClientRect();px=(event.clientX-r.left)/r.width-.5;py=(event.clientY-r.top)/r.height-.5;};
  container.addEventListener("pointermove",pointer);
  const render=()=>{const now=performance.now();time+=Math.min((now-last)/1000,.05);last=now;const t=reduced.matches?0:time;
    atom.rotation.y=t*.13;atom.rotation.z=Math.sin(t*.2)*.1;
    electrons.forEach((e,i)=>e.position.set(Math.cos(t*.8+i*2)*2,Math.sin(t*.8+i*2)*2,0));
    dna.rotation.y=t*.3;cross.rotation.y=t*.35;network.rotation.y=t*.2;particles.rotation.y=t*.015;
    camera.position.x+=(px*.6-camera.position.x)*.04;camera.position.y+=(-py*.4-camera.position.y)*.04;camera.lookAt(0,0,0);renderer.render(scene,camera);};
  const update=()=>{if(disposed)return;renderer.setAnimationLoop(visible&&!document.hidden&&!reduced.matches?render:null);if(visible)render();};
  const visibility=new IntersectionObserver(entries=>{visible=entries[0].isIntersecting;update();});visibility.observe(container);
  document.addEventListener("visibilitychange",update);reduced.addEventListener("change",update);update();
  const cleanup=(event:PageTransitionEvent)=>{if(event.persisted){renderer.setAnimationLoop(null);return;}disposed=true;renderer.setAnimationLoop(null);sizeObserver.disconnect();visibility.disconnect();container.removeEventListener("pointermove",pointer);document.removeEventListener("visibilitychange",update);reduced.removeEventListener("change",update);
    scene.traverse(o=>{if(o instanceof T.Mesh||o instanceof T.Points||o instanceof T.Line){o.geometry.dispose();(Array.isArray(o.material)?o.material:[o.material]).forEach(m=>m.dispose());}});renderer.dispose();};
  window.addEventListener("pagehide",cleanup);window.addEventListener("pageshow",update);
}
