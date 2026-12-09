import sys
from pathlib import Path

# Ensure project root is in sys.path for relative imports
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st
import streamlit.components.v1 as components

from app.config.settings import app_config
from app.services.gemini_service import TutorClient
from app.utils.response_parser import OutputFormatter

# Page Configuration
st.set_page_config(
    page_title="Aarav the Teddy",
    page_icon="🧸",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Custom Styling & Glassmorphism Theme
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Nunito:wght@400;600;700;800&display=swap');

    html, body, [class*="css"] {
        font-family: 'Nunito', sans-serif;
    }
    
    .stApp {
        background: radial-gradient(circle at 50% 30%, #fdeedd, #f9d9c0);
        color: #3b3350;
    }

    /* Remove Streamlit default padding to use full page */
    .block-container {
        padding-top: 0 !important;
        padding-left: 1rem !important;
        padding-right: 1rem !important;
        max-width: 100% !important;
    }

    iframe {
        width: 100% !important;
    }

    @media (prefers-color-scheme: dark) {
        .stApp {
            background: radial-gradient(circle at 50% 30%, #2a2438, #1c1828);
            color: #f3eaff;
        }
    }

    .main-header {
        font-size: 2.2rem;
        font-weight: 800;
        text-align: center;
        margin-bottom: 0.1rem;
        background: linear-gradient(135deg, #c0764a, #e68a5c);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    .sub-header {
        font-size: 1.0rem;
        text-align: center;
        opacity: 0.85;
        margin-bottom: 1.0rem;
        font-weight: 600;
    }

    .bobo-container {
        display: flex;
        justify-content: center;
        align-items: center;
        margin-bottom: 0.5rem;
    }

    .card-container {
        background: rgba(255, 255, 255, 0.25);
        border: 1px solid rgba(255, 255, 255, 0.4);
        border-radius: 16px;
        padding: 1.2rem;
        margin-top: 0.8rem;
        margin-bottom: 0.8rem;
        backdrop-filter: blur(10px);
        box-shadow: 0 4px 15px rgba(0,0,0,0.05);
    }
    .card-title {
        font-weight: 700;
        font-size: 1.15rem;
        margin-bottom: 0.5rem;
    }
    .card-point {
        font-size: 0.98rem;
        padding: 0.2rem 0;
    }
    .tutor-answer {
        font-size: 1.05rem;
        line-height: 1.5;
        background: rgba(255, 255, 255, 0.35);
        border-left: 5px solid #c0764a;
        padding: 1rem 1.2rem;
        border-radius: 0 12px 12px 0;
        margin: 0.5rem 0;
        backdrop-filter: blur(8px);
        box-shadow: 0 2px 10px rgba(0,0,0,0.03);
    }
    </style>
    """,
    unsafe_allow_html=True
)


def display_teddy_canvas(initial_mood: str = ""):
    """Embed the interactive Three.js 3D teddy bear canvas in Streamlit."""
    canvas_markup = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
    * {{ margin:0; padding:0; box-sizing:border-box; }}
    body {{ background: transparent; overflow:hidden; width:100%; height:100%; font-family:'Nunito', sans-serif; position:relative; }}
    canvas {{ display:block; width:100%; height:520px; touch-action:none; cursor:grab; }}
    canvas:active {{ cursor:grabbing; }}

    .name-badge {{
        position: absolute;
        bottom: 12px;
        left: 50%;
        transform: translateX(-50%);
        background: rgba(255, 255, 255, 0.92);
        color: #5c3218;
        font-family: 'Nunito', sans-serif;
        font-weight: 800;
        font-size: 1.15rem;
        padding: 6px 22px;
        border-radius: 25px;
        box-shadow: 0 4px 15px rgba(0, 0, 0, 0.12);
        border: 2px solid #e8a87c;
        display: flex;
        align-items: center;
        gap: 8px;
        letter-spacing: 0.5px;
        user-select: none;
        pointer-events: none;
        z-index: 10;
    }}

    .bubble {{
        position: absolute;
        top: 18px;
        left: 50%;
        transform: translateX(-50%);
        background: #ffffff;
        color: #3b3350;
        font-family: 'Nunito', sans-serif;
        font-weight: 700;
        font-size: 1.05rem;
        padding: 8px 22px;
        border-radius: 18px;
        box-shadow: 0 6px 20px rgba(0, 0, 0, 0.12);
        border: 2px solid #f6d1b8;
        opacity: 0;
        transition: opacity 0.3s ease, transform 0.3s ease;
        pointer-events: none;
        z-index: 20;
        white-space: nowrap;
    }}
    .bubble::after {{
        content: '';
        position: absolute;
        bottom: -8px;
        left: 50%;
        transform: translateX(-50%);
        border-width: 8px 8px 0;
        border-style: solid;
        border-color: #ffffff transparent;
        display: block;
        width: 0;
    }}
    </style>
    </head>
    <body>
    <div id="bubble" class="bubble">Hi hi! I'm Aarav! 🧸</div>
    <div class="name-badge">🧸 Aarav the Teddy</div>
    <canvas id="c"></canvas>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
    <script>
    const cv = document.getElementById('c');
    const R = new THREE.WebGLRenderer({{canvas:cv, antialias:true, alpha:true}});
    R.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    const S = new THREE.Scene();
    const cam = new THREE.PerspectiveCamera(40, cv.clientWidth / cv.clientHeight, 0.1, 50);
    cam.position.set(0, 0.9, 4.8);
    cam.lookAt(0, 0.4, 0);

    S.add(new THREE.HemisphereLight(0xffffff, 0xffd9c0, 0.95));
    const sun = new THREE.DirectionalLight(0xffffff, 0.8);
    sun.position.set(3, 6, 5);
    S.add(sun);

    const M = (c, r = 0.6) => new THREE.MeshStandardMaterial({{color: c, roughness: r}});
    const SP = new THREE.SphereGeometry(1, 32, 24);
    function mesh(mat, sc, pos, parent) {{
        const m = new THREE.Mesh(SP, mat);
        m.scale.set(...sc);
        if (pos) m.position.set(...pos);
        if (parent) parent.add(m);
        return m;
    }}

    const mFur = M(0xb9774a, 0.8), mCream = M(0xf6e3c8, 0.7), mDark = M(0x2b1a1a, 0.3), mPink = M(0xf59aa8, 0.5), mRed = M(0xe64a4a, 0.4);
    const root = new THREE.Group(); S.add(root);
    const bot = new THREE.Group(); root.add(bot);

    const sh = new THREE.Mesh(new THREE.CircleGeometry(1.1, 32), new THREE.MeshBasicMaterial({{color: 0, transparent: true, opacity: 0.15}}));
    sh.rotation.x = -Math.PI / 2; sh.position.y = -0.58; root.add(sh);

    // Body & Bow Tie & Name Medal
    mesh(mFur, [0.75, 0.7, 0.65], [0, -0.1, 0], bot);
    mesh(mCream, [0.5, 0.5, 0.3], [0, -0.1, 0.42], bot);
    mesh(mRed, [0.2, 0.13, 0.1], [-0.2, 0.5, 0.5], bot);
    mesh(mRed, [0.2, 0.13, 0.1], [0.2, 0.5, 0.5], bot);
    mesh(mRed, [0.09, 0.09, 0.09], [0, 0.5, 0.55], bot);
    const mGold = new THREE.MeshStandardMaterial({{color: 0xffd700, roughness: 0.3, metalness: 0.8}});
    mesh(mGold, [0.12, 0.12, 0.04], [0, 0.36, 0.58], bot);

    // Floating 3D Name Tag over Head
    const can = document.createElement('canvas');
    can.width = 512; can.height = 128;
    const ctx = can.getContext('2d');
    ctx.fillStyle = 'rgba(255, 255, 255, 0.92)';
    if (ctx.roundRect) {{
        ctx.beginPath();
        ctx.roundRect(24, 20, 464, 88, 44);
        ctx.fill();
        ctx.lineWidth = 6;
        ctx.strokeStyle = '#c0764a';
        ctx.stroke();
    }} else {{
        ctx.fillRect(24, 20, 464, 88);
    }}
    ctx.font = 'bold 44px sans-serif';
    ctx.fillStyle = '#4a2810';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('🧸 Aarav the Teddy', 256, 64);
    const tex = new THREE.CanvasTexture(can);
    const spMat = new THREE.SpriteMaterial({{map: tex, transparent: true}});
    const spr = new THREE.Sprite(spMat);
    spr.scale.set(1.4, 0.35, 1);
    spr.position.set(0, 2.38, 0);
    bot.add(spr);

    // Feet
    [-1, 1].forEach(s => {{
        mesh(mFur, [0.3, 0.2, 0.4], [s * 0.35, -0.7, 0.2], bot);
        mesh(mCream, [0.18, 0.12, 0.1], [s * 0.35, -0.68, 0.55], bot);
    }});
    mesh(mFur, [0.18, 0.18, 0.18], [0, -0.35, -0.62], bot);

    // Arms
    function arm(s) {{
        const g = new THREE.Group();
        g.position.set(s * 0.7, 0.2, 0.1);
        bot.add(g);
        mesh(mFur, [0.2, 0.4, 0.2], [0, -0.25, 0], g);
        mesh(mFur, [0.23, 0.23, 0.23], [0, -0.6, 0], g);
        mesh(mCream, [0.1, 0.08, 0.04], [0, -0.6, 0.2], g);
        return g;
    }}
    const armL = arm(-1), armR = arm(1);

    // Head
    const head = new THREE.Group(); head.position.set(0, 1.15, 0); bot.add(head);
    mesh(mFur, [1.1, 1, 1], null, head);
    [-1, 1].forEach(s => {{
        mesh(mFur, [0.36, 0.36, 0.25], [s * 0.78, 0.82, -0.05], head);
        mesh(mPink, [0.2, 0.2, 0.1], [s * 0.78, 0.82, 0.12], head);
    }});
    mesh(mCream, [0.42, 0.32, 0.3], [0, -0.2, 0.85], head);
    const eyes = [-1, 1].map(s => {{
        const g = new THREE.Group(); g.position.set(s * 0.4, 0.18, 0.93); head.add(g);
        mesh(mDark, [0.09, 0.115, 0.06], null, g);
        mesh(M(0xffffff, 0.1), [0.03, 0.03, 0.02], [0.03, 0.04, 0.05], g);
        return g;
    }});
    [-1, 1].forEach(s => mesh(new THREE.MeshStandardMaterial({{color: 0xff9a9a, transparent: true, opacity: 0.5}}), [0.17, 0.1, 0.04], [s * 0.64, -0.12, 0.8], head));
    mesh(mDark, [0.12, 0.085, 0.07], [0, -0.03, 1.12], head);
    const ph = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.1, 8), mDark);
    ph.position.set(0, -0.14, 1.14); head.add(ph);

    const smile = new THREE.Group(); head.add(smile);
    [-1, 1].forEach(s => {{
        const a = new THREE.Mesh(new THREE.TorusGeometry(0.08, 0.014, 8, 16, Math.PI), mDark);
        a.position.set(s * 0.08, -0.19, 1.15); a.rotation.z = Math.PI; smile.add(a);
    }});
    const mouth = mesh(M(0x5a1a1a, 0.4), [0.17, 0.03, 0.05], [0, -0.29, 1.13], head);
    mesh(M(0xff7a8a, 0.5), [0.55, 0.5, 0.6], [0, -0.45, 0.2], mouth);

    // State & Animation
    let act = '{initial_mood}' || 'idle', at = 0, yaw = 0, drag = false, moved = 0, blink = 0, nextBlink = 2, say = null;
    const bub = document.getElementById('bubble');

    function speak(t, ms = 2200) {{
        bub.textContent = t; bub.style.opacity = 1;
        clearTimeout(say); say = setTimeout(() => bub.style.opacity = 0, ms);
    }}

    function go(a) {{
        act = a; at = 0;
        const phrases = {{
            wave: "Hi hi! I'm Aarav! 🧸",
            thinking: "Hmm... let me search for that! 🧠",
            happy: "Yay! Here is your answer! 🧸",
            eat: "Cookie time! Nom nom… 🍪",
            dance: "Wiggle wiggle! ♪",
            spin: "Wheee! 🌀"
        }};
        if (phrases[a]) speak(phrases[a]);
    }}

    cv.addEventListener('pointerdown', e => {{ drag = true; moved = 0; cv.setPointerCapture(e.pointerId); }});
    let cx = null, cy = 0; const hp = new THREE.Vector3();
    const sp = (o, t, k, d, dt) => {{ o.v += (t - o.p) * k * dt; o.v *= Math.exp(-d * dt); o.p += o.v * dt; }};
    const hY={{p:0,v:0}}, hP={{p:0,v:0}}, eX={{p:0,v:0}}, eY={{p:0,v:0}}, bY={{p:0,v:0}};

    window.addEventListener('pointermove', e => {{ cx = e.clientX; cy = e.clientY; }});
    cv.addEventListener('pointermove', e => {{ if (drag && e.buttons) {{ yaw += e.movementX * 0.01; moved += Math.abs(e.movementX) + Math.abs(e.movementY); }} }});
    cv.addEventListener('pointerup', e => {{
        drag = false;
        if (moved < 6) {{
            const r = new THREE.Raycaster();
            r.setFromCamera(new THREE.Vector2((e.clientX / cv.clientWidth) * 2 - 1, -(e.clientY / cv.clientHeight) * 2 + 1), cam);
            if (r.intersectObject(bot, true).length) go('happy');
        }}
    }});

    function resize() {{
        const w = cv.clientWidth, h = cv.clientHeight;
        R.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix();
    }}
    window.addEventListener('resize', resize); resize();

    const clock = new THREE.Clock(), L = (a, b, k = 0.2) => a + (b - a) * k;

    function tick() {{
        requestAnimationFrame(tick);
        const dt = Math.min(clock.getDelta(), 0.05), t = clock.elapsedTime; at += dt;
        let bounce = Math.sin(t * 2) * 0.04, rz = 0, ry = 0, aL = [0, 0, -0.2], aR = [0, 0, 0.2], mo = 0.03, eyeS = 1, tilt = 0;

        if (act === 'wave') {{
            aR = [0, 0, 2.8 + Math.sin(at * 12) * 0.35]; tilt = 0.1; mo = 0.12; if (at > 2.6) act = 'idle';
        }} else if (act === 'thinking') {{
            tilt = Math.sin(at * 4) * 0.15; hP.p = 0.2; aR = [-1.2, 0, 0.4]; mo = 0.05; if (at > 3.0) act = 'idle';
        }} else if (act === 'dance') {{
            bounce = Math.abs(Math.sin(at * 7)) * 0.3; rz = Math.sin(at * 7) * 0.18;
            aL = [0, 0, -1.6 + Math.sin(at * 7) * 0.6]; aR = [0, 0, 1.6 - Math.sin(at * 7) * 0.6];
            tilt = Math.sin(at * 7) * 0.25; mo = 0.15; if (at > 4) act = 'idle';
        }} else if (act === 'happy') {{
            bounce = Math.abs(Math.sin(at * 9)) * 0.3 * Math.max(0, 1 - at / 1.2);
            eyeS = 0.3; mo = 0.15; aL = [0, 0, -1.3]; aR = [0, 0, 1.3]; if (at > 2.0) act = 'idle';
        }}

        head.getWorldPosition(hp); hp.project(cam);
        let tx = 0, ty = 0;
        if (cx !== null) {{
            const sx = (hp.x + 1) / 2 * window.innerWidth, sy = (1 - hp.y) / 2 * window.innerHeight;
            tx = Math.max(-1, Math.min(1, (cx - sx) / (window.innerWidth * 0.3)));
            ty = Math.max(-1, Math.min(1, (sy - cy) / (window.innerHeight * 0.3)));
        }}
        sp(hY, tx * 0.8, 60, 9, dt); sp(hP, ty * 0.5, 60, 9, dt);
        sp(eX, tx, 150, 17, dt); sp(eY, ty, 150, 17, dt); sp(bY, tx * 0.22, 30, 8, dt);

        nextBlink -= dt; if (nextBlink < 0) {{ blink = 0.14; nextBlink = 2 + Math.random() * 3; }}
        blink = Math.max(0, blink - dt);
        const ey = Math.min(eyeS, blink > 0 ? 0.1 : 1);

        eyes.forEach(e => {{
            e.scale.y = L(e.scale.y, ey, 0.4);
            e.position.x = (e.position.x < 0 ? -0.4 : 0.4) + eX.p * 0.07;
            e.position.y = 0.18 + eY.p * 0.06;
        }});

        [[armL, aL], [armR, aR]].forEach(([g, v]) => {{
            g.rotation.x = L(g.rotation.x, v[0]); g.rotation.y = L(g.rotation.y, v[1]); g.rotation.z = L(g.rotation.z, v[2]);
        }});

        bot.position.y = L(bot.position.y, bounce, 0.4); bot.rotation.z = L(bot.rotation.z, rz, 0.2);
        bot.rotation.y = bY.p;
        head.rotation.y = hY.p; head.rotation.x = -hP.p; head.rotation.z = L(head.rotation.z, tilt - hY.p * 0.1, 0.2);
        mouth.scale.y = L(mouth.scale.y, mo, 0.4); smile.visible = mouth.scale.y < 0.07; mouth.visible = mouth.scale.y >= 0.07;
        sh.scale.setScalar(1 - bot.position.y * 0.4); root.rotation.y = yaw;

        R.render(S, cam);
    }}

    tick();
    if (!'{initial_mood}') setTimeout(() => go('wave'), 600);
    else go('{initial_mood}');
    </script>
    </body>
    </html>
    """
    components.html(canvas_markup, height=540)


def display_structured_card(card_data: dict):
    """Render a structured JSON payload as a styled HTML card."""
    kind = card_data.get("type", "generic")
    heading = card_data.get("title", "Key Insights")

    st.markdown(f'<div class="card-container"><div class="card-title">💡 {heading}</div>', unsafe_allow_html=True)

    if kind == "comparison" or "points" in card_data:
        for point in card_data.get("points", []):
            st.markdown(f'<div class="card-point">• {point}</div>', unsafe_allow_html=True)

    elif kind == "steps" or "items" in card_data:
        for step_item in card_data.get("items", []):
            st.markdown(f'<div class="card-point">{step_item}</div>', unsafe_allow_html=True)

    elif kind == "code_fix":
        if "issue" in card_data:
            st.markdown(f'**Issue:** `{card_data["issue"]}`')
        if "solution" in card_data:
            st.markdown(f'**Fix:** `{card_data["solution"]}`')
    else:
        for key, val in card_data.items():
            if key not in ["type", "title"]:
                st.markdown(f"**{key.capitalize()}:** {val}")

    st.markdown('</div>', unsafe_allow_html=True)


def setup_state():
    """Initialize Streamlit session state keys."""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "teddy_mood" not in st.session_state:
        st.session_state.teddy_mood = "wave"


def run_app():
    setup_state()

    st.markdown('<div class="main-header">🧸 Aarav the Teddy</div>', unsafe_allow_html=True)

    # Render the 3D teddy bear widget
    display_teddy_canvas(st.session_state.teddy_mood)

    # Sidebar controls
    with st.sidebar:
        st.header("⚙️ Controls")
        if st.button("🗑️ Clear Conversation", use_container_width=True):
            st.session_state.messages = []
            st.session_state.teddy_mood = "wave"
            st.rerun()

        st.markdown("---")
        st.caption(f"Model: `{app_config.DEFAULT_MODEL}`")
        st.caption("Drag Aarav to rotate · Tap Aarav for a reaction!")

    # Verify API configuration
    config_ok, config_err = app_config.check_environment()

    # Render conversation history
    for entry in st.session_state.messages:
        speaker = entry["role"]
        body = entry["content"]
        fmt = entry.get("type", "text")

        with st.chat_message(speaker):
            if fmt == "json" and isinstance(body, dict):
                display_structured_card(body)
            else:
                if speaker == "model":
                    st.markdown(f'<div class="tutor-answer">{body}</div>', unsafe_allow_html=True)
                else:
                    st.write(body)

    # Chat input box
    user_prompt = st.chat_input("Ask Aarav a question (e.g., 'What is recursion?')...")

    if user_prompt:
        if not user_prompt.strip():
            st.warning("Please enter a non-empty question.")
            return

        if not config_ok:
            st.error(f"Configuration Error: {config_err}")
            return

        # Append user message and switch avatar to thinking state
        st.session_state.messages.append({"role": "user", "text": user_prompt, "content": user_prompt, "type": "text"})
        st.session_state.teddy_mood = "thinking"
        st.rerun()

    # Generate model reply when the latest message is from the user
    if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
        latest_question = st.session_state.messages[-1]["text"]

        with st.chat_message("model"):
            with st.spinner("Aarav is thinking..."):
                try:
                    tutor = TutorClient()
                    prior_turns = [
                        {"role": m["role"], "text": m["text"]}
                        for m in st.session_state.messages[:-1]
                    ]
                    raw_reply = tutor.ask_model(question=latest_question, chat_history=prior_turns)
                    fmt, parsed_payload = OutputFormatter.format_reply(raw_reply)

                    st.session_state.teddy_mood = "happy"

                    if fmt == "json" and parsed_payload:
                        display_structured_card(parsed_payload)
                        st.session_state.messages.append({
                            "role": "model",
                            "text": str(raw_reply),
                            "content": parsed_payload,
                            "type": "json"
                        })
                    else:
                        reply_text = parsed_payload.get("content", raw_reply) if parsed_payload else raw_reply
                        st.markdown(f'<div class="tutor-answer">{reply_text}</div>', unsafe_allow_html=True)
                        st.session_state.messages.append({
                            "role": "model",
                            "text": reply_text,
                            "content": reply_text,
                            "type": "text"
                        })
                    st.rerun()

                except Exception as exc:
                    st.session_state.teddy_mood = "wave"
                    st.error(f"⚠️ {str(exc)}")


if __name__ == "__main__":
    run_app()
