// Фон: ТЕССЕРАКТ (4D-гиперкуб). 16 вершин (±1,±1,±1,±1) вращаются в четырёх плоскостях
// (XW, YW, ZW, XY), затем перспективно проецируются 4D -> 3D, а Three.js рисует 3D -> экран.
(() => {
  if (!window.THREE) return;
  const canvas = document.getElementById("bg");
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(55, 1, 0.1, 100);
  camera.position.z = 6;

  const V = Array.from({ length: 16 }, (_, i) => [i & 1 ? 1 : -1, i & 2 ? 1 : -1, i & 4 ? 1 : -1, i & 8 ? 1 : -1]);
  const E = [];                                            // ребро = вершины, различающиеся в одной координате
  for (let i = 0; i < 16; i++) for (let b = 0; b < 4; b++) { const j = i ^ (1 << b); if (i < j) E.push(i, j); }

  const linePos = new Float32Array(E.length * 3), dotPos = new Float32Array(16 * 3);
  const mk = (arr) => { const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(arr, 3)); return g; };
  const VOLT = new THREE.Color(((window.APP_CONFIG || {}).BRAND || {}).accent || "#d7ff00"), group = new THREE.Group();
  group.add(new THREE.LineSegments(mk(linePos), new THREE.LineBasicMaterial({ color: VOLT, transparent: true, opacity: 0.5 })));
  group.add(new THREE.Points(mk(dotPos), new THREE.PointsMaterial({ color: 0xf3ece0, size: 0.055 })));
  group.scale.setScalar(1.7);
  scene.add(group);

  const N = 450, dust = new Float32Array(N * 3).map(() => (Math.random() - 0.5) * 24);   // «пыль» вокруг
  const stars = new THREE.Points(mk(dust), new THREE.PointsMaterial({ color: 0x8b8880, size: 0.025 }));
  scene.add(stars);

  const rot = (p, a, b, t) => { const c = Math.cos(t), s = Math.sin(t), x = p[a], y = p[b]; p[a] = x * c - y * s; p[b] = x * s + y * c; };
  const mouse = { x: 0, y: 0 };
  addEventListener("pointermove", (e) => { mouse.x = e.clientX / innerWidth - 0.5; mouse.y = e.clientY / innerHeight - 0.5; });

  function resize() {
    renderer.setSize(innerWidth, innerHeight, false);
    camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix();
    group.position.x = innerWidth > 900 ? 2.6 : 0;          // на широком экране — справа, на телефоне — по центру
  }
  addEventListener("resize", resize); resize();

  function frame(ms) {
    const t = ms / 1000;
    const P = V.map((v) => {
      const p = v.slice();
      rot(p, 0, 3, t * 0.55); rot(p, 1, 3, t * 0.37); rot(p, 2, 3, t * 0.23); rot(p, 0, 1, t * 0.2);
      const k = 1 / (2.6 - p[3]);                           // перспектива по оси W
      return [p[0] * k * 1.6, p[1] * k * 1.6, p[2] * k * 1.6];
    });
    E.forEach((vi, i) => linePos.set(P[vi], i * 3));
    P.forEach((p, i) => dotPos.set(p, i * 3));
    group.children.forEach((o) => (o.geometry.attributes.position.needsUpdate = true));
    group.rotation.y += (mouse.x * 1.4 - group.rotation.y) * 0.04;
    group.rotation.x += (mouse.y * 1.0 - group.rotation.x) * 0.04;
    stars.rotation.y = t * 0.02;
    renderer.render(scene, camera);
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
})();
