"""
ForestGuard AI - Dual-Theme UI Design System (ForestUI + Minimal Light)
Supports two seamless UI modes selectable from the top bar:
1. Dark (ForestUI): Night-time satellite patrol aesthetic with fixed 3D low-poly forest + drones
   WebGL scene, dark glass cards, Space Grotesk headlines, JetBrains Mono HUD labels, and teal/cyan CTAs.
2. Light: Clean minimal white canvas with charcoal ink, hairline borders, and ForestGuard accents.
"""

import os
from typing import Dict, Optional
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from modules.database import init_db, get_app_setting, set_app_setting, update_user_theme
from modules.auth import (
    ensure_default_demo_user,
    register_user,
    authenticate_user,
    DEMO_USER_EMAIL,
    DEMO_USER_PASSWORD
)
from modules.demo_loader import seed_demo_database, run_demo_pipeline
from modules.india_regions import get_realtime_comparison_windows

THEME_LIGHT = "Light"
THEME_DARK = "Dark"
VALID_THEMES = (THEME_LIGHT, THEME_DARK)

_LEGACY_THEME_MAP = {
    "Minimal Light (GastroLens)": THEME_LIGHT,
    "Forest Dark (Deforestation)": THEME_DARK,
}


def _normalize_theme(val: Optional[str]) -> str:
    if val in VALID_THEMES:
        return val
    if val in _LEGACY_THEME_MAP:
        return _LEGACY_THEME_MAP[val]
    return THEME_DARK


def get_active_theme() -> str:
    """Returns the globally active ForestUI Dark theme."""
    st.session_state["active_ui_theme"] = THEME_DARK
    st.session_state["ui_theme_choice"] = THEME_DARK
    return THEME_DARK


def set_active_theme(new_theme: str) -> None:
    """Updates global theme across session state, SQLite settings, and active user profile."""
    resolved = _normalize_theme(new_theme)
    st.session_state["active_ui_theme"] = resolved
    st.session_state["ui_theme_choice"] = resolved
    set_app_setting("ui_theme", resolved)
    auth_user = st.session_state.get("auth_user")
    if auth_user and auth_user.get("email"):
        auth_user["preferred_theme"] = resolved
        update_user_theme(auth_user["email"], resolved)


def _on_top_theme_change() -> None:
    """Callback when user changes theme in the top bar."""
    chosen = st.session_state.get("top_theme_widget")
    if chosen in VALID_THEMES:
        set_active_theme(chosen)
    else:
        other = THEME_DARK if get_active_theme() == THEME_LIGHT else THEME_LIGHT
        set_active_theme(other)


def is_dark_theme() -> bool:
    """Returns True if ForestUI Dark mode is active."""
    return get_active_theme() == THEME_DARK


def _render_forest_webgl_background(active: bool) -> None:
    """
    Mounts or toggles a fixed full-viewport Three.js 3D low-poly forest + patrolling drones
    WebGL background canvas on the parent document. Falls back to 2D canvas if offline.
    """
    active_js = "true" if active else "false"
    html_payload = f"""
    <script>
    (function() {{
        const IS_ACTIVE = {active_js};
        let pWin, pDoc;
        try {{
            pWin = window.parent || window;
            pDoc = pWin.document;
        }} catch (e) {{
            return;
        }}

        const existingCanvas = pDoc.getElementById('forestui-bg-canvas');
        if (!IS_ACTIVE) {{
            if (existingCanvas) existingCanvas.style.display = 'none';
            return;
        }}

        if (existingCanvas) {{
            existingCanvas.style.display = 'block';
            if (pWin.__forestUiInitialized) return;
        }}

        const canvas = existingCanvas || pDoc.createElement('canvas');
        canvas.id = 'forestui-bg-canvas';
        canvas.setAttribute('aria-hidden', 'true');
        canvas.style.cssText = 'position:fixed;inset:0;width:100vw;height:100vh;z-index:0;pointer-events:none;display:block;background:#030b11;';
        if (!existingCanvas) {{
            pDoc.body.insertBefore(canvas, pDoc.body.firstChild);
        }}

        function getScrollProgress() {{
            let scrollTop = pWin.scrollY || pDoc.documentElement.scrollTop || 0;
            let maxScroll = Math.max(1, (pDoc.documentElement.scrollHeight || 0) - pWin.innerHeight);
            const containers = pDoc.querySelectorAll('section[data-testid="stMain"], [data-testid="stAppViewContainer"], .main');
            containers.forEach(function(el) {{
                if (el && el.scrollHeight > el.clientHeight + 20) {{
                    const stMax = el.scrollHeight - el.clientHeight;
                    if (stMax > 0 && el.scrollTop >= 0) {{
                        scrollTop = el.scrollTop;
                        maxScroll = stMax;
                    }}
                }}
            }});
            return Math.min(1, Math.max(0, scrollTop / maxScroll));
        }}

        function initFallback2D() {{
            if (pWin.__forestUiInitialized) return;
            pWin.__forestUiInitialized = true;
            const ctx = canvas.getContext('2d');
            if (!ctx) return;

            const reduced = pWin.matchMedia && pWin.matchMedia('(prefers-reduced-motion: reduce)').matches;
            const stars = Array.from({{length: 140}}, function() {{
                return {{
                    x: Math.random(),
                    y: Math.random() * 0.65,
                    r: 0.7 + Math.random() * 1.4,
                    amber: Math.random() > 0.8,
                    phase: Math.random() * Math.PI * 2
                }};
            }});

            const trees = Array.from({{length: 48}}, function(_, i) {{
                return {{
                    nx: (i + 0.5) / 48 + (Math.random() - 0.5) * 0.015,
                    ny: 0.58 + Math.random() * 0.34,
                    s: 0.75 + Math.random() * 0.7
                }};
            }});

            let progress = 0;
            let t = 0;

            function resize() {{
                const dpr = Math.min(pWin.devicePixelRatio || 1, 2);
                canvas.width = Math.floor(pWin.innerWidth * dpr);
                canvas.height = Math.floor(pWin.innerHeight * dpr);
                ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            }}
            resize();
            pWin.addEventListener('resize', resize);

            function drawFrame() {{
                const w = pWin.innerWidth;
                const h = pWin.innerHeight;
                const target = getScrollProgress();
                progress += (target - progress) * 0.06;
                t += 0.016;

                ctx.fillStyle = '#030b11';
                ctx.fillRect(0, 0, w, h);

                const glow = ctx.createRadialGradient(w * 0.72, h * 0.32, 10, w * 0.72, h * 0.32, w * 0.55);
                glow.addColorStop(0, 'rgba(44, 218, 179, 0.09)');
                glow.addColorStop(1, 'rgba(3, 11, 17, 0)');
                ctx.fillStyle = glow;
                ctx.fillRect(0, 0, w, h);

                stars.forEach(function(st) {{
                    const alpha = 0.25 + 0.55 * Math.abs(Math.sin(t * 0.9 + st.phase));
                    ctx.fillStyle = st.amber ? 'rgba(174,149,80,' + alpha + ')' : 'rgba(229,238,245,' + alpha + ')';
                    ctx.beginPath();
                    ctx.arc(st.x * w, st.y * h, st.r, 0, Math.PI * 2);
                    ctx.fill();
                }});

                const clearThreshold = 1.05 - progress * 0.95;
                const horizonY = h * (0.62 - progress * 0.08);
                const terrainGrad = ctx.createLinearGradient(0, horizonY, w, h);
                terrainGrad.addColorStop(0, '#0c3f1b');
                terrainGrad.addColorStop(Math.max(0.05, Math.min(0.95, clearThreshold)), '#1b522d');
                terrainGrad.addColorStop(1, '#7a4a20');
                ctx.fillStyle = terrainGrad;
                ctx.beginPath();
                ctx.moveTo(0, horizonY + 18);
                ctx.lineTo(w * 0.35, horizonY - 8);
                ctx.lineTo(w * 0.72, horizonY + 6);
                ctx.lineTo(w, horizonY - 10);
                ctx.lineTo(w, h);
                ctx.lineTo(0, h);
                ctx.closePath();
                ctx.fill();

                trees.forEach(function(tr) {{
                    const tx = tr.nx * w;
                    const ty = tr.ny * h;
                    if (tr.nx > clearThreshold) {{
                        ctx.fillStyle = '#5a2f1a';
                        ctx.fillRect(tx - 3, ty - 4, 6, 6);
                    }} else {{
                        const sz = 16 * tr.s;
                        ctx.fillStyle = '#1b522d';
                        ctx.beginPath();
                        ctx.moveTo(tx, ty - sz * 1.4);
                        ctx.lineTo(tx - sz * 0.55, ty);
                        ctx.lineTo(tx + sz * 0.55, ty);
                        ctx.closePath();
                        ctx.fill();
                    }}
                }});

                [0.24, 0.68, 0.84].forEach(function(baseX, idx) {{
                    const dx = (baseX + Math.sin(t * (0.35 + idx * 0.12) + idx) * 0.06) * w;
                    const dy = (0.28 + idx * 0.09 + Math.cos(t * 0.8 + idx) * 0.025) * h;
                    const coneGrad = ctx.createLinearGradient(dx, dy, dx, dy + 130);
                    coneGrad.addColorStop(0, 'rgba(33, 197, 237, 0.18)');
                    coneGrad.addColorStop(1, 'rgba(33, 197, 237, 0)');
                    ctx.fillStyle = coneGrad;
                    ctx.beginPath();
                    ctx.moveTo(dx, dy);
                    ctx.lineTo(dx - 38, dy + 130);
                    ctx.lineTo(dx + 38, dy + 130);
                    ctx.closePath();
                    ctx.fill();

                    ctx.fillStyle = '#2a303a';
                    ctx.fillRect(dx - 11, dy - 3, 22, 6);
                    ctx.fillStyle = '#21c5ed';
                    ctx.beginPath();
                    ctx.arc(dx, dy, 2.5, 0, Math.PI * 2);
                    ctx.fill();
                }});

                if (!reduced && !pDoc.hidden) {{
                    pWin.requestAnimationFrame(drawFrame);
                }}
            }}
            drawFrame();
        }}

        function initThreeScene(THREE) {{
            if (pWin.__forestUiInitialized) return;
            pWin.__forestUiInitialized = true;

            const isMobile = pWin.innerWidth < 640;
            const reduced = pWin.matchMedia && pWin.matchMedia('(prefers-reduced-motion: reduce)').matches;

            let renderer;
            try {{
                renderer = new THREE.WebGLRenderer({{ canvas: canvas, alpha: true, antialias: !isMobile }});
            }} catch (err) {{
                pWin.__forestUiInitialized = false;
                initFallback2D();
                return;
            }}
            renderer.setPixelRatio(Math.min(pWin.devicePixelRatio || 1, 2));
            renderer.setSize(pWin.innerWidth, pWin.innerHeight, false);

            const scene = new THREE.Scene();
            scene.background = new THREE.Color(0x030b11);
            scene.fog = new THREE.Fog(0x030b11, 42, 165);

            const camera = new THREE.PerspectiveCamera(44, pWin.innerWidth / pWin.innerHeight, 0.5, 220);
            const camStart = new THREE.Vector3(16, 11.5, 34);
            const camEnd = new THREE.Vector3(-12, 34, 44);
            const lookStart = new THREE.Vector3(-4, 2.2, 0);
            const lookEnd = new THREE.Vector3(0, 0, -2);
            camera.position.copy(camStart);
            camera.lookAt(lookStart);

            // Lighting
            scene.add(new THREE.HemisphereLight(0x9fd8ff, 0x0b2a14, 0.72));
            const dirLight = new THREE.DirectionalLight(0xbfe8ff, 1.15);
            dirLight.position.set(-28, 42, 24);
            scene.add(dirLight);

            // Stars (~600 points)
            const starCount = isMobile ? 320 : 600;
            const starPos = new Float32Array(starCount * 3);
            const starCol = new Float32Array(starCount * 3);
            const cWhite = new THREE.Color(0xe5eef5);
            const cAmber = new THREE.Color(0xae9550);
            for (let i = 0; i < starCount; i++) {{
                starPos[i * 3] = (Math.random() - 0.5) * 180;
                starPos[i * 3 + 1] = 8 + Math.random() * 75;
                starPos[i * 3 + 2] = -20 - Math.random() * 110;
                const sc = Math.random() > 0.82 ? cAmber : cWhite;
                starCol[i * 3] = sc.r;
                starCol[i * 3 + 1] = sc.g;
                starCol[i * 3 + 2] = sc.b;
            }}
            const starGeo = new THREE.BufferGeometry();
            starGeo.setAttribute('position', new THREE.BufferAttribute(starPos, 3));
            starGeo.setAttribute('color', new THREE.BufferAttribute(starCol, 3));
            const starMat = new THREE.PointsMaterial({{ size: 1.35, vertexColors: true, transparent: true, opacity: 0.75, sizeAttenuation: false }});
            const stars = new THREE.Points(starGeo, starMat);
            scene.add(stars);

            // Low-poly terrain slab
            const tWidth = 96, tDepth = 64, segX = 36, segZ = 24;
            const terrainGeo = new THREE.PlaneGeometry(tWidth, tDepth, segX, segZ);
            terrainGeo.rotateX(-Math.PI / 2);
            const posAttr = terrainGeo.attributes.position;
            const vCount = posAttr.count;
            const colors = new Float32Array(vCount * 3);
            const baseHeights = new Float32Array(vCount);
            const vNoise = new Float32Array(vCount);

            for (let i = 0; i < vCount; i++) {{
                const vx = posAttr.getX(i);
                const vz = posAttr.getZ(i);
                const h = Math.sin(vx * 0.09) * 1.45 + Math.cos(vz * 0.12) * 1.15 + (Math.random() - 0.5) * 0.75;
                posAttr.setY(i, h);
                baseHeights[i] = h;
                vNoise[i] = (Math.random() - 0.5) * 0.14;
            }}
            terrainGeo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
            terrainGeo.computeVertexNormals();

            const terrainMat = new THREE.MeshLambertMaterial({{ vertexColors: true, flatShading: true }});
            const terrainMesh = new THREE.Mesh(terrainGeo, terrainMat);
            scene.add(terrainMesh);

            // Dark rock slab base beneath terrain
            const slabGeo = new THREE.BoxGeometry(tWidth, 6, tDepth);
            const slabMat = new THREE.MeshLambertMaterial({{ color: 0x08131b, flatShading: true }});
            const slabMesh = new THREE.Mesh(slabGeo, slabMat);
            slabMesh.position.y = -3.8;
            scene.add(slabMesh);

            // Trees & stumps (InstancedMesh)
            const treeCount = isMobile ? 280 : 620;
            const coneGeo = new THREE.ConeGeometry(0.95, 2.7, 6);
            coneGeo.translate(0, 1.9, 0);
            const cone2Geo = new THREE.ConeGeometry(0.72, 2.1, 6);
            cone2Geo.translate(0, 3.0, 0);
            const trunkGeo = new THREE.CylinderGeometry(0.14, 0.2, 0.95, 5);
            trunkGeo.translate(0, 0.45, 0);
            const stumpGeo = new THREE.BoxGeometry(0.42, 0.28, 0.38);
            stumpGeo.translate(0, 0.14, 0);

            const canopyMat1 = new THREE.MeshLambertMaterial({{ color: 0x1b522d, flatShading: true }});
            const canopyMat2 = new THREE.MeshLambertMaterial({{ color: 0x246339, flatShading: true }});
            const trunkMat = new THREE.MeshLambertMaterial({{ color: 0x5a2f1a, flatShading: true }});

            const instCone1 = new THREE.InstancedMesh(coneGeo, canopyMat1, treeCount);
            const instCone2 = new THREE.InstancedMesh(cone2Geo, canopyMat2, treeCount);
            const instTrunk = new THREE.InstancedMesh(trunkGeo, trunkMat, treeCount);
            const instStump = new THREE.InstancedMesh(stumpGeo, trunkMat, treeCount);
            scene.add(instCone1, instCone2, instTrunk, instStump);

            const treeMeta = [];
            const forestColors = [new THREE.Color(0x1b522d), new THREE.Color(0x246339), new THREE.Color(0x0c3f1b)];
            const dummy = new THREE.Object3D();

            for (let i = 0; i < treeCount; i++) {{
                const tx = (Math.random() - 0.5) * (tWidth - 6);
                const tz = (Math.random() - 0.5) * (tDepth - 6);
                const ty = Math.sin(tx * 0.09) * 1.45 + Math.cos(tz * 0.12) * 1.15;
                const sc = 0.7 + Math.random() * 0.72;
                const tiltX = (Math.random() - 0.5) * 0.08;
                const tiltZ = (Math.random() - 0.5) * 0.08;
                const rotY = Math.random() * Math.PI * 2;
                const nx = (tx + tWidth * 0.5) / tWidth;
                treeMeta.push({{ tx: tx, ty: ty, tz: tz, sc: sc, tiltX: tiltX, tiltZ: tiltZ, rotY: rotY, nx: nx, jitter: (Math.random() - 0.5) * 0.12 }});
                instCone1.setColorAt(i, forestColors[i % forestColors.length]);
                instCone2.setColorAt(i, forestColors[(i + 1) % forestColors.length]);
            }}
            if (instCone1.instanceColor) instCone1.instanceColor.needsUpdate = true;
            if (instCone2.instanceColor) instCone2.instanceColor.needsUpdate = true;

            // Drones (3) with spinning rotors and cyan scan cones
            const drones = [];
            const bodyMat = new THREE.MeshLambertMaterial({{ color: 0x2a303a, flatShading: true }});
            const rotorMat = new THREE.MeshBasicMaterial({{ color: 0x2cdab3, transparent: true, opacity: 0.6 }});
            const lightMat = new THREE.MeshBasicMaterial({{ color: 0x21c5ed }});
            const beamMat = new THREE.MeshBasicMaterial({{
                color: 0x21c5ed,
                transparent: true,
                opacity: 0.11,
                blending: THREE.AdditiveBlending,
                depthWrite: false,
                side: THREE.DoubleSide
            }});

            function createDrone(scaleVal) {{
                const g = new THREE.Group();
                const body = new THREE.Mesh(new THREE.BoxGeometry(1.3, 0.35, 1.8), bodyMat);
                g.add(body);

                const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.16, 8, 8), lightMat);
                beacon.position.set(0, 0.25, 0.55);
                g.add(beacon);

                const rotors = [];
                const armOffsets = [[-1.05, 0.15, -0.95], [1.05, 0.15, -0.95], [-1.05, 0.15, 0.95], [1.05, 0.15, 0.95]];
                armOffsets.forEach(function(off) {{
                    const arm = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.08, 0.1), bodyMat);
                    arm.position.set(off[0] * 0.5, 0.08, off[2] * 0.5);
                    arm.rotation.y = Math.atan2(off[2], off[0]);
                    g.add(arm);

                    const rotor = new THREE.Mesh(new THREE.CylinderGeometry(0.55, 0.55, 0.03, 8), rotorMat);
                    rotor.position.set(off[0], off[1], off[2]);
                    g.add(rotor);
                    rotors.push(rotor);
                }});

                const cone = new THREE.Mesh(new THREE.ConeGeometry(4.2, 13.5, 16, 1, true), beamMat);
                cone.position.set(0, -6.9, 0);
                g.add(cone);

                g.scale.setScalar(scaleVal);
                scene.add(g);
                return {{ group: g, rotors: rotors }};
            }}

            drones.push({{ obj: createDrone(1.15), rx: 14, rz: 10, cx: 10, cz: 8, cy: 9.5, speed: 0.24, phase: 0.4 }});
            drones.push({{ obj: createDrone(0.9), rx: 22, rz: 14, cx: -6, cz: -4, cy: 13.5, speed: 0.18, phase: 2.3 }});
            drones.push({{ obj: createDrone(0.85), rx: 18, rz: 16, cx: 4, cz: -12, cy: 15.0, speed: 0.21, phase: 4.5 }});

            const cGrass = new THREE.Color(0x2f9e4f);
            const cGrassDeep = new THREE.Color(0x1b522d);
            const cSoil = new THREE.Color(0xc98a3d);
            const cSoilDark = new THREE.Color(0x7a4a20);
            const tmpCol = new THREE.Color();

            let lastClear = -1;
            function updateTerrainAndTrees(uClear) {{
                if (Math.abs(uClear - lastClear) < 0.002) return;
                lastClear = uClear;
                const frontier = 1.08 - uClear * 1.05;

                const colAttr = terrainGeo.attributes.color;
                for (let i = 0; i < vCount; i++) {{
                    const vx = posAttr.getX(i);
                    const nx = (vx + tWidth * 0.5) / tWidth + vNoise[i];
                    const t = Math.min(1, Math.max(0, (nx - (frontier - 0.14)) / 0.24));
                    const gBase = baseHeights[i] > 0.3 ? cGrass : cGrassDeep;
                    const sBase = baseHeights[i] > 0.3 ? cSoil : cSoilDark;
                    tmpCol.copy(gBase).lerp(sBase, t);
                    colAttr.setXYZ(i, tmpCol.r, tmpCol.g, tmpCol.b);
                }}
                colAttr.needsUpdate = true;

                for (let i = 0; i < treeCount; i++) {{
                    const m = treeMeta[i];
                    const cleared = Math.min(1, Math.max(0, (m.nx + m.jitter - (frontier - 0.06)) / 0.12));
                    const treeScale = m.sc * (1 - cleared);
                    const stumpScale = m.sc * cleared;

                    dummy.position.set(m.tx, m.ty, m.tz);
                    dummy.rotation.set(m.tiltX, m.rotY, m.tiltZ);
                    dummy.scale.setScalar(Math.max(0.0001, treeScale));
                    dummy.updateMatrix();
                    instCone1.setMatrixAt(i, dummy.matrix);
                    instCone2.setMatrixAt(i, dummy.matrix);
                    instTrunk.setMatrixAt(i, dummy.matrix);

                    dummy.rotation.set(0, m.rotY, 0);
                    dummy.scale.setScalar(Math.max(0.0001, stumpScale));
                    dummy.updateMatrix();
                    instStump.setMatrixAt(i, dummy.matrix);
                }}
                instCone1.instanceMatrix.needsUpdate = true;
                instCone2.instanceMatrix.needsUpdate = true;
                instTrunk.instanceMatrix.needsUpdate = true;
                instStump.instanceMatrix.needsUpdate = true;
            }}

            function smoothstep(edge0, edge1, x) {{
                const t = Math.min(1, Math.max(0, (x - edge0) / (edge1 - edge0)));
                return t * t * (3 - 2 * t);
            }}
            function easeInOut(t) {{
                return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
            }}

            let progress = 0;
            let elapsed = 0;
            let rafId = null;
            const lookCurr = new THREE.Vector3();

            function onResize() {{
                camera.aspect = pWin.innerWidth / pWin.innerHeight;
                camera.updateProjectionMatrix();
                renderer.setSize(pWin.innerWidth, pWin.innerHeight, false);
            }}
            pWin.addEventListener('resize', onResize);

            function animate() {{
                if (pDoc.hidden) {{
                    rafId = null;
                    return;
                }}
                elapsed += 0.016;
                const target = getScrollProgress();
                progress += (target - progress) * 0.06;

                const eased = easeInOut(progress);
                camera.position.lerpVectors(camStart, camEnd, eased);
                lookCurr.lerpVectors(lookStart, lookEnd, progress);
                camera.lookAt(lookCurr);

                const uClear = smoothstep(0.05, 0.90, progress);
                updateTerrainAndTrees(uClear);

                starMat.opacity = 0.58 + 0.22 * Math.sin(elapsed * 0.8);

                drones.forEach(function(d) {{
                    const ang = elapsed * d.speed + d.phase;
                    const x = d.cx + Math.cos(ang) * d.rx;
                    const z = d.cz + Math.sin(ang * 1.3) * d.rz;
                    const y = d.cy + Math.sin(elapsed * 1.4 + d.phase) * 0.55;
                    d.obj.group.position.set(x, y, z);
                    d.obj.group.rotation.y = -ang + Math.PI * 0.5;
                    d.obj.group.rotation.z = Math.sin(ang) * 0.08;
                    d.obj.rotors.forEach(function(r) {{ r.rotation.y += 0.45; }});
                }});

                renderer.render(scene, camera);
                if (!reduced) {{
                    rafId = pWin.requestAnimationFrame(animate);
                }}
            }}

            pDoc.addEventListener('visibilitychange', function() {{
                if (!pDoc.hidden && !reduced && !rafId) {{
                    rafId = pWin.requestAnimationFrame(animate);
                }}
            }});

            updateTerrainAndTrees(0.06);
            animate();
        }}

        if (pWin.THREE) {{
            initThreeScene(pWin.THREE);
        }} else {{
            const s = pDoc.createElement('script');
            s.src = 'https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.min.js';
            s.onload = function() {{
                if (pWin.THREE) initThreeScene(pWin.THREE);
                else initFallback2D();
            }};
            s.onerror = function() {{
                initFallback2D();
            }};
            pDoc.head.appendChild(s);
            setTimeout(function() {{
                if (!pWin.__forestUiInitialized && !pWin.THREE) {{
                    initFallback2D();
                }}
            }}, 2600);
        }}
    }})();
    </script>
    """
    st.iframe(html_payload, height=1, width=1)


def apply_custom_theme():
    """Injects CSS for either ForestUI (Dark satellite patrol) or Minimal Light mode."""
    dark = is_dark_theme()
    _render_forest_webgl_background(dark)

    if dark:
        css = """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');

            :root {
                --bg:            #030b11;
                --bg-2:          #050f16;
                --surface:       rgba(10, 15, 22, 0.82);
                --surface-solid: #0a0f16;
                --border:        rgba(255, 255, 255, 0.07);
                --border-hover:  rgba(44, 218, 179, 0.55);
                --text:          #e5eef5;
                --text-body:     #8b97a6;
                --text-dim:      #5c6877;
                --teal:          #2cdab3;
                --teal-2:        #27dbab;
                --cyan:          #21c5ed;
                --grad-cta:      linear-gradient(135deg, #059669 0%, #0d9488 55%, #0e7490 100%);
                --amber:         #ae9550;
                --moss:          #599e71;
                --grad-accent:   linear-gradient(90deg, #ae9550 0%, #8e9b5f 45%, #599e71 100%);
                --radius-card:   14px;
                --radius-btn:    8px;
                --container:     1152px;
                --nav-h:         64px;
            }

            html, body {
                background-color: var(--bg) !important;
                color: var(--text) !important;
                font-family: 'Inter', system-ui, -apple-system, sans-serif;
            }

            .stApp,
            div[data-testid="stAppViewContainer"],
            section[data-testid="stMain"],
            .main {
                background: transparent !important;
                color: var(--text) !important;
                position: relative;
                z-index: 1;
            }

            /* Hide 1px WebGL injector iframe wrapper */
            div[data-testid="stElementContainer"]:has(iframe[height="1"]),
            div[data-testid="stElementContainer"]:has(iframe[style*="height: 1px"]),
            div[data-testid="stElementContainer"]:has(iframe[height="0"]) {
                display: none !important;
                height: 0 !important;
                margin: 0 !important;
                padding: 0 !important;
            }

            .block-container {
                max-width: var(--container) !important;
                padding-top: 1.5rem !important;
                padding-bottom: 3.5rem !important;
            }

            header[data-testid="stHeader"] {
                background: rgba(3, 11, 17, 0.72) !important;
                backdrop-filter: blur(14px) !important;
                -webkit-backdrop-filter: blur(14px) !important;
                border-bottom: 1px solid var(--border) !important;
            }

            section[data-testid="stSidebar"] {
                background: rgba(5, 15, 22, 0.90) !important;
                backdrop-filter: blur(16px) !important;
                -webkit-backdrop-filter: blur(16px) !important;
                border-right: 1px solid var(--border) !important;
                z-index: 20 !important;
            }
            section[data-testid="stSidebar"] * {
                color: var(--text) !important;
            }
            section[data-testid="stSidebar"] .stCaption,
            section[data-testid="stSidebar"] small {
                color: var(--text-dim) !important;
                font-family: 'JetBrains Mono', monospace !important;
                font-size: 11px !important;
            }

            /* Collapsible Hover-Rail Sidebar (Desktop) */
            @media (min-width: 768px) {
                section[data-testid="stSidebar"][data-collapsed="false"] {
                    width: 84px !important;
                    min-width: 84px !important;
                    max-width: 84px !important;
                    overflow-x: hidden !important;
                    transition: width 0.28s cubic-bezier(.2,.7,.2,1),
                                min-width 0.28s cubic-bezier(.2,.7,.2,1),
                                max-width 0.28s cubic-bezier(.2,.7,.2,1),
                                border-color 0.25s ease,
                                box-shadow 0.28s ease !important;
                }
                section[data-testid="stSidebar"][data-collapsed="false"]:hover,
                section[data-testid="stSidebar"][data-collapsed="false"]:focus-within {
                    width: 280px !important;
                    min-width: 280px !important;
                    max-width: 280px !important;
                    border-right-color: var(--border-hover) !important;
                    box-shadow: 12px 0 42px rgba(3, 11, 17, 0.80) !important;
                }
                section[data-testid="stSidebar"][data-collapsed="false"]:not(:hover):not(:focus-within) div[data-testid="stSidebarHeader"] {
                    padding: 0.45rem 0 0.2rem 0 !important;
                    min-height: 14px !important;
                }
                section[data-testid="stSidebar"][data-collapsed="false"]:not(:hover):not(:focus-within) div[data-testid="stSidebarCollapseButton"],
                section[data-testid="stSidebar"][data-collapsed="false"]:not(:hover):not(:focus-within) div[data-testid="stSidebarResizeHandle"] {
                    opacity: 0 !important;
                    pointer-events: none !important;
                }
                section[data-testid="stSidebar"][data-collapsed="false"]:not(:hover):not(:focus-within) [data-testid="stSidebarNav"],
                section[data-testid="stSidebar"][data-collapsed="false"]:not(:hover):not(:focus-within) ul[data-testid="stSidebarNavItems"],
                section[data-testid="stSidebar"][data-collapsed="false"]:not(:hover):not(:focus-within) ul[data-testid="stSidebarNavItems"] > li,
                section[data-testid="stSidebar"][data-collapsed="false"]:not(:hover):not(:focus-within) div[data-testid="stSidebarNavLinkContainer"] {
                    padding: 0 !important;
                    margin: 0 !important;
                    width: 100% !important;
                    display: flex !important;
                    flex-direction: column !important;
                    align-items: center !important;
                }
                section[data-testid="stSidebar"][data-collapsed="false"]:not(:hover):not(:focus-within) a[data-testid="stSidebarNavLink"] {
                    justify-content: center !important;
                    align-items: center !important;
                    gap: 0 !important;
                    padding: 0 !important;
                    width: 44px !important;
                    height: 44px !important;
                    margin: 3px auto !important;
                }
                section[data-testid="stSidebar"][data-collapsed="false"]:not(:hover):not(:focus-within) a[data-testid="stSidebarNavLink"] > span,
                section[data-testid="stSidebar"][data-collapsed="false"]:not(:hover):not(:focus-within) a[data-testid="stSidebarNavLink"] > div {
                    display: none !important;
                }
                section[data-testid="stSidebar"][data-collapsed="false"]:not(:hover):not(:focus-within) div[data-testid="stSidebarUserContent"] {
                    padding: 0.5rem 0 1.25rem 0 !important;
                    width: 100% !important;
                    display: flex !important;
                    flex-direction: column !important;
                    align-items: center !important;
                }
                section[data-testid="stSidebar"][data-collapsed="false"]:not(:hover):not(:focus-within) div[data-testid="stSidebarUserContent"] .sb-expanded-only,
                section[data-testid="stSidebar"][data-collapsed="false"]:not(:hover):not(:focus-within) div[data-testid="stSidebarUserContent"] hr,
                section[data-testid="stSidebar"][data-collapsed="false"]:not(:hover):not(:focus-within) div[data-testid="stSidebarUserContent"] .stButton,
                section[data-testid="stSidebar"][data-collapsed="false"]:not(:hover):not(:focus-within) div[data-testid="stSidebarUserContent"] [data-testid="stCaptionContainer"] {
                    display: none !important;
                }
                section[data-testid="stSidebar"][data-collapsed="false"]:not(:hover):not(:focus-within) .sb-collapsed-rail {
                    display: flex !important;
                }
                section[data-testid="stSidebar"][data-collapsed="false"]:hover .sb-collapsed-rail,
                section[data-testid="stSidebar"][data-collapsed="false"]:focus-within .sb-collapsed-rail {
                    display: none !important;
                }
            }

            .sb-collapsed-rail {
                display: none;
                flex-direction: column;
                align-items: center;
                gap: 10px;
                padding-top: 12px;
                width: 100%;
                border-top: 1px solid var(--border);
            }
            .sb-rail-chip {
                width: 44px;
                height: 44px;
                border-radius: 10px;
                background: rgba(10, 15, 22, 0.72);
                border: 1px solid var(--border);
                display: inline-flex;
                align-items: center;
                justify-content: center;
                color: var(--text-body) !important;
            }
            .sb-rail-chip-teal {
                background: rgba(44, 218, 179, 0.10);
                border-color: rgba(44, 218, 179, 0.30);
                color: var(--teal) !important;
            }

            /* Sidebar Nav Link Symbols + Styling */
            a[data-testid="stSidebarNavLink"] {
                display: flex !important;
                align-items: center !important;
                gap: 12px !important;
                border-radius: 10px !important;
                padding: 8px 12px !important;
                margin: 2px 0 !important;
                border: 1px solid transparent !important;
                color: var(--text-body) !important;
                transition: background 0.2s, border-color 0.2s, color 0.2s !important;
            }
            a[data-testid="stSidebarNavLink"] span {
                color: inherit !important;
                font-size: 13.5px !important;
                font-weight: 500 !important;
                white-space: nowrap !important;
            }
            a[data-testid="stSidebarNavLink"]:hover {
                background: rgba(44, 218, 179, 0.08) !important;
                border-color: rgba(44, 218, 179, 0.24) !important;
                color: var(--text) !important;
            }
            a[data-testid="stSidebarNavLink"][aria-current="page"] {
                background: rgba(44, 218, 179, 0.14) !important;
                border-color: rgba(44, 218, 179, 0.38) !important;
                color: var(--teal) !important;
            }
            a[data-testid="stSidebarNavLink"]::before {
                content: "";
                display: inline-block;
                width: 20px;
                height: 20px;
                flex-shrink: 0;
                background-color: currentColor;
                -webkit-mask-size: contain;
                mask-size: contain;
                -webkit-mask-repeat: no-repeat;
                mask-repeat: no-repeat;
                -webkit-mask-position: center;
                mask-position: center;
                /* Default icon (Home / Tree) */
                -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z'/%3E%3Cpolyline points='9 22 9 12 15 12 15 22'/%3E%3C/svg%3E");
                mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z'/%3E%3Cpolyline points='9 22 9 12 15 12 15 22'/%3E%3C/svg%3E");
            }
            a[data-testid="stSidebarNavLink"][href*="Dashboard"]::before {
                -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Crect x='3' y='3' width='7' height='7' rx='1'/%3E%3Crect x='14' y='3' width='7' height='7' rx='1'/%3E%3Crect x='14' y='14' width='7' height='7' rx='1'/%3E%3Crect x='3' y='14' width='7' height='7' rx='1'/%3E%3C/svg%3E");
                mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Crect x='3' y='3' width='7' height='7' rx='1'/%3E%3Crect x='14' y='3' width='7' height='7' rx='1'/%3E%3Crect x='14' y='14' width='7' height='7' rx='1'/%3E%3Crect x='3' y='14' width='7' height='7' rx='1'/%3E%3C/svg%3E");
            }
            a[data-testid="stSidebarNavLink"][href*="Satellite_Data"]::before {
                -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M13 7 9 3 5 7l4 4'/%3E%3Cpath d='m17 11 4 4-4 4-4-4'/%3E%3Cpath d='m8 12 4 4 6-6-4-4Z'/%3E%3Cpath d='m16 8 3-3'/%3E%3Cpath d='M9 21a6 6 0 0 0-6-6'/%3E%3C/svg%3E");
                mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M13 7 9 3 5 7l4 4'/%3E%3Cpath d='m17 11 4 4-4 4-4-4'/%3E%3Cpath d='m8 12 4 4 6-6-4-4Z'/%3E%3Cpath d='m16 8 3-3'/%3E%3Cpath d='M9 21a6 6 0 0 0-6-6'/%3E%3C/svg%3E");
            }
            a[data-testid="stSidebarNavLink"][href*="Change_Detection"]::before {
                -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpolygon points='12 2 2 7 12 12 22 7 12 2'/%3E%3Cpolyline points='2 17 12 22 22 17'/%3E%3Cpolyline points='2 12 12 17 22 12'/%3E%3C/svg%3E");
                mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpolygon points='12 2 2 7 12 12 22 7 12 2'/%3E%3Cpolyline points='2 17 12 22 22 17'/%3E%3Cpolyline points='2 12 12 17 22 12'/%3E%3C/svg%3E");
            }
            a[data-testid="stSidebarNavLink"][href*="Alerts"]::before {
                -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9'/%3E%3Cpath d='M13.73 21a2 2 0 0 1-3.46 0'/%3E%3C/svg%3E");
                mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9'/%3E%3Cpath d='M13.73 21a2 2 0 0 1-3.46 0'/%3E%3C/svg%3E");
            }
            a[data-testid="stSidebarNavLink"][href*="Interactive_Map"]::before {
                -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpolygon points='1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6'/%3E%3Cline x1='8' y1='2' x2='8' y2='18'/%3E%3Cline x1='16' y1='6' x2='16' y2='22'/%3E%3C/svg%3E");
                mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpolygon points='1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6'/%3E%3Cline x1='8' y1='2' x2='8' y2='18'/%3E%3Cline x1='16' y1='6' x2='16' y2='22'/%3E%3C/svg%3E");
            }
            a[data-testid="stSidebarNavLink"][href*="About_Project"]::before {
                -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M4 19.5A2.5 2.5 0 0 1 6.5 17H20'/%3E%3Cpath d='M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z'/%3E%3C/svg%3E");
                mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M4 19.5A2.5 2.5 0 0 1 6.5 17H20'/%3E%3Cpath d='M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z'/%3E%3C/svg%3E");
            }
            a[data-testid="stSidebarNavLink"][href*="Risk_and_Prevention"]::before {
                -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/%3E%3Cpath d='m9 12 2 2 4-4'/%3E%3C/svg%3E");
                mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/%3E%3Cpath d='m9 12 2 2 4-4'/%3E%3C/svg%3E");
            }

            h1, h2, h3, h4 {
                font-family: 'Space Grotesk', 'Inter', sans-serif !important;
                color: var(--text) !important;
                letter-spacing: -0.02em;
            }
            p, li, label, .stMarkdown {
                font-family: 'Inter', system-ui, sans-serif;
                color: var(--text-body);
            }
            .stMarkdown strong, .stMarkdown b {
                color: var(--text);
            }
            .stCaption, small {
                color: var(--text-dim) !important;
                font-family: 'JetBrains Mono', monospace !important;
                font-size: 11.5px !important;
            }

            /* Eyebrow & Accent Gradient Helpers */
            .forest-eyebrow {
                display: inline-block;
                font-family: 'JetBrains Mono', monospace;
                font-size: 11px;
                font-weight: 500;
                text-transform: uppercase;
                letter-spacing: 0.18em;
                color: var(--teal);
                margin-bottom: 10px;
            }
            .forest-accent {
                background: var(--grad-accent);
                -webkit-background-clip: text;
                background-clip: text;
                -webkit-text-fill-color: transparent;
                color: var(--amber);
            }
            .forest-veil {
                background: linear-gradient(180deg, rgba(3,11,17,0) 0%, rgba(3,11,17,.92) 18%, rgba(3,11,17,.92) 82%, rgba(3,11,17,0) 100%);
                padding: 28px 0;
            }

            /* Inputs, Selects, Popovers */
            div[data-baseweb="select"] > div,
            div[data-baseweb="select"] > div > div,
            input, textarea,
            div[data-testid="stNumberInput"] input {
                background-color: var(--surface-solid) !important;
                color: var(--text) !important;
                border-color: var(--border) !important;
                border-radius: var(--radius-btn) !important;
            }
            div[data-baseweb="select"] > div:hover,
            input:focus, textarea:focus {
                border-color: var(--border-hover) !important;
            }
            div[data-baseweb="select"] svg {
                fill: var(--text) !important;
                color: var(--text) !important;
            }
            div[data-baseweb="popover"],
            div[data-baseweb="popover"] > div,
            div[data-baseweb="menu"],
            ul[data-baseweb="menu"],
            ul[role="listbox"],
            ul[role="listbox"] li,
            li[role="option"] {
                background-color: var(--surface-solid) !important;
                color: var(--text) !important;
            }
            li[role="option"] * {
                color: var(--text) !important;
            }
            ul[role="listbox"] li:hover,
            li[role="option"]:hover,
            li[role="option"][aria-selected="true"] {
                background-color: rgba(44, 218, 179, 0.16) !important;
                color: var(--teal) !important;
            }

            /* Native Streamlit Metric Cards */
            div[data-testid="stMetric"] {
                background: var(--surface) !important;
                backdrop-filter: blur(12px);
                -webkit-backdrop-filter: blur(12px);
                border: 1px solid var(--border) !important;
                border-radius: var(--radius-card) !important;
                padding: 16px 18px !important;
                transition: transform 0.25s cubic-bezier(.2,.7,.2,1), border-color 0.25s, box-shadow 0.25s;
            }
            div[data-testid="stMetric"]:hover {
                border-color: var(--border-hover) !important;
                box-shadow: 0 8px 28px rgba(44, 218, 179, 0.10);
            }
            div[data-testid="stMetricValue"] {
                font-family: 'Space Grotesk', sans-serif !important;
                color: var(--text) !important;
                font-weight: 600 !important;
            }
            div[data-testid="stMetricLabel"] {
                font-family: 'JetBrains Mono', monospace !important;
                font-size: 11px !important;
                text-transform: uppercase !important;
                letter-spacing: 0.12em !important;
                color: var(--text-dim) !important;
            }

            /* Navbar & Brand */
            @keyframes forestPulse {
                0%, 100% { box-shadow: 0 0 10px #2cdab3; opacity: 1; }
                50% { box-shadow: 0 0 18px #2cdab3, 0 0 26px rgba(33,197,237,0.45); opacity: 0.65; }
            }
            @keyframes forestBlink {
                0%, 49% { opacity: 1; }
                50%, 100% { opacity: 0.25; }
            }
            .gl-navbar {
                border-bottom: 1px solid var(--border);
                background: rgba(3, 11, 17, 0.72);
                backdrop-filter: blur(14px);
                padding: 12px 16px;
                border-radius: var(--radius-card);
                margin-bottom: 22px;
                display: flex;
                align-items: center;
                justify-content: space-between;
                flex-wrap: wrap;
                gap: 12px;
            }
            div[data-testid="stHorizontalBlock"]:has(.gl-brand) {
                align-items: center !important;
                gap: 0.65rem !important;
            }
            div[data-testid="stHorizontalBlock"]:has(.gl-brand) div[data-testid="stElementContainer"],
            div[data-testid="stHorizontalBlock"]:has(.gl-brand) div[data-testid="stMarkdownContainer"] p {
                margin-top: 0 !important;
                margin-bottom: 0 !important;
            }
            div[data-testid="stHorizontalBlock"]:has(.gl-brand) .stButton {
                margin: 0 !important;
            }
            div[data-testid="stHorizontalBlock"]:has(.gl-brand) .stButton > button {
                height: 36px !important;
                min-height: 36px !important;
                padding: 0 14px !important;
                font-size: 11px !important;
                line-height: 1 !important;
                white-space: nowrap !important;
                display: inline-flex !important;
                align-items: center !important;
                justify-content: center !important;
                width: 100% !important;
                min-width: 92px !important;
            }
            .gl-brand { display: flex; align-items: center; gap: 10px; flex-wrap: nowrap; white-space: nowrap; min-height: 36px; }
            .gl-logo-dot {
                width: 9px; height: 9px;
                background: var(--teal);
                border-radius: 9999px;
                box-shadow: 0 0 10px var(--teal);
                animation: forestPulse 2s ease-in-out infinite;
                flex-shrink: 0;
            }
            .gl-logo-box {
                width: 32px; height: 32px;
                background: rgba(44, 218, 179, 0.10);
                border: 1px solid rgba(44, 218, 179, 0.35);
                border-radius: 8px;
                display: flex; align-items: center; justify-content: center;
                color: var(--teal); font-weight: 700; font-size: 15px;
                font-family: 'Space Grotesk', sans-serif;
                flex-shrink: 0;
            }
            .gl-brand-name {
                font-family: 'Space Grotesk', sans-serif;
                font-weight: 600; font-size: 18px; letter-spacing: -0.02em;
                color: var(--text); white-space: nowrap; flex-shrink: 0;
            }
            .gl-brand-sub {
                font-family: 'JetBrains Mono', monospace;
                font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.14em;
                color: var(--text-dim); margin-left: 8px; padding-left: 12px;
                border-left: 1px solid var(--border); white-space: nowrap; flex-shrink: 0;
            }

            /* Page Headers */
            .gl-page-title {
                font-family: 'Space Grotesk', sans-serif;
                font-size: clamp(28px, 3.2vw, 40px);
                font-weight: 600;
                letter-spacing: -0.02em;
                color: var(--text);
                margin: 0 0 6px 0;
                line-height: 1.1;
            }
            .gl-page-sub {
                font-size: 15.5px;
                color: var(--text-body);
                margin: 0 0 18px 0;
                line-height: 1.6;
                max-width: 720px;
            }

            /* Hero */
            .gl-hero-wrap {
                text-align: left;
                padding: 20px 24px 24px 0;
                background: linear-gradient(90deg, rgba(3,11,17,0.78) 0%, rgba(3,11,17,0.45) 70%, rgba(3,11,17,0) 100%);
                border-radius: var(--radius-card);
            }
            .gl-pill {
                display: inline-block;
                padding: 4px 12px;
                border: 1px solid rgba(44, 218, 179, 0.28);
                border-radius: 6px;
                font-family: 'JetBrains Mono', monospace;
                font-size: 11px;
                font-weight: 500;
                text-transform: uppercase;
                letter-spacing: 0.18em;
                color: var(--teal);
                background: rgba(44, 218, 179, 0.08);
                margin-bottom: 16px;
            }
            .gl-hero-h1 {
                font-family: 'Space Grotesk', sans-serif;
                font-size: clamp(36px, 4.6vw, 62px);
                font-weight: 600;
                letter-spacing: -0.025em;
                line-height: 1.06;
                color: var(--text);
                margin: 0 0 16px 0;
            }
            .gl-hero-p {
                font-size: 16px;
                color: var(--text-body);
                max-width: 560px;
                margin: 0 0 14px 0;
                line-height: 1.65;
            }

            /* Bottom-Right / Hero HUD Card */
            .forest-hud {
                background: var(--surface);
                backdrop-filter: blur(14px);
                -webkit-backdrop-filter: blur(14px);
                border: 1px solid var(--border);
                border-radius: var(--radius-card);
                padding: 18px 20px;
                font-family: 'JetBrains Mono', monospace;
                font-size: 11px;
                line-height: 1.85;
                color: var(--text-body);
                letter-spacing: 0.08em;
                text-transform: uppercase;
            }
            .forest-hud-live {
                color: var(--teal);
                font-weight: 600;
                letter-spacing: 0.16em;
                margin-bottom: 6px;
                display: flex;
                align-items: center;
                gap: 8px;
            }
            .forest-hud-dot {
                width: 7px; height: 7px; border-radius: 9999px;
                background: var(--teal);
                box-shadow: 0 0 8px var(--teal);
                animation: forestBlink 1.8s infinite;
                display: inline-block;
            }
            .forest-hud-val { color: var(--text); font-weight: 600; }
            .forest-hud-alert { color: var(--cyan); font-weight: 600; }

            /* Stat Strip & Metric Cards */
            .metric-card {
                background: var(--surface);
                backdrop-filter: blur(12px);
                -webkit-backdrop-filter: blur(12px);
                border: 1px solid var(--border);
                border-radius: var(--radius-card);
                padding: 22px 18px;
                text-align: left;
                margin-bottom: 12px;
                position: relative;
                transition: transform 0.25s cubic-bezier(.2,.7,.2,1), border-color 0.25s, box-shadow 0.25s;
            }
            .metric-card:hover {
                transform: translateY(-4px);
                border-color: var(--border-hover);
                box-shadow: 0 10px 30px rgba(44, 218, 179, 0.10);
            }
            .metric-value {
                font-family: 'Space Grotesk', sans-serif;
                color: var(--text);
                font-size: 34px;
                font-weight: 600;
                letter-spacing: -0.025em;
                line-height: 1.1;
                margin-bottom: 6px;
            }
            .metric-unit {
                color: var(--teal);
                font-size: 18px;
                font-weight: 500;
                margin-left: 3px;
            }
            .metric-title {
                font-family: 'JetBrains Mono', monospace;
                color: var(--text-dim);
                font-size: 10.5px;
                font-weight: 500;
                text-transform: uppercase;
                letter-spacing: 0.16em;
            }

            /* Feature / Capability Glass Cards with Corner Bracket */
            .gl-card {
                background: var(--surface);
                backdrop-filter: blur(12px);
                -webkit-backdrop-filter: blur(12px);
                border: 1px solid var(--border);
                border-radius: var(--radius-card);
                padding: 24px;
                margin-bottom: 12px;
                position: relative;
                transition: transform 0.28s cubic-bezier(.2,.7,.2,1), border-color 0.25s, box-shadow 0.28s;
            }
            .gl-card::after {
                content: "";
                position: absolute;
                top: 12px;
                right: 12px;
                width: 8px;
                height: 8px;
                border-top: 1.5px solid var(--teal);
                border-right: 1.5px solid var(--teal);
                opacity: 0;
                transition: opacity 0.22s ease, transform 0.22s ease;
                transform: translate(-3px, 3px);
            }
            .gl-card:hover {
                transform: translateY(-6px) scale(1.015);
                border-color: var(--border-hover);
                box-shadow: 0 14px 36px rgba(44, 218, 179, 0.12);
            }
            .gl-card:hover::after {
                opacity: 1;
                transform: translate(0, 0);
            }
            .forest-icon-chip {
                width: 36px;
                height: 36px;
                border-radius: 9px;
                background: rgba(44, 218, 179, 0.09);
                border: 1px solid rgba(44, 218, 179, 0.24);
                display: inline-flex;
                align-items: center;
                justify-content: center;
                color: var(--teal);
                margin-bottom: 12px;
                flex-shrink: 0;
            }
            .gl-card-head {
                font-family: 'Space Grotesk', sans-serif;
                font-weight: 600;
                font-size: 16px;
                color: var(--text);
                display: flex;
                align-items: center;
                gap: 8px;
                margin-bottom: 8px;
            }
            .gl-dot {
                width: 7px; height: 7px;
                background-color: var(--teal);
                box-shadow: 0 0 8px var(--teal);
                border-radius: 9999px;
                display: inline-block;
            }
            .gl-card-body {
                font-size: 13.5px;
                color: var(--text-body);
                line-height: 1.6;
            }

            /* Glass Panels */
            .gl-panel {
                background: var(--surface);
                backdrop-filter: blur(12px);
                -webkit-backdrop-filter: blur(12px);
                border: 1px solid var(--border);
                border-radius: var(--radius-card);
                padding: 18px 20px;
                margin-bottom: 14px;
                color: var(--text);
            }
            .gl-panel-label {
                font-family: 'JetBrains Mono', monospace;
                font-size: 10.5px;
                text-transform: uppercase;
                color: var(--teal);
                font-weight: 600;
                letter-spacing: 0.16em;
                margin-bottom: 12px;
            }

            /* Partner / Stack Band */
            .forest-partner-band {
                background: rgba(5, 15, 22, 0.72);
                backdrop-filter: blur(10px);
                border: 1px solid var(--border);
                border-radius: 10px;
                padding: 12px 18px;
                display: flex;
                align-items: center;
                justify-content: space-between;
                flex-wrap: wrap;
                gap: 14px;
                margin: 18px 0 24px 0;
            }
            .forest-partner-label {
                font-family: 'JetBrains Mono', monospace;
                font-size: 10px;
                letter-spacing: 0.18em;
                text-transform: uppercase;
                color: var(--text-dim);
            }
            .forest-partner-items {
                display: flex;
                align-items: center;
                flex-wrap: wrap;
                gap: 20px;
                font-family: 'Space Grotesk', sans-serif;
                font-size: 13px;
                font-weight: 600;
                color: rgba(229, 238, 245, 0.55);
                letter-spacing: 0.04em;
            }

            /* Status Badges */
            .mode-badge-live {
                display: inline-flex; align-items: center; gap: 6px;
                background: rgba(44, 218, 179, 0.12); color: var(--teal);
                border: 1px solid rgba(44, 218, 179, 0.38);
                padding: 4px 11px; border-radius: 6px;
                font-family: 'JetBrains Mono', monospace;
                font-size: 10.5px; font-weight: 600; letter-spacing: 0.08em;
                text-transform: uppercase; white-space: nowrap; flex-shrink: 0;
            }
            .mode-badge-demo {
                display: inline-flex; align-items: center; gap: 6px;
                background: rgba(174, 149, 80, 0.12); color: var(--amber);
                border: 1px solid rgba(174, 149, 80, 0.38);
                padding: 4px 11px; border-radius: 6px;
                font-family: 'JetBrains Mono', monospace;
                font-size: 10.5px; font-weight: 600; letter-spacing: 0.08em;
                text-transform: uppercase; white-space: nowrap; flex-shrink: 0;
            }

            /* Segmented Control (Theme Toggle) */
            div[data-testid="stSegmentedControl"] div[data-baseweb="button-group"] {
                background-color: var(--surface-solid) !important;
                border: 1px solid var(--border) !important;
                border-radius: var(--radius-btn) !important;
            }
            div[data-testid="stSegmentedControl"] button {
                background-color: transparent !important;
                color: var(--text-body) !important;
                border: none !important;
                min-width: 36px !important;
                padding: 4px 9px !important;
            }
            div[data-testid="stSegmentedControl"] button[aria-pressed="true"],
            div[data-testid="stSegmentedControl"] button[aria-checked="true"] {
                background: var(--grad-cta) !important;
                color: #ffffff !important;
            }
            div[data-testid="stSegmentedControl"] button[aria-pressed="true"] *,
            div[data-testid="stSegmentedControl"] button[aria-checked="true"] * {
                color: #ffffff !important;
                fill: #ffffff !important;
            }

            /* Buttons (ForestUI Primary Emerald-Teal + Secondary Glass) */
            .stButton > button[kind="primary"],
            .stFormSubmitButton > button[kind="primary"],
            button[data-testid="stBaseButton-primary"],
            button[data-testid="stBaseButton-primaryFormSubmit"] {
                background: var(--grad-cta) !important;
                color: #ffffff !important;
                border: 1px solid rgba(44, 218, 179, 0.35) !important;
                border-radius: var(--radius-btn) !important;
                font-family: 'JetBrains Mono', monospace !important;
                font-size: 12px !important;
                font-weight: 600 !important;
                letter-spacing: 0.04em !important;
                padding: 0.68rem 1.25rem !important;
                box-shadow: 0 2px 12px rgba(13, 148, 136, 0.25) !important;
                transition: transform 0.2s cubic-bezier(.2,.7,.2,1), box-shadow 0.25s !important;
            }
            .stButton > button[kind="primary"] *,
            .stButton > button[kind="primary"] p,
            .stFormSubmitButton > button[kind="primary"] *,
            .stFormSubmitButton > button[kind="primary"] p,
            button[data-testid="stBaseButton-primary"] *,
            button[data-testid="stBaseButton-primaryFormSubmit"] * {
                color: #ffffff !important;
                fill: #ffffff !important;
            }
            .stButton > button[kind="primary"]:hover,
            .stFormSubmitButton > button[kind="primary"]:hover,
            button[data-testid="stBaseButton-primary"]:hover,
            button[data-testid="stBaseButton-primaryFormSubmit"]:hover {
                transform: translateY(-1px) !important;
                box-shadow: 0 4px 18px rgba(13, 148, 136, 0.40) !important;
            }
            .stButton > button:not([kind="primary"]),
            .stFormSubmitButton > button:not([kind="primary"]),
            .stDownloadButton > button {
                background: var(--surface) !important;
                color: var(--text) !important;
                border: 1px solid var(--border) !important;
                border-radius: var(--radius-btn) !important;
                font-family: 'JetBrains Mono', monospace !important;
                font-size: 12px !important;
                font-weight: 500 !important;
                letter-spacing: 0.04em !important;
                padding: 0.68rem 1.15rem !important;
                transition: border-color 0.2s, transform 0.2s !important;
            }
            .stButton > button:not([kind="primary"]):hover,
            .stDownloadButton > button:hover {
                border-color: var(--border-hover) !important;
                color: var(--teal) !important;
            }
            button:focus-visible, a:focus-visible, input:focus-visible, select:focus-visible {
                outline: 2px solid var(--cyan) !important;
                outline-offset: 2px !important;
            }

            /* Tabs, Expanders, Dataframes */
            .stTabs [data-baseweb="tab-list"] {
                gap: 8px;
                border-bottom: 1px solid var(--border);
                background: transparent;
            }
            .stTabs [data-baseweb="tab"] {
                font-family: 'JetBrains Mono', monospace;
                font-size: 12px;
                letter-spacing: 0.06em;
                text-transform: uppercase;
                font-weight: 500;
                color: var(--text-body);
                padding: 10px 14px;
                background: transparent;
            }
            .stTabs [aria-selected="true"] {
                color: var(--teal) !important;
                border-bottom: 2px solid var(--teal) !important;
                font-weight: 600;
            }
            div[data-testid="stExpander"] {
                background: var(--surface) !important;
                backdrop-filter: blur(12px);
                border: 1px solid var(--border) !important;
                border-radius: var(--radius-card) !important;
            }
            div[data-testid="stDataFrame"] {
                background: var(--surface) !important;
                border: 1px solid var(--border) !important;
                border-radius: var(--radius-card) !important;
                overflow: hidden;
            }

            /* Disclaimer Box */
            .disclaimer-box {
                background: var(--surface);
                backdrop-filter: blur(12px);
                border: 1px solid var(--border);
                border-left: 3px solid var(--teal);
                padding: 14px 18px;
                border-radius: var(--radius-card);
                font-size: 13px;
                color: var(--text-body);
                margin: 16px 0 20px 0;
                line-height: 1.6;
            }
            .disclaimer-box b { color: var(--text); }

            hr {
                border-color: var(--border) !important;
            }

            @media (prefers-reduced-motion: reduce) {
                *, *::before, *::after {
                    animation-duration: 0.01ms !important;
                    animation-iteration-count: 1 !important;
                    transition-duration: 0.01ms !important;
                }
            }
            @media (max-width: 640px) {
                .forest-hud { display: none !important; }
                .gl-hero-h1 { font-size: 38px !important; }
            }
        </style>
        """
    else:
        css = """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');
            html, body, .stApp, [class*="css"] {
                font-family: 'Inter', system-ui, -apple-system, sans-serif;
                background-color: #ffffff;
                color: #111111;
            }
            div[data-testid="stElementContainer"]:has(iframe[height="1"]),
            div[data-testid="stElementContainer"]:has(iframe[style*="height: 1px"]),
            div[data-testid="stElementContainer"]:has(iframe[height="0"]) {
                display: none !important;
                height: 0 !important;
            }
            section[data-testid="stSidebar"] { background-color: #f9fafb; border-right: 1px solid #e5e7eb; }
            section[data-testid="stSidebar"] * { color: #111111; }
            h1, h2, h3, h4 { font-family: 'Space Grotesk', 'Inter', sans-serif !important; }
            .forest-eyebrow {
                display: inline-block; font-family: 'JetBrains Mono', monospace;
                font-size: 11px; font-weight: 600; text-transform: uppercase;
                letter-spacing: 0.16em; color: #059669; margin-bottom: 8px;
            }
            .forest-accent { color: #059669; }
            .gl-navbar {
                border-bottom: 1px solid #e5e7eb; background: #ffffff;
                padding: 12px 0 14px 0; margin-bottom: 22px;
                display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px;
            }
            div[data-testid="stHorizontalBlock"]:has(.gl-brand) {
                align-items: center !important;
                gap: 0.65rem !important;
            }
            div[data-testid="stHorizontalBlock"]:has(.gl-brand) div[data-testid="stElementContainer"],
            div[data-testid="stHorizontalBlock"]:has(.gl-brand) div[data-testid="stMarkdownContainer"] p {
                margin-top: 0 !important;
                margin-bottom: 0 !important;
            }
            div[data-testid="stHorizontalBlock"]:has(.gl-brand) .stButton {
                margin: 0 !important;
            }
            div[data-testid="stHorizontalBlock"]:has(.gl-brand) .stButton > button {
                height: 36px !important;
                min-height: 36px !important;
                padding: 0 14px !important;
                font-size: 11px !important;
                line-height: 1 !important;
                white-space: nowrap !important;
                display: inline-flex !important;
                align-items: center !important;
                justify-content: center !important;
                width: 100% !important;
                min-width: 92px !important;
            }
            .gl-brand { display: flex; align-items: center; gap: 10px; flex-wrap: nowrap; white-space: nowrap; min-height: 36px; }
            .gl-logo-dot { width: 8px; height: 8px; background: #10b981; border-radius: 9999px; flex-shrink: 0; }
            .gl-logo-box {
                width: 34px; height: 34px; background-color: #000000; border-radius: 6px;
                display: flex; align-items: center; justify-content: center;
                color: #10b981; font-weight: 800; font-size: 18px; flex-shrink: 0;
            }
            .gl-brand-name { font-weight: 700; font-size: 17px; letter-spacing: -0.02em; color: #111111; white-space: nowrap; flex-shrink: 0; }
            .gl-brand-sub { font-size: 12px; color: #6b7280; margin-left: 8px; padding-left: 10px; border-left: 1px solid #e5e7eb; white-space: nowrap; flex-shrink: 0; }
            .gl-page-title { font-size: 32px; font-weight: 700; letter-spacing: -0.025em; color: #111111; margin: 0 0 4px 0; line-height: 1.15; }
            .gl-page-sub { font-size: 15px; color: #4b5563; margin: 0 0 18px 0; }
            .gl-hero-wrap { text-align: left; padding: 14px 12px 22px 0; }
            .gl-pill {
                display: inline-block; padding: 4px 12px; border: 1px solid #d1d5db; border-radius: 9999px;
                font-family: 'JetBrains Mono', monospace; font-size: 11px; font-weight: 500; color: #059669; background: #ffffff; margin-bottom: 14px;
            }
            .gl-hero-h1 { font-size: 46px; font-weight: 700; letter-spacing: -0.03em; line-height: 1.08; color: #111111; margin: 0 0 14px 0; }
            .gl-hero-p { font-size: 16px; color: #4b5563; max-width: 620px; margin: 0 0 12px 0; line-height: 1.6; }
            .forest-hud {
                background: #f9fafb; border: 1px solid #e5e7eb; border-radius: 12px;
                padding: 16px 18px; font-family: 'JetBrains Mono', monospace; font-size: 11px; line-height: 1.8; color: #4b5563;
            }
            .forest-hud-live { color: #059669; font-weight: 700; margin-bottom: 4px; display: flex; align-items: center; gap: 6px; }
            .forest-hud-dot { width: 7px; height: 7px; border-radius: 9999px; background: #10b981; display: inline-block; }
            .forest-hud-val { color: #111111; font-weight: 600; }
            .forest-hud-alert { color: #0284c7; font-weight: 600; }
            .forest-partner-band {
                background: #f9fafb; border: 1px solid #e5e7eb; border-radius: 10px;
                padding: 12px 18px; display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px; margin: 14px 0 22px 0;
            }
            .forest-partner-label { font-family: 'JetBrains Mono', monospace; font-size: 10px; letter-spacing: 0.15em; text-transform: uppercase; color: #6b7280; }
            .forest-partner-items { display: flex; gap: 18px; flex-wrap: wrap; font-size: 13px; font-weight: 600; color: #4b5563; }
            .metric-card {
                background: #ffffff; border: 1px solid #e5e7eb; border-radius: 12px;
                padding: 20px 16px; text-align: left; transition: border-color 0.15s ease, box-shadow 0.15s ease; margin-bottom: 12px;
            }
            .metric-card:hover { border-color: #10b981; box-shadow: 0 4px 12px rgba(0, 0, 0, 0.04); }
            .metric-value { color: #111111; font-size: 30px; font-weight: 700; letter-spacing: -0.02em; margin-bottom: 4px; }
            .metric-unit { color: #059669; font-size: 16px; margin-left: 2px; }
            .metric-title { font-family: 'JetBrains Mono', monospace; color: #6b7280; font-size: 11px; text-transform: uppercase; letter-spacing: 0.1em; }
            .gl-card { background: #ffffff; border: 1px solid #e5e7eb; border-radius: 12px; padding: 20px; transition: border-color 0.15s ease; margin-bottom: 12px; }
            .gl-card:hover { border-color: #10b981; }
            .forest-icon-chip {
                width: 34px; height: 34px; border-radius: 8px; background: #ecfdf5; border: 1px solid #a7f3d0;
                display: inline-flex; align-items: center; justify-content: center; color: #059669; margin-bottom: 10px;
            }
            .gl-card-head { font-weight: 700; font-size: 16px; color: #111111; display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
            .gl-dot { width: 8px; height: 8px; background-color: #10b981; border-radius: 9999px; display: inline-block; }
            .gl-card-body { font-size: 13.5px; color: #4b5563; line-height: 1.5; }
            .gl-panel { background: #f9fafb; border: 1px solid #e5e7eb; border-radius: 12px; padding: 18px 20px; margin-bottom: 14px; color: #111111; }
            .gl-panel-label { font-family: 'JetBrains Mono', monospace; font-size: 11px; text-transform: uppercase; color: #6b7280; font-weight: 600; letter-spacing: 0.08em; margin-bottom: 10px; }
            .mode-badge-live {
                display: inline-flex; align-items: center; gap: 6px; background: #ecfdf5; color: #059669;
                border: 1px solid #a7f3d0; padding: 4px 11px; border-radius: 6px; font-family: 'JetBrains Mono', monospace; font-size: 11px; font-weight: 600;
                white-space: nowrap; flex-shrink: 0;
            }
            .mode-badge-demo {
                display: inline-flex; align-items: center; gap: 6px; background: #f9fafb; color: #4b5563;
                border: 1px solid #d1d5db; padding: 4px 11px; border-radius: 6px; font-family: 'JetBrains Mono', monospace; font-size: 11px; font-weight: 600;
                white-space: nowrap; flex-shrink: 0;
            }
            div[data-testid="stSegmentedControl"] div[data-baseweb="button-group"] {
                background-color: #ffffff !important; border: 1px solid #d1d5db !important; border-radius: 8px !important;
            }
            div[data-testid="stSegmentedControl"] button {
                background-color: transparent !important; color: #111111 !important; border: none !important; min-width: 36px !important; padding: 4px 9px !important;
            }
            div[data-testid="stSegmentedControl"] button[aria-pressed="true"],
            div[data-testid="stSegmentedControl"] button[aria-checked="true"] {
                background-color: #000000 !important; color: #ffffff !important;
            }
            div[data-testid="stSegmentedControl"] button[aria-pressed="true"] *,
            div[data-testid="stSegmentedControl"] button[aria-checked="true"] * {
                color: #ffffff !important; fill: #ffffff !important;
            }
            .stButton > button[kind="primary"] {
                background-color: #000000 !important; color: #ffffff !important;
                border: 1px solid #000000 !important; border-radius: 8px !important; font-weight: 600 !important;
            }
            .stButton > button:not([kind="primary"]), .stDownloadButton > button {
                background-color: #ffffff !important; color: #111111 !important;
                border: 1px solid #d1d5db !important; border-radius: 8px !important; font-weight: 500 !important;
            }
            .stTabs [data-baseweb="tab-list"] { gap: 6px; border-bottom: 1px solid #e5e7eb; background: transparent; }
            .stTabs [data-baseweb="tab"] { font-size: 14px; font-weight: 500; color: #4b5563; padding: 8px 14px; background: transparent; }
            .stTabs [aria-selected="true"] { color: #10b981 !important; border-bottom: 2px solid #10b981 !important; font-weight: 600; }
            .disclaimer-box {
                background-color: #f9fafb; border: 1px solid #e5e7eb; border-left: 3px solid #10b981;
                padding: 12px 16px; border-radius: 8px; font-size: 13px; color: #4b5563; margin: 14px 0 20px 0;
            }
        </style>
        """

    st.markdown(css, unsafe_allow_html=True)


def render_probability_bars(
    items: Dict[str, float],
    unit: str = "%",
    highlight_top: int = 1,
    panel_title: Optional[str] = None
):
    """
    Renders horizontal score bars styled with ForestUI dark-glass + teal/cyan accents.
    Emits single-line HTML (zero 4-space indentation) so Streamlit Markdown never renders raw HTML.
    """
    if not items:
        return
    dark = is_dark_theme()
    sorted_items = sorted(items.items(), key=lambda x: x[1], reverse=True)
    max_val = max(v for _, v in sorted_items) or 1.0

    track_bg = "rgba(255, 255, 255, 0.06)" if dark else "#f3f4f6"
    other_label = "#e5eef5" if dark else "#374151"
    other_val = "#8b97a6" if dark else "#6b7280"
    other_bar = "#334155" if dark else "#9ca3af"
    top_text = "#2cdab3" if dark else "#059669"
    top_bar_bg = "linear-gradient(90deg, #2cdab3 0%, #21c5ed 100%)" if dark else "#10b981"
    badge_fg = "#03130f" if dark else "#ffffff"
    badge_bg = "#2cdab3" if dark else "#10b981"

    parts = []
    if panel_title:
        parts.append(f'<div class="gl-panel"><div class="gl-panel-label">{panel_title}</div>')
    parts.append('<div style="display:flex; flex-direction:column; gap:13px;">')

    for idx, (label, val) in enumerate(sorted_items):
        is_top = idx < highlight_top
        width_pct = min(max((val / max_val) * 100.0, 2.0), 100.0) if val > 0 else 0.0
        l_col = top_text if is_top else other_label
        v_col = top_text if is_top else other_val
        b_style = top_bar_bg if is_top else other_bar
        badge = f'<span style="margin-left:8px; font-family:\'JetBrains Mono\',monospace; font-size:9.5px; background:{badge_bg}; color:{badge_fg}; padding:1px 6px; border-radius:4px; font-weight:700; letter-spacing:0.08em;">TOP</span>' if idx == 0 else ""
        val_str = f"{val:,.2f}{unit}" if unit else f"{val:.3f}"

        parts.append(
            f'<div>'
            f'<div style="display:flex; justify-content:space-between; font-size:13.5px; margin-bottom:5px;">'
            f'<span style="font-weight:600; color:{l_col};">{label}{badge}</span>'
            f'<span style="font-family:\'JetBrains Mono\',monospace; font-size:12px; font-weight:{"700" if is_top else "500"}; color:{v_col};">{val_str}</span>'
            f'</div>'
            f'<div style="height:7px; background-color:{track_bg}; border-radius:9999px; overflow:hidden;">'
            f'<div style="height:100%; width:{width_pct:.1f}%; background:{b_style}; border-radius:9999px;"></div>'
            f'</div>'
            f'</div>'
        )

    parts.append('</div>')
    if panel_title:
        parts.append('</div>')

    st.markdown("".join(parts), unsafe_allow_html=True)


def init_session_state():
    """Initializes global session state variables on first run using real-time rolling dates."""
    get_active_theme()
    if "auth_user" not in st.session_state:
        st.session_state["auth_user"] = None

    if "initialized" not in st.session_state:
        init_db()
        ensure_default_demo_user()
        seed_demo_database()

        win = get_realtime_comparison_windows()
        st.session_state["initialized"] = True
        st.session_state["mode"] = os.environ.get("FORESTWATCH_MODE", "LIVE" if os.environ.get("EE_PROJECT_ID") else "DEMO")
        st.session_state["current_analysis"] = None
        st.session_state["current_metadata"] = None
        st.session_state["current_alert"] = None
        st.session_state["selected_dataset_id"] = "melghat_geotiff_demo"
        st.session_state["loaded_early_array"] = None
        st.session_state["loaded_late_array"] = None

        try:
            demo_res = run_demo_pipeline("melghat_geotiff_demo")
            st.session_state["current_analysis"] = demo_res["detection_results"]
            st.session_state["current_metadata"] = {
                "analysis_id": "ANL-RT-INDIA-01",
                "region_name": demo_res["dataset_info"]["region"],
                "date_earlier": win["p1_start"],
                "date_later": win["p2_end"],
                "comparison_period": f"{win['p1_start']} to {win['p2_end']}",
                "is_georeferenced": demo_res["area_results"]["is_georeferenced"],
                "affected_area_ha": demo_res["area_results"]["affected_area_ha"],
                "affected_area_sqkm": demo_res["area_results"]["affected_area_sqkm"],
                "total_area_ha": demo_res["area_results"]["total_area_ha"],
                "crs": demo_res["area_results"]["crs"],
                "data_source": "Sentinel-2 MSI Level-2A (Pan-India Network)",
                "created_at": "Active Telemetry Session"
            }
            st.session_state["current_alert"] = demo_res["alert"]
        except Exception:
            pass


def render_sidebar():
    """Renders hover-expandable navigation sidebar showing compact symbols when collapsed and full cards on hover."""
    with st.sidebar:
        dark = is_dark_theme()
        brand_text = "#e5eef5" if dark else "#111111"
        accent_text = "#2cdab3" if dark else "#10b981"
        mode = st.session_state.get("mode", "DEMO")
        auth_user = st.session_state.get("auth_user")

        icon_user = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>'
        icon_clock = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>'
        icon_refresh = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>'
        icon_lock = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>'

        if auth_user:
            rail_items = (
                f'<div class="sb-collapsed-rail">'
                f'<div class="sb-rail-chip sb-rail-chip-teal" title="ForestGuard AI · {mode}"><span class="gl-logo-dot"></span></div>'
                f'<div class="sb-rail-chip" title="Operator: {auth_user.get("full_name", "Analyst")}">{icon_user}</div>'
                f'<div class="sb-rail-chip" title="Rolling Observation Window">{icon_clock}</div>'
                f'<div class="sb-rail-chip" title="Hover to Reload Reference Dataset">{icon_refresh}</div>'
                f'</div>'
            )
        else:
            rail_items = (
                f'<div class="sb-collapsed-rail">'
                f'<div class="sb-rail-chip sb-rail-chip-teal" title="ForestGuard AI · {mode}"><span class="gl-logo-dot"></span></div>'
                f'<div class="sb-rail-chip" title="Sign In Required">{icon_lock}</div>'
                f'</div>'
            )
        st.markdown(rail_items, unsafe_allow_html=True)

        st.markdown(
            f'<div class="sb-expanded-only" style="display:flex; align-items:center; gap:10px; padding:4px 0 12px 0;">'
            f'<span class="gl-logo-dot"></span>'
            f'<div style="font-family:\'Space Grotesk\',sans-serif; font-weight:600; font-size:17px; color:{brand_text}; letter-spacing:-0.02em; white-space:nowrap;">ForestGuard <span style="color:{accent_text};">AI</span></div>'
            f'</div>',
            unsafe_allow_html=True
        )

        if mode == "LIVE":
            st.markdown('<div class="sb-expanded-only"><span class="mode-badge-live">● Live GEE Telemetry</span></div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="sb-expanded-only"><span class="mode-badge-demo">● Offline Reference</span></div>', unsafe_allow_html=True)

        st.markdown("---")
        card_bg = "rgba(10, 15, 22, 0.82)" if dark else "#ffffff"
        card_border = "rgba(255, 255, 255, 0.08)" if dark else "#e5e7eb"
        sub_col = "#5c6877" if dark else "#4b5563"
        body_col = "#8b97a6" if dark else "#374151"

        if not auth_user:
            st.markdown(
                f'<div class="sb-expanded-only" style="background:{card_bg}; border:1px solid {card_border}; border-radius:12px; padding:12px 14px; font-size:12.5px;">'
                f'<div style="font-family:\'JetBrains Mono\',monospace; color:{accent_text}; font-weight:600; font-size:10px; text-transform:uppercase; letter-spacing:0.14em;">◇ Access Control</div>'
                f'<div style="color:{body_col}; margin-top:6px;"><b style="color:{brand_text};">Status:</b> Sign-in required to unlock dashboards & telemetry.</div>'
                f'</div>',
                unsafe_allow_html=True
            )
            st.markdown("---")
            st.caption("Sentinel-2 · Hansen GFC · WDPA · Random Forest")
            return

        win = get_realtime_comparison_windows()
        st.markdown(
            f'<div class="sb-expanded-only" style="background:{card_bg}; border:1px solid {card_border}; border-radius:12px; padding:12px 14px; font-size:12px;">'
            f'<div style="font-family:\'JetBrains Mono\',monospace; color:{sub_col}; font-weight:600; font-size:10px; text-transform:uppercase; letter-spacing:0.14em;">Signed In Operator</div>'
            f'<div style="font-family:\'Space Grotesk\',sans-serif; color:{brand_text}; margin-top:5px; font-weight:600; font-size:14px;">{auth_user.get("full_name", "Analyst")}</div>'
            f'<div style="font-family:\'JetBrains Mono\',monospace; color:{accent_text}; font-size:10.5px; font-weight:500; margin-top:2px;">{auth_user.get("role", "Forest Analyst")}</div>'
            f'</div>',
            unsafe_allow_html=True
        )

        st.markdown(
            f'<div class="sb-expanded-only" style="background:{card_bg}; border:1px solid {card_border}; border-radius:12px; padding:12px 14px; font-size:12px; margin-top:8px;">'
            f'<div style="font-family:\'JetBrains Mono\',monospace; color:{sub_col}; font-weight:600; font-size:10px; text-transform:uppercase; letter-spacing:0.14em;">Rolling Window</div>'
            f'<div style="color:{brand_text}; margin-top:6px; font-family:\'JetBrains Mono\',monospace; font-size:11px;"><b>Target:</b> {win["p2_start"]} &rarr; {win["p2_end"]}</div>'
            f'<div style="color:{body_col}; font-family:\'JetBrains Mono\',monospace; font-size:11px; margin-top:2px;"><b>Base:</b> {win["p1_start"]} &rarr; {win["p1_end"]}</div>'
            f'</div>',
            unsafe_allow_html=True
        )

        st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
        if st.button("Reload Reference Dataset", use_container_width=True):
            with st.spinner("Reloading reference pipeline..."):
                seed_demo_database()
                demo_res = run_demo_pipeline("melghat_geotiff_demo")
                st.session_state["current_analysis"] = demo_res["detection_results"]
                st.session_state["current_metadata"] = {
                    "analysis_id": "ANL-RT-INDIA-01",
                    "region_name": demo_res["dataset_info"]["region"],
                    "date_earlier": win["p1_start"],
                    "date_later": win["p2_end"],
                    "comparison_period": f"{win['p1_start']} to {win['p2_end']}",
                    "is_georeferenced": demo_res["area_results"]["is_georeferenced"],
                    "affected_area_ha": demo_res["area_results"]["affected_area_ha"],
                    "affected_area_sqkm": demo_res["area_results"]["affected_area_sqkm"],
                    "total_area_ha": demo_res["area_results"]["total_area_ha"],
                    "crs": demo_res["area_results"]["crs"],
                    "data_source": "Sentinel-2 MSI Level-2A",
                    "created_at": "Active Session"
                }
                st.session_state["current_alert"] = demo_res["alert"]
                st.success("Reference data reloaded!")
                st.rerun()

        st.markdown("---")
        st.caption("Sentinel-2 · Hansen GFC · WDPA · Random Forest")


def _render_auth_gate():
    """Renders centered Login & Register tabs across any unauthenticated page access."""
    _, col_mid, _ = st.columns([0.85, 2.3, 0.85])
    with col_mid:
        st.markdown(
            '<div class="gl-panel" style="padding:26px 28px 18px 28px; margin-bottom:14px;">'
            '<span class="forest-eyebrow">◇ AUTHORIZED FOREST INTELLIGENCE ACCESS</span>'
            '<h2 class="gl-page-title" style="font-size:32px; margin-bottom:8px;">Sign in to <span class="forest-accent">ForestGuard AI</span></h2>'
            '<p class="gl-page-sub" style="margin-bottom:0;">Authenticate or register an analyst profile to access Pan-India satellite patrol telemetry, change detection, and alert dispatch.</p>'
            '</div>',
            unsafe_allow_html=True
        )

        tab_login, tab_register = st.tabs(["Login", "Register"])

        with tab_login:
            with st.form("fg_login_form", clear_on_submit=False):
                login_email = st.text_input("Email Address", placeholder="analyst@forestguard.in")
                login_password = st.text_input("Password", type="password", placeholder="Enter your password")
                login_btn = st.form_submit_button("Sign In →", type="primary", use_container_width=True)

            if login_btn:
                ok, msg, user = authenticate_user(login_email, login_password)
                if ok and user:
                    st.session_state["auth_user"] = user
                    st.rerun()
                else:
                    st.error(msg)

            st.markdown("<div style='height:4px;'></div>", unsafe_allow_html=True)
            if st.button("Quick Demo Analyst Sign-In", use_container_width=True):
                ensure_default_demo_user()
                ok, msg, user = authenticate_user(DEMO_USER_EMAIL, DEMO_USER_PASSWORD)
                if ok and user:
                    st.session_state["auth_user"] = user
                    st.rerun()
                else:
                    st.error(msg)
            st.caption(f"Demo Credentials: `{DEMO_USER_EMAIL}` / `{DEMO_USER_PASSWORD}`")

        with tab_register:
            with st.form("fg_register_form", clear_on_submit=False):
                reg_name = st.text_input("Full Name", placeholder="e.g. Priya Deshmukh")
                reg_email = st.text_input("Email Address", placeholder="name@institute.edu")
                reg_role = st.selectbox(
                    "Operational Role",
                    ["Forest Analyst", "Field Ranger", "GIS Researcher", "Administrator"]
                )
                reg_pw = st.text_input("Password", type="password", placeholder="Minimum 6 characters")
                reg_pw_confirm = st.text_input("Confirm Password", type="password", placeholder="Re-enter password")
                reg_btn = st.form_submit_button("Create Account & Sign In →", type="primary", use_container_width=True)

            if reg_btn:
                if reg_pw != reg_pw_confirm:
                    st.error("Passwords do not match.")
                else:
                    ok, msg, user = register_user(
                        full_name=reg_name,
                        email=reg_email,
                        password=reg_pw,
                        role=reg_role,
                        preferred_theme=get_active_theme()
                    )
                    if ok and user:
                        st.session_state["auth_user"] = user
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)


def render_header(title: str, subtitle: str = "AI-Based Illegal Deforestation Detection, Risk Prediction & Prevention", is_landing: bool = False):
    """Renders top brand navbar with auth user status/logout and page gate."""
    dark = is_dark_theme()
    mode = st.session_state.get("mode", "DEMO")
    auth_user = st.session_state.get("auth_user")
    badge_html = (
        '<span class="mode-badge-live">● Live GEE Telemetry</span>'
        if mode == "LIVE"
        else '<span class="mode-badge-demo">● Offline Reference</span>'
    )

    if auth_user:
        col_brand, col_user, col_logout = st.columns([7.2, 2.3, 1.1], gap="small", vertical_alignment="center")
    else:
        col_brand, col_user = st.columns([8.2, 2.0], gap="small", vertical_alignment="center")
        col_logout = None

    accent_col = "#2cdab3" if dark else "#10b981"
    with col_brand:
        st.markdown(
            f'<div class="gl-brand">'
            f'<span class="gl-logo-dot"></span>'
            f'<span class="gl-brand-name">ForestGuard <span style="color:{accent_col};">AI</span></span>'
            f'<span class="gl-brand-sub">Pan-India Deforestation Intelligence</span>'
            f'{badge_html}'
            f'</div>',
            unsafe_allow_html=True
        )

    with col_user:
        if auth_user:
            pill_bg = "rgba(10, 15, 22, 0.82)" if dark else "#f3f4f6"
            pill_fg = "#e5eef5" if dark else "#111827"
            pill_border = "rgba(44, 218, 179, 0.28)" if dark else "#e5e7eb"
            st.markdown(
                f'<div style="display:flex; justify-content:flex-end; align-items:center; height:36px; white-space:nowrap;">'
                f'<span style="display:inline-flex; align-items:center; height:36px; box-sizing:border-box; gap:6px; background:{pill_bg}; color:{pill_fg}; '
                f'border:1px solid {pill_border}; padding:0 14px; border-radius:8px; font-family:\'JetBrains Mono\',monospace; font-size:11px; font-weight:500; white-space:nowrap;">'
                f'{auth_user.get("full_name", "Analyst")}'
                f'</span></div>',
                unsafe_allow_html=True
            )
        else:
            st.markdown('<div style="display:flex; justify-content:flex-end; align-items:center; height:36px; white-space:nowrap;"><span class="mode-badge-demo">Sign In Required</span></div>', unsafe_allow_html=True)

    if col_logout is not None:
        with col_logout:
            if st.button("Logout", key="top_logout_btn", width="stretch"):
                st.session_state["auth_user"] = None
                st.rerun()

    border_col = "rgba(255, 255, 255, 0.07)" if dark else "#e5e7eb"
    st.markdown(f'<hr style="margin:6px 0 18px 0; border:none; border-top:1px solid {border_col};">', unsafe_allow_html=True)

    if not auth_user:
        _render_auth_gate()
        st.stop()

    if not is_landing:
        st.markdown(
            f'<div style="margin-bottom: 18px;">'
            f'<span class="forest-eyebrow">◇ FORESTGUARD AI · OPERATIONAL MODULE</span>'
            f'<h1 class="gl-page-title">{title}</h1>'
            f'<p class="gl-page-sub">{subtitle}</p>'
            f'</div>',
            unsafe_allow_html=True
        )
