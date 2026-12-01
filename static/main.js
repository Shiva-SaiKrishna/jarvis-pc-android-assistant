// ==========================================
// J.A.R.V.I.S. FRONTEND ENGINE
// ==========================================

document.addEventListener("DOMContentLoaded", () => {
    console.log("[JARVIS] main.js v2.1 loaded — speech fix active");
    // UI Elements
    const initOverlay = document.getElementById("init-overlay");
    const btnInitialize = document.getElementById("btn-initialize");
    const hudContainer = document.querySelector(".hud-container");
    const liveTime = document.getElementById("live-time");
    
    // Stats Elements
    const cpuGauge = document.getElementById("cpu-gauge");
    const cpuVal = document.getElementById("cpu-val");
    const ramGauge = document.getElementById("ram-gauge");
    const ramVal = document.getElementById("ram-val");
    const ramUsed = document.getElementById("ram-used");
    const ramTotal = document.getElementById("ram-total");
    const diskBar = document.getElementById("disk-bar");
    const diskVal = document.getElementById("disk-val");
    const diskFree = document.getElementById("disk-free");
    const diskTotal = document.getElementById("disk-total");
    const osVal = document.getElementById("os-val");
    const uptimeVal = document.getElementById("uptime-val");
    const batteryVal = document.getElementById("battery-val");

    // Interactive Elements
    const reactorCore = document.getElementById("reactor-core");
    const voiceIndicator = document.getElementById("voice-indicator");
    const voiceStatusText = document.getElementById("voice-status-text");
    const transcriptPreview = document.getElementById("transcript-preview");
    const chatHistory = document.getElementById("chat-history");
    const commandForm = document.getElementById("command-form");
    const cmdInput = document.getElementById("cmd-input");
    const btnInputCancel = document.getElementById("btn-input-cancel");
    const shortcutButtons = document.querySelectorAll(".btn-shortcut");
    let waveBars = [];

    // Audio & State
    let statsInterval = null;
    let isListening = false;
    let isWakeWordTriggered = false;
    let isSpeechRecognitionActive = false;
    let isJarvisSpeaking = false;
    let isReasoning = false;
    let shouldBeListening = false;
    let recognition = null;
    let voicesList = [];
    
    // Generate a unique client ID for this session to track notifications independently
    const clientId = 'client_' + Math.random().toString(36).substring(2, 11) + '_' + Date.now();
    
    // WebGL Visuals State
    let renderer, scene, camera, particleSystem, geometry, sceneGroup;
    let ring1, ring2;

    // Pre-cache speech synthesis voices
    if (window.speechSynthesis) {
        voicesList = window.speechSynthesis.getVoices();
        window.speechSynthesis.onvoiceschanged = () => {
            voicesList = window.speechSynthesis.getVoices();
        };
    }

    // --- Clock Initialization ---
    function updateClock() {
        const now = new Date();
        liveTime.textContent = now.toTimeString().split(' ')[0];
    }
    setInterval(updateClock, 1000);
    updateClock();

    // --- 3D Hologram Reactor Core & Background Grid (Three.js) ---
    const reactorContainer = document.getElementById("reactor-3d-container");
    const bgContainer = document.getElementById("bg-3d-container");
    
    let mouseX = 0, mouseY = 0;
    const particleCount = 1000;
    
    // Audio Reactivity State
    let audioCtx = null;
    let analyser = null;
    let dataArray = null;
    let micStream = null;
    
    function initAudioReactivity() {
        if (audioCtx) return;
        
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            console.warn("[JARVIS 3D] navigator.mediaDevices or getUserMedia is undefined. Audio reactivity disabled.");
            return;
        }
        
        navigator.mediaDevices.getUserMedia({ audio: true })
            .then(stream => {
                micStream = stream;
                const AudioContextClass = window.AudioContext || window.webkitAudioContext;
                if (!AudioContextClass) {
                    console.warn("[JARVIS 3D] AudioContext is not supported. Audio reactivity disabled.");
                    return;
                }
                audioCtx = new AudioContextClass();
                analyser = audioCtx.createAnalyser();
                analyser.fftSize = 256;
                const source = audioCtx.createMediaStreamSource(stream);
                source.connect(analyser);
                
                const bufferLength = analyser.frequencyBinCount;
                dataArray = new Uint8Array(bufferLength);
                console.log("[JARVIS 3D] Mic visualizer source configured.");
            })
            .catch(err => {
                console.warn("[JARVIS 3D] Mic access denied. Visualizer running in standby mode:", err);
            });
    }

    function createParticleTexture(colorStr = 'rgba(0,240,255,1)') {
        const canvas = document.createElement('canvas');
        canvas.width = 16;
        canvas.height = 16;
        const ctx = canvas.getContext('2d');
        const grad = ctx.createRadialGradient(8, 8, 0, 8, 8, 8);
        grad.addColorStop(0, 'rgba(255,255,255,1)');
        grad.addColorStop(0.25, colorStr);
        grad.addColorStop(0.6, colorStr.replace('1)', '0.2)'));
        grad.addColorStop(1, 'rgba(0,0,0,0)');
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, 16, 16);
        return new THREE.CanvasTexture(canvas);
    }
    
    function init3DReactor() {
        if (!window.THREE || !reactorContainer) return;
        
        try {
            // ==========================================
            // 1. REACTOR CORE 3D SCENE
            // ==========================================
        scene = new THREE.Scene();
        camera = new THREE.PerspectiveCamera(60, 1, 0.1, 1000);
        camera.position.z = 4.5;
        
        renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        renderer.setSize(240, 240);
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        reactorContainer.appendChild(renderer.domElement);
        
        sceneGroup = new THREE.Group();
        scene.add(sceneGroup);
        
        geometry = new THREE.BufferGeometry();
        const positions = new Float32Array(particleCount * 3);
        const colors = new Float32Array(particleCount * 3);
        
        for (let i = 0; i < particleCount; i++) {
            const u = Math.random();
            const v = Math.random();
            const theta = u * 2.0 * Math.PI;
            const phi = Math.acos(2.0 * v - 1.0);
            const r = 1.35 + Math.random() * 0.15;
            
            positions[i * 3] = r * Math.sin(phi) * Math.cos(theta);
            positions[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
            positions[i * 3 + 2] = r * Math.cos(phi);
            
            colors[i * 3] = 0.0;
            colors[i * 3 + 1] = 0.5;
            colors[i * 3 + 2] = 1.0;
        }
        
        geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
        geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
        geometry.userData = {
            originalPositions: Float32Array.from(positions)
        };
        
        const texture = createParticleTexture('rgba(0,240,255,1)');
        const pointsMaterial = new THREE.PointsMaterial({
            size: 0.14,
            map: texture,
            transparent: true,
            blending: THREE.AdditiveBlending,
            depthWrite: false,
            vertexColors: true
        });
        
        particleSystem = new THREE.Points(geometry, pointsMaterial);
        sceneGroup.add(particleSystem);
        
        // Concentric Rings
        const ringGeom1 = new THREE.BufferGeometry();
        const ringPos1 = [];
        for (let theta = 0; theta <= Math.PI * 2 + 0.1; theta += 0.05) {
            ringPos1.push(1.8 * Math.cos(theta), 1.8 * Math.sin(theta), 0);
        }
        ringGeom1.setAttribute('position', new THREE.Float32BufferAttribute(ringPos1, 3));
        const ringMat1 = new THREE.LineBasicMaterial({ color: 0x00f0ff, transparent: true, opacity: 0.5 });
        ring1 = new THREE.LineLoop(ringGeom1, ringMat1);
        ring1.rotation.x = Math.PI / 2.5;
        sceneGroup.add(ring1);
        
        const ringGeom2 = new THREE.BufferGeometry();
        const ringPos2 = [];
        for (let theta = 0; theta <= Math.PI * 2 + 0.1; theta += 0.05) {
            ringPos2.push(1.95 * Math.cos(theta), 0, 1.95 * Math.sin(theta));
        }
        ringGeom2.setAttribute('position', new THREE.Float32BufferAttribute(ringPos2, 3));
        const ringMat2 = new THREE.LineBasicMaterial({ color: 0xff6c00, transparent: true, opacity: 0.4 });
        ring2 = new THREE.LineLoop(ringGeom2, ringMat2);
        ring2.rotation.z = Math.PI / 6;
        sceneGroup.add(ring2);
        
        // Parallax Core Tracking
        document.addEventListener('mousemove', (e) => {
            const rect = reactorContainer.getBoundingClientRect();
            mouseX = (e.clientX - (rect.left + rect.width / 2)) / (window.innerWidth / 2);
            mouseY = (e.clientY - (rect.top + rect.height / 2)) / (window.innerHeight / 2);
        });
        
        // ==========================================
        // 2. 3D WAITING CYBER-GRID BACKGROUND SCENE
        // ==========================================
        let bgScene, bgCamera, bgRenderer, bgGridPoints, bgGridGeom;
        const bgGridWidth = 60;
        const bgGridDepth = 60;
        const bgCount = bgGridWidth * bgGridDepth;
        
        if (bgContainer) {
            bgScene = new THREE.Scene();
            bgCamera = new THREE.PerspectiveCamera(60, window.innerWidth / window.innerHeight, 0.1, 1000);
            bgCamera.position.set(0, 5, 12);
            bgCamera.lookAt(0, 0, 0);
            
            bgRenderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
            bgRenderer.setSize(window.innerWidth, window.innerHeight);
            bgRenderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
            bgContainer.appendChild(bgRenderer.domElement);
            
            bgGridGeom = new THREE.BufferGeometry();
            const bgPos = new Float32Array(bgCount * 3);
            
            let idx = 0;
            for (let x = 0; x < bgGridWidth; x++) {
                for (let z = 0; z < bgGridDepth; z++) {
                    const posX = (x - bgGridWidth / 2) * 0.8;
                    const posZ = (z - bgGridDepth / 2) * 0.8;
                    
                    bgPos[idx * 3] = posX;
                    bgPos[idx * 3 + 1] = -2.5; // base floor height
                    bgPos[idx * 3 + 2] = posZ;
                    idx++;
                }
            }
            
            bgGridGeom.setAttribute('position', new THREE.BufferAttribute(bgPos, 3));
            
            const bgMat = new THREE.PointsMaterial({
                size: 0.04,
                color: 0x00f0ff,
                transparent: true,
                opacity: 0.18,
                map: createParticleTexture('rgba(0,240,255,0.4)'),
                blending: THREE.AdditiveBlending,
                depthWrite: false
            });
            
            bgGridPoints = new THREE.Points(bgGridGeom, bgMat);
            bgScene.add(bgGridPoints);
            
            window.addEventListener('resize', () => {
                bgCamera.aspect = window.innerWidth / window.innerHeight;
                bgCamera.updateProjectionMatrix();
                bgRenderer.setSize(window.innerWidth, window.innerHeight);
            });
        }
        
        // ==========================================
        // 3. ANIMATION RENDERING LOOP
        // ==========================================
        const clock = new THREE.Clock();
        function animate3D() {
            requestAnimationFrame(animate3D);
            const time = clock.getElapsedTime();
            
            // A. Core Animations
            sceneGroup.rotation.y += (mouseX * 0.7 - sceneGroup.rotation.y) * 0.05;
            sceneGroup.rotation.x += (mouseY * 0.7 - sceneGroup.rotation.x) * 0.05;
            
            particleSystem.rotation.y += 0.003;
            ring1.rotation.z += 0.006;
            ring2.rotation.y += 0.004;
            
            // Extract Microphone average volume
            let volume = 0;
            if (analyser && dataArray && isListening) {
                analyser.getByteFrequencyData(dataArray);
                let sum = 0;
                for (let i = 0; i < dataArray.length; i++) {
                    sum += dataArray[i];
                }
                volume = sum / dataArray.length;
            }
            
            let scaleVal = 1.0;
            let speedFactor = 1.0;
            
            if (isReasoning) {
                scaleVal = 1.15 + Math.sin(time * 15) * 0.08;
                speedFactor = 2.2;
                pointsMaterial.color.setHex(0x9900ff); // Purple
                ring1.material.color.setHex(0x9900ff);
                ring2.material.color.setHex(0xff00ff);
            } else if (isJarvisSpeaking) {
                scaleVal = 1.05 + Math.sin(time * 24) * 0.12;
                speedFactor = 2.8;
                pointsMaterial.color.setHex(0x00f0ff);
                ring1.material.color.setHex(0x00f0ff);
                ring2.material.color.setHex(0x00f0ff);
            } else if (isListening) {
                scaleVal = 1.1 + (volume / 255) * 0.25;
                speedFactor = 1.8 + (volume / 255) * 2;
                pointsMaterial.color.setHex(0xff6c00);
                ring1.material.color.setHex(0xff6c00);
                ring2.material.color.setHex(0xff6c00);
            } else {
                scaleVal = 1.0 + Math.sin(time * 2) * 0.04;
                speedFactor = 0.4;
                pointsMaterial.color.setHex(0x00aaff);
                ring1.material.color.setHex(0x00f0ff);
                ring2.material.color.setHex(0xff6c00);
            }
            
            particleSystem.scale.set(scaleVal, scaleVal, scaleVal);
            
            const pos = geometry.attributes.position.array;
            const orig = geometry.userData.originalPositions;
            for (let i = 0; i < particleCount; i++) {
                const ix = i * 3;
                const ox = orig[ix];
                const oy = orig[ix+1];
                const oz = orig[ix+2];
                const r = Math.sqrt(ox*ox + oy*oy + oz*oz);
                const nx = ox / r;
                const ny = oy / r;
                const nz = oz / r;
                
                let disp = 0;
                if (isReasoning) {
                    disp = Math.sin(time * 18 + i) * 0.18;
                } else if (isJarvisSpeaking) {
                    disp = Math.sin(time * 30 + i) * 0.14;
                } else if (isListening) {
                    disp = (volume / 255) * 0.45 * (1.0 + Math.sin(time * 12 + i) * 0.35);
                } else {
                    disp = Math.sin(time * 2 + i) * 0.04;
                }
                
                pos[ix] = ox + nx * disp;
                pos[ix+1] = oy + ny * disp;
                pos[ix+2] = oz + nz * disp;
            }
            geometry.attributes.position.needsUpdate = true;
            renderer.render(scene, camera);
            
            // B. Full-Screen Waving Cyber-Grid Animations
            if (bgGridPoints && bgGridGeom) {
                const bgPosArr = bgGridGeom.attributes.position.array;
                let bgIdx = 0;
                for (let x = 0; x < bgGridWidth; x++) {
                    for (let z = 0; z < bgGridDepth; z++) {
                        const xFactor = x * 0.15 + time * 0.5;
                        const zFactor = z * 0.15 + time * 0.5;
                        bgPosArr[bgIdx * 3 + 1] = -2.5 + Math.sin(xFactor) * Math.cos(zFactor) * 0.45;
                        bgIdx++;
                    }
                }
                bgGridGeom.attributes.position.needsUpdate = true;
                bgRenderer.render(bgScene, bgCamera);
            }

            // C. Bouncing Waveform & Panel States Animation
            if (waveBars.length > 0) {
                const waveformContainer = document.getElementById("hud-waveform");
                
                // Set state class on container to sync colors
                if (waveformContainer) {
                    waveformContainer.className = "hud-waveform";
                    if (window.speechSynthesis && window.speechSynthesis.paused) {
                        waveformContainer.classList.add("muted");
                    } else if (isReasoning) {
                        waveformContainer.classList.add("reasoning");
                    } else if (isJarvisSpeaking) {
                        waveformContainer.classList.add("speaking");
                    } else if (isListening) {
                        waveformContainer.classList.add("listening");
                    }
                }
                
                // Toggle classes on panel and reactor-core to sync glowing colors
                const panels = document.querySelectorAll(".hud-panel");
                panels.forEach(p => {
                    p.classList.remove("listening", "speaking", "reasoning");
                    if (isReasoning) p.classList.add("reasoning");
                    else if (isJarvisSpeaking) p.classList.add("speaking");
                    else if (isListening) p.classList.add("listening");
                });

                const rWrapper = document.getElementById("reactor-core");
                if (rWrapper) {
                    rWrapper.classList.remove("listening", "speaking", "reasoning");
                    if (isReasoning) rWrapper.classList.add("reasoning");
                    else if (isJarvisSpeaking) rWrapper.classList.add("speaking");
                    else if (isListening) rWrapper.classList.add("listening");
                }

                // Animate bar heights procedurally
                waveBars.forEach((bar, idx) => {
                    let hVal = 3;
                    if (window.speechSynthesis && window.speechSynthesis.paused) {
                        hVal = 3; // flat muted
                    } else if (isReasoning) {
                        // unified swelling pulse
                        hVal = 4 + Math.sin(time * 6 + idx * 0.1) * 8;
                    } else if (isJarvisSpeaking) {
                        // random speech-like spikes
                        hVal = 4 + Math.random() * 22;
                    } else if (isListening) {
                        // fast vibration/rumble
                        hVal = 3 + Math.sin(time * 15 + idx * 0.8) * 6;
                    } else {
                        // idle breathing sine wave
                        hVal = 3 + Math.sin(time * 2 + idx * 0.3) * 6;
                    }
                    bar.style.height = `${Math.max(3, hVal)}px`;
                });
            }
        }
        
            animate3D();
        } catch (e) {
            console.error("Failed to initialize 3D scene (WebGL might not be supported/enabled):", e);
        }
    }
    
    // --- HUD Overlay & Waveform Ticks Generation ---
    function initHUDOverlay() {
        const ticksGroup = document.getElementById("hud-ticks");
        if (ticksGroup) {
            ticksGroup.innerHTML = "";
            const cx = 200, cy = 200;
            const rOut = 156;
            for (let deg = 0; deg < 360; deg += 10) {
                const rad = deg * Math.PI / 180;
                const rIn = (deg % 30 === 0) ? 145 : 150;
                const x1 = cx + rOut * Math.cos(rad);
                const y1 = cy + rOut * Math.sin(rad);
                const x2 = cx + rIn * Math.cos(rad);
                const y2 = cy + rIn * Math.sin(rad);
                
                const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
                line.setAttribute("x1", x1.toFixed(1));
                line.setAttribute("y1", y1.toFixed(1));
                line.setAttribute("x2", x2.toFixed(1));
                line.setAttribute("y2", y2.toFixed(1));
                ticksGroup.appendChild(line);
            }
        }
        
        const waveformContainer = document.getElementById("hud-waveform");
        if (waveformContainer) {
            waveformContainer.innerHTML = "";
            const barCount = 36;
            waveBars = [];
            for (let i = 0; i < barCount; i++) {
                const bar = document.createElement("div");
                bar.className = "hud-wave-bar";
                waveformContainer.appendChild(bar);
                waveBars.push(bar);
            }
        }
    }

    initHUDOverlay();
    setTimeout(init3DReactor, 500);

    // --- Voice HUD State Visualizer ---
    function updateVoiceHUD() {
        if (isReasoning) {
            reactorCore.classList.remove("listening", "speaking");
            reactorCore.classList.add("reasoning");
            voiceIndicator.classList.remove("listening", "speaking");
            voiceIndicator.classList.add("reasoning");
            voiceStatusText.textContent = "JARVIS REASONING...";
            voiceStatusText.style.color = "#9900ff";
        } else if (isJarvisSpeaking) {
            reactorCore.classList.remove("listening", "reasoning");
            reactorCore.classList.add("speaking");
            voiceIndicator.classList.remove("listening", "reasoning");
            voiceIndicator.classList.add("speaking");
            voiceStatusText.textContent = "JARVIS TRANSMITTING...";
            voiceStatusText.style.color = "#00f0ff";
        } else if (isListening) {
            reactorCore.classList.remove("speaking", "reasoning");
            reactorCore.classList.add("listening");
            voiceIndicator.classList.remove("speaking", "reasoning");
            voiceIndicator.classList.add("listening");
            voiceStatusText.textContent = "LISTENING FOR PROTOCOL...";
            voiceStatusText.style.color = "#ff6c00";
        } else {
            reactorCore.classList.remove("listening", "speaking", "reasoning");
            voiceIndicator.classList.remove("listening", "speaking", "reasoning");
            voiceStatusText.textContent = "CORE MONITORING - IDLE";
            voiceStatusText.style.color = "var(--hud-cyan)";
        }
    }

    // --- Speech Synthesis Helper ---
    function speak(text) {
        if (!text || !window.speechSynthesis) return;

        // Cancel existing speech
        window.speechSynthesis.cancel();

        // Clear speech recognition buffer
        speechBuffer = "";
        latestInterimTranscript = "";
        lastFinalizedIndex = -1;

        const cleanText = String(text).replace(/<[^>]*>/g, ''); // strip HTML if any
        const utterance = new SpeechSynthesisUtterance(cleanText);
        
        // Search for a British male voice or standard English voice
        let preferredVoice = voicesList.find(v => v.lang === 'en-GB' && v.name.toLowerCase().includes('male')) ||
                             voicesList.find(v => v.lang === 'en-GB') ||
                             voicesList.find(v => v.lang.startsWith('en')) ||
                             voicesList[0];
                             
        if (preferredVoice) {
            utterance.voice = preferredVoice;
        }
        
        utterance.rate = 1.05; // Sophisticated pacing
        utterance.pitch = 0.95; // Slightly deeper tone
        
        utterance.onstart = () => {
            isJarvisSpeaking = true;
            updateVoiceHUD();
            // Stop recognition while JARVIS is speaking to prevent self-looping
            if (recognition && isListening) {
                recognition.stop();
            }
        };

        utterance.onend = () => {
            isJarvisSpeaking = false;
            updateVoiceHUD();
            // Automatically resume listening if in continuous mode
            resumeListening();
        };

        utterance.onerror = () => {
            isJarvisSpeaking = false;
            updateVoiceHUD();
            resumeListening();
        };

        window.speechSynthesis.speak(utterance);
    }

    function resumeListening() {
        if (shouldBeListening && !isJarvisSpeaking && recognition) {
            try {
                recognition.start();
                console.log("[JARVIS Speech] Recognition restarted.");
            } catch (e) {
                console.log("Speech recognition auto-start deferred:", e);
            }
        }
    }

    // --- Media Player & Cancellation Protocols ---
    function showMediaPlayer(url) {
        const mediaPlayer = document.getElementById("media-player-container");
        const playerWrapper = document.getElementById("yt-player-wrapper");
        if (mediaPlayer && playerWrapper) {
            let targetUrl = url;
            if (url.includes("youtube.com/embed/") || url.includes("youtube-nocookie.com/embed/")) {
                const origin = window.location.origin;
                targetUrl = url + `&enablejsapi=1&origin=${encodeURIComponent(origin)}`;
            }
            playerWrapper.innerHTML = `
                <iframe src="${targetUrl}" 
                        allow="autoplay; encrypted-media" 
                        allowfullscreen>
                </iframe>
            `;
            mediaPlayer.classList.remove("hidden");
        }
    }

    function closeMediaPlayer() {
        const mediaPlayer = document.getElementById("media-player-container");
        const playerWrapper = document.getElementById("yt-player-wrapper");
        if (mediaPlayer) {
            mediaPlayer.classList.add("hidden");
        }
        if (playerWrapper) {
            playerWrapper.innerHTML = "";
        }
    }

    function cancelOngoingActions() {
        // Cancel Speech Synthesis
        if (window.speechSynthesis) {
            window.speechSynthesis.cancel();
        }
        isJarvisSpeaking = false;

        // Stop Listening
        if (recognition) {
            shouldBeListening = false;
            try { recognition.stop(); } catch (e) {}
        }
        isListening = false;
        isWakeWordTriggered = false;

        if (speechTimeout) {
            clearTimeout(speechTimeout);
        }
        speechBuffer = "";
        latestInterimTranscript = "";
        lastFinalizedIndex = -1;

        // Stop and close media playback
        closeMediaPlayer();

        // Reset HUD States
        isReasoning = false;
        updateVoiceHUD();
        
        // UI notification
        appendMessage("JARVIS", "All active protocols cancelled, Shiva.");
    }

    // --- UI Log Append ---
    function appendMessage(sender, text, type = "text", imageUrl = null) {
        const msgDiv = document.createElement("div");
        msgDiv.className = `message ${sender.toLowerCase()}`;
        
        const now = new Date();
        const timeStr = now.toTimeString().split(' ')[0].substring(0, 5);
        
        let headerIcon = sender === "JARVIS" ? '<i class="fa-solid fa-robot"></i>' : '<i class="fa-solid fa-user"></i>';
        
        let contentHtml = `<div class="msg-content">${text ?? ""}</div>`;
        if (type === "image" && imageUrl) {
            const safeUrl = String(imageUrl).replace(/'/g, "\\'");
            contentHtml = `
                <div class="msg-content">${text ?? ""}</div>
                <img class="chat-screenshot" src="${imageUrl}" alt="Captured Screen" onclick="window.open('${safeUrl}', '_blank')">
            `;
        }

        msgDiv.innerHTML = `
            <div class="msg-header">
                <span class="sender">${headerIcon} ${sender}</span>
                <span class="time">${timeStr}</span>
            </div>
            ${contentHtml}
        `;
        
        chatHistory.appendChild(msgDiv);
        chatHistory.scrollTop = chatHistory.scrollHeight;
    }

    // --- System Stats Update ---
    function updateStats() {
        fetch('/api/stats?client_id=' + clientId)
            .then(res => res.json())
            .then(data => {
                // CPU Gauge (dasharray = 251.2)
                const cpuOffset = 251.2 - (251.2 * data.cpu_usage) / 100;
                cpuGauge.style.strokeDashoffset = cpuOffset;
                cpuVal.textContent = Math.round(data.cpu_usage);

                // RAM Gauge
                const ramOffset = 251.2 - (251.2 * data.ram_usage) / 100;
                ramGauge.style.strokeDashoffset = ramOffset;
                ramVal.textContent = Math.round(data.ram_usage);
                ramUsed.textContent = data.ram_used;
                if (ramTotal) ramTotal.textContent = data.ram_total;

                // Disk capacity bar
                diskBar.style.width = `${data.disk_usage}%`;
                diskVal.textContent = Math.round(data.disk_usage);
                diskFree.textContent = data.disk_free;
                if (diskTotal) diskTotal.textContent = data.disk_total;

                // Meta Info
                osVal.textContent = data.os;
                uptimeVal.textContent = data.uptime;
                
                // Battery
                if (data.battery_percent !== null) {
                    const statusStr = data.battery_plugged ? "Charging" : "Discharging";
                    batteryVal.textContent = `${data.battery_percent}% (${statusStr})`;
                } else {
                    batteryVal.textContent = "100% (AC Direct)";
                }

                // Handle background task alerts (e.g. timers)
                if (data.notifications && data.notifications.length > 0) {
                    data.notifications.forEach(notif => {
                        if (notif.type === "speak") {
                            appendMessage("JARVIS", notif.text);
                            speak(notif.text);
                        }
                    });
                }
            })
            .catch(err => {
                console.error("Failed to fetch diagnostics:", err);
            });
    }

    // --- Send Command Protocol ---
    function sendCommand(cmdText) {
        if (!cmdText) return;

        appendMessage("USER", cmdText);
        console.log("[JARVIS CMD SEND]", cmdText);
        
        isReasoning = true;
        updateVoiceHUD();
        
        fetch('/api/command', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ command: cmdText })
        })
        .then(res => res.json())
        .then(data => {
            isReasoning = false;
            updateVoiceHUD();
            if (data.status === "error") {
                playErrorSound();
                appendMessage("JARVIS", data.reply);
                speak(data.reply);
            } else {
                playListenSuccessSound();
                appendMessage("JARVIS", data.reply, data.type, data.image_url);
                speak(data.reply);
                
                // Process specific actions in the frontend
                if (data.action_taken === "cancel") {
                    cancelOngoingActions();
                } else if (data.action_taken === "youtube_play" && data.open_url) {
                    showMediaPlayer(data.open_url);
                }
            }
        })
        .catch(err => {
            isReasoning = false;
            updateVoiceHUD();
            playErrorSound();
            const errMsg = "Apologies, Shiva. Communication core encountered an error.";
            appendMessage("JARVIS", errMsg);
            speak(errMsg);
            console.error(err);
        });
    }

    // Speech Recognition buffers and debouncing timers
    let speechBuffer = "";
    let latestInterimTranscript = "";
    let lastFinalizedIndex = -1;
    let speechTimeout = null;

    function findWakeWord(text) {
        const lower = text.toLowerCase();
        const jarvisIdx = lower.indexOf("jarvis");
        const wakeupIdx = lower.indexOf("wake up");
        if (jarvisIdx !== -1 && (wakeupIdx === -1 || jarvisIdx < wakeupIdx)) {
            return { idx: jarvisIdx, length: 6 };
        }
        if (wakeupIdx !== -1) {
            return { idx: wakeupIdx, length: 7 };
        }
        return null;
    }

    function extractActiveCommand(text) {
        const wake = findWakeWord(text);
        const sliced = wake ? text.substring(wake.idx + wake.length) : text;
        return sliced.replace(/jarvis/gi, '').replace(/wake up/gi, '').trim();
    }

    // --- Web Speech API (Speech Recognition) ---
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRecognition) {
        recognition = new SpeechRecognition();
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.lang = 'en-US';

        recognition.onstart = () => {
            isSpeechRecognitionActive = true;
            isListening = isWakeWordTriggered;
            updateVoiceHUD();
            if (isWakeWordTriggered) {
                transcriptPreview.textContent = "Listening for command...";
            } else {
                transcriptPreview.textContent = "Monitoring for wake word...";
            }
            lastFinalizedIndex = -1;
            latestInterimTranscript = "";
        };

        recognition.onerror = (e) => {
            if (e.error === "not-allowed") {
                const warnMsg = "Microphone access is blocked, Shiva. Please click the lock icon in your browser address bar and change Microphone to 'Allow' to authorize voice input.";
                appendMessage("JARVIS", warnMsg);
                speak(warnMsg);
                shouldBeListening = false;
            } else if (e.error !== "no-speech") {
                console.error("Speech recognition error:", e);
                playErrorSound();
                transcriptPreview.textContent = "Voice transcription aborted.";
            } else {
                transcriptPreview.textContent = "Listening...";
            }
            isListening = false;
            isWakeWordTriggered = false;
            updateVoiceHUD();
        };

        recognition.onend = () => {
            isSpeechRecognitionActive = false;
            console.log("[JARVIS Speech] onend fired. shouldBeListening=", shouldBeListening, "isWakeWordTriggered=", isWakeWordTriggered, "buffer=", speechBuffer);
            if (!shouldBeListening) {
                isListening = false;
                isWakeWordTriggered = false;
                updateVoiceHUD();
            }
            // Immediately restart unless JARVIS is speaking or reasoning
            if (shouldBeListening && !isJarvisSpeaking && !isReasoning && recognition) {
                setTimeout(() => {
                    try {
                        recognition.start();
                        console.log("[JARVIS Speech] Immediate restart after onend.");
                    } catch (e) {
                        console.log("[JARVIS Speech] Restart deferred, will retry:", e);
                    }
                }, 50);
            }
        };

        recognition.onresult = (event) => {
            let newFinalText = "";
            let interimTranscript = "";

            for (let i = 0; i < event.results.length; ++i) {
                if (event.results[i].isFinal) {
                    if (i > lastFinalizedIndex) {
                        newFinalText += event.results[i][0].transcript;
                        lastFinalizedIndex = i;
                    }
                } else {
                    interimTranscript += event.results[i][0].transcript;
                }
            }

            // Append only newly finalized results to speechBuffer
            if (newFinalText) {
                speechBuffer = (speechBuffer + " " + newFinalText).trim();
            }
            latestInterimTranscript = interimTranscript.trim();

            const currentSpoken = (speechBuffer + " " + latestInterimTranscript).trim();

            if (!isWakeWordTriggered) {
                const wake = findWakeWord(currentSpoken);
                if (wake) {
                    isWakeWordTriggered = true;
                    isListening = true;
                    updateVoiceHUD();
                    playListenStartSound();

                    // Discard any finalized pre-wake noise without skipping unfinalized result indices
                    const wakeInBuffer = findWakeWord(speechBuffer);
                    speechBuffer = wakeInBuffer
                        ? speechBuffer.substring(wakeInBuffer.idx + wakeInBuffer.length).trim()
                        : "";

                    const activeCmd = extractActiveCommand(currentSpoken);
                    transcriptPreview.textContent = `[Active] "${activeCmd || 'Listening...'}"`;
                } else {
                    transcriptPreview.textContent = `[Monitoring] "${currentSpoken}"`;
                    speechBuffer = "";
                    return; // Don't trigger silence timer
                }
            } else {
                const currentCommand = extractActiveCommand(currentSpoken);
                transcriptPreview.textContent = `[Active] "${currentCommand || 'Listening...'}"`;
            }

            // Debounce command transmission: wait for 3.0 seconds of silence after user stops speaking
            if (speechTimeout) clearTimeout(speechTimeout);
            
            speechTimeout = setTimeout(() => {
                const combined = (speechBuffer + " " + latestInterimTranscript).trim();
                const commandToSend = extractActiveCommand(combined);
                if (commandToSend) {
                    sendCommand(commandToSend);
                    speechBuffer = "";
                    latestInterimTranscript = "";
                    lastFinalizedIndex = -1;
                    isWakeWordTriggered = false;
                    isListening = false;
                    updateVoiceHUD();
                    recognition.stop();
                } else if (isWakeWordTriggered) {
                    // User said wake word but didn't say any command yet
                    speak("At your service, Shiva.");
                    speechBuffer = "";
                    latestInterimTranscript = "";
                    lastFinalizedIndex = -1;
                    recognition.stop();
                }
            }, 3000); // 3.0 seconds of silence
        };

        // Self-healing check: ensure microphone stays active if it should be listening
        setInterval(() => {
            if (shouldBeListening && !isJarvisSpeaking && !isReasoning && !isSpeechRecognitionActive) {
                try {
                    recognition.start();
                    console.log("[JARVIS Speech] Self-healing loop restarted speech recognition.");
                } catch (e) {
                    // Ignore transient start errors
                }
            }
        }, 1000);
    } else {
        transcriptPreview.textContent = "Speech recognition unsupported in this browser.";
    }

    // --- Event Listeners ---
    
    // Core Initialization Event
    btnInitialize.addEventListener("click", () => {
        playStartupSound();
        initAudioReactivity();
        
        initOverlay.style.opacity = 0;
        setTimeout(() => {
            initOverlay.style.display = "none";
            hudContainer.classList.remove("hidden");
            
            // Activate continuous hands-free voice loop
            shouldBeListening = true;
            
            // Introduce JARVIS
            setTimeout(() => {
                const welcomeMsg = "JARVIS. I am Shiva's personalised AI for doing his works.";
                speak(welcomeMsg);
            }, 600);
            
            updateStats();
            statsInterval = setInterval(updateStats, 2000);
        }, 1000);
    });

    // Arc Reactor Click toggles continuous listening
    reactorCore.addEventListener("click", () => {
        if (!recognition) {
            speak("Speech recognition is unavailable in this browser environment, Shiva. Please type your query.");
            return;
        }
        playClickSound();
        if (shouldBeListening) {
            shouldBeListening = false;
            recognition.stop();
            speak("Voice interface disabled. Standby mode active, Shiva.");
        } else {
            shouldBeListening = true;
            speak("Hands-free system control initialized, Shiva. I am listening.");
        }
    });
 
    // Manual Listening Mode Button
    const btnStartListening = document.getElementById("btn-start-listening");
    if (btnStartListening) {
        btnStartListening.addEventListener("click", () => {
            if (!recognition) {
                speak("Speech recognition is unavailable in this browser environment, Shiva. Please type your query.");
                return;
            }
            playClickSound();
            if (!shouldBeListening) {
                shouldBeListening = true;
                speechBuffer = "";
                latestInterimTranscript = "";
                lastFinalizedIndex = -1;
                speak("Hands-free system control initialized, Shiva. I am listening.");
            }
        });
    }

    // Manual Idle Mode Button
    const btnStopListening = document.getElementById("btn-stop-listening");
    if (btnStopListening) {
        btnStopListening.addEventListener("click", () => {
            if (!recognition) return;
            playClickSound();
            if (shouldBeListening) {
                shouldBeListening = false;
                isWakeWordTriggered = false;
                speechBuffer = "";
                latestInterimTranscript = "";
                lastFinalizedIndex = -1;
                try { recognition.stop(); } catch (e) {}
                speak("Voice interface disabled. Standby mode active, Shiva.");
            }
        });
    }

    // Keyboard Form Submit
    commandForm.addEventListener("submit", (e) => {
        e.preventDefault();
        const cmd = cmdInput.value.trim();
        if (!cmd) return;
        
        playClickSound();
        sendCommand(cmd);
        cmdInput.value = "";
    });

    // Input Cancel button click
    if (btnInputCancel) {
        btnInputCancel.addEventListener("click", () => {
            playClickSound();
            cancelOngoingActions();
        });
    }

    // --- Settings Modal Configuration Logic ---
    const btnSettings = document.getElementById("btn-settings");
    const settingsModal = document.getElementById("settings-modal");
    const btnCloseSettings = document.getElementById("btn-close-settings");
    const btnSaveSettings = document.getElementById("btn-save-settings");
    const btnClearSettings = document.getElementById("btn-clear-settings");
    const inputApiKey = document.getElementById("input-api-key");
    const keyStatusBadge = document.getElementById("key-status-badge");
    const settingsMessage = document.getElementById("settings-message");
    const btnToggleKeyVisibility = document.getElementById("btn-toggle-key-visibility");

    function updateKeyStatusBadge(status, maskedKey, ollamaStatus, ollamaModel) {
        if (status === "Active") {
            keyStatusBadge.textContent = `CORE ACTIVE (${maskedKey})`;
            keyStatusBadge.className = "badge badge-active";
            inputApiKey.placeholder = "Key Configured (enter new key to replace)...";
        } else if (ollamaStatus === "Active") {
            keyStatusBadge.textContent = `LOCAL OLLAMA ACTIVE (${ollamaModel})`;
            keyStatusBadge.className = "badge badge-active";
            inputApiKey.placeholder = "Enter Gemini API Key (starts with AIzaSy)...";
        } else {
            keyStatusBadge.textContent = "OFFLINE STANDBY";
            keyStatusBadge.className = "badge badge-offline";
            inputApiKey.placeholder = "Enter Gemini API Key (starts with AIzaSy)...";
        }
    }

    function checkKeyStatus() {
        fetch('/api/config')
            .then(res => res.json())
            .then(data => {
                updateKeyStatusBadge(data.status, data.key, data.ollama_status, data.ollama_model);
            })
            .catch(err => console.error("Error fetching config status:", err));
    }

    // Initial check
    checkKeyStatus();

    // Toggle password/text visibility
    btnToggleKeyVisibility.addEventListener("click", () => {
        if (inputApiKey.type === "password") {
            inputApiKey.type = "text";
            btnToggleKeyVisibility.innerHTML = '<i class="fa-solid fa-eye-slash"></i>';
        } else {
            inputApiKey.type = "password";
            btnToggleKeyVisibility.innerHTML = '<i class="fa-solid fa-eye"></i>';
        }
    });

    btnSettings.addEventListener("click", () => {
        playClickSound();
        settingsMessage.textContent = "";
        settingsMessage.className = "settings-message";
        inputApiKey.value = "";
        checkKeyStatus();
        settingsModal.classList.remove("hidden");
    });

    btnCloseSettings.addEventListener("click", () => {
        playClickSound();
        settingsModal.classList.add("hidden");
    });

    // Close on clicking overlay background
    settingsModal.addEventListener("click", (e) => {
        if (e.target === settingsModal) {
            playClickSound();
            settingsModal.classList.add("hidden");
        }
    });

    btnSaveSettings.addEventListener("click", () => {
        const newKey = inputApiKey.value.trim();
        if (!newKey) {
            settingsMessage.textContent = "Please enter a valid key first, Shiva.";
            settingsMessage.className = "settings-message error";
            playErrorSound();
            return;
        }

        settingsMessage.textContent = "Syncing intelligence core...";
        settingsMessage.className = "settings-message success";
        
        fetch('/api/config', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ api_key: newKey })
        })
        .then(res => res.json())
        .then(data => {
            if (data.status === "success") {
                playListenSuccessSound();
                settingsMessage.textContent = data.message;
                settingsMessage.className = "settings-message success";
                checkKeyStatus();
                setTimeout(() => {
                    settingsModal.classList.add("hidden");
                }, 1500);
            } else {
                playErrorSound();
                settingsMessage.textContent = data.message;
                settingsMessage.className = "settings-message error";
            }
        })
        .catch(err => {
            playErrorSound();
            settingsMessage.textContent = "Configuration synchronization failed.";
            settingsMessage.className = "settings-message error";
            console.error(err);
        });
    });

    btnClearSettings.addEventListener("click", () => {
        playClickSound();
        settingsMessage.textContent = "Clearing API key...";
        settingsMessage.className = "settings-message success";
        
        fetch('/api/config', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ api_key: "" })
        })
        .then(res => res.json())
        .then(data => {
            if (data.status === "success") {
                playListenSuccessSound();
                settingsMessage.textContent = data.message;
                settingsMessage.className = "settings-message success";
                checkKeyStatus();
                setTimeout(() => {
                    settingsModal.classList.add("hidden");
                }, 1500);
            } else {
                playErrorSound();
                settingsMessage.textContent = data.message;
                settingsMessage.className = "settings-message error";
            }
        })
        .catch(err => {
            playErrorSound();
            settingsMessage.textContent = "Failed to clear key.";
            settingsMessage.className = "settings-message error";
            console.error(err);
        });
    });

    // Close Media Player Button Click
    const btnCloseMedia = document.getElementById("btn-close-media");
    if (btnCloseMedia) {
        btnCloseMedia.addEventListener("click", () => {
            playClickSound();
            closeMediaPlayer();
        });
    }

    // Shortcut Panels Click
    shortcutButtons.forEach(btn => {
        btn.addEventListener("click", () => {
            const cmd = btn.getAttribute("data-cmd");
            playClickSound();
            if (cmd === "cancel") {
                cancelOngoingActions();
            } else {
                sendCommand(cmd);
            }
        });
    });
});
