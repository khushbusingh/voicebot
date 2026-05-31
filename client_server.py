"""
Simple local web client for the voicebot.
Run this, then open http://localhost:8080 in your browser.
"""
import os
import uuid
import warnings
warnings.filterwarnings("ignore", message=".*HMAC key.*")
import webbrowser
from dotenv import load_dotenv
from aiohttp import web
from livekit.api import AccessToken, VideoGrants

load_dotenv()

LIVEKIT_URL = os.getenv("LIVEKIT_URL", "ws://localhost:7880")
API_KEY = os.getenv("LIVEKIT_API_KEY", "devkey")
API_SECRET = os.getenv("LIVEKIT_API_SECRET", "secret")


async def get_token(request):
    # A unique room name per connection ensures a fresh agent job is dispatched
    # every time the user connects (or reconnects after a disconnect).
    room_name = f"voicebot-{uuid.uuid4().hex[:8]}"
    token = AccessToken(api_key=API_KEY, api_secret=API_SECRET)
    token.with_identity("user-1").with_name("User")
    token.with_grants(VideoGrants(room_join=True, room=room_name))
    jwt = token.to_jwt()
    return web.json_response({"token": jwt, "url": LIVEKIT_URL})


async def index(request):
    html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Voicebot Client</title>
  <script src="https://cdn.jsdelivr.net/npm/livekit-client/dist/livekit-client.umd.min.js"></script>
  <style>
    body { font-family: sans-serif; display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100vh; margin: 0; background: #111; color: #eee; }
    h1 { margin-bottom: 8px; }
    p { color: #aaa; margin-bottom: 24px; }
    button { padding: 14px 32px; font-size: 16px; border: none; border-radius: 8px; cursor: pointer; margin: 8px; }
    #connectBtn { background: #4ade80; color: #000; }
    #disconnectBtn { background: #f87171; color: #000; display: none; }
    #status { margin-top: 20px; font-size: 14px; color: #aaa; }
    #orb { width: 80px; height: 80px; border-radius: 50%; background: #333; margin: 20px; transition: all 0.2s; }
    #orb.speaking { background: #4ade80; box-shadow: 0 0 30px #4ade80; }
    #orb.listening { background: #60a5fa; box-shadow: 0 0 30px #60a5fa; }
  </style>
</head>
<body>
  <h1>🎙️ Voicebot</h1>
  <p>Powered by LiveKit + GPT-4o + Deepgram</p>
  <div id="orb"></div>
  <div>
    <button id="connectBtn" onclick="connect()">Connect & Talk</button>
    <button id="disconnectBtn" onclick="disconnect()">Disconnect</button>
  </div>
  <div id="status">Click Connect to start</div>
  <pre id="debug" style="margin-top:20px;max-width:600px;width:90%;height:180px;overflow:auto;background:#000;color:#0f0;font-size:12px;padding:8px;border-radius:6px;text-align:left;"></pre>

  <script>
    let room = null;

    function dbg(msg) {
      const el = document.getElementById('debug');
      el.textContent += new Date().toLocaleTimeString() + '  ' + msg + '\\n';
      el.scrollTop = el.scrollHeight;
      console.log('[voicebot]', msg);
    }

    async function connect() {
      dbg('Fetching token...');
      const res = await fetch('/token');
      const { token, url } = await res.json();

      room = new LivekitClient.Room();

      room.on(LivekitClient.RoomEvent.TrackSubscribed, (track) => {
        dbg('TrackSubscribed: kind=' + track.kind);
        if (track.kind === 'audio') {
          const audioEl = track.attach();
          audioEl.autoplay = true;
          audioEl.playsInline = true;
          audioEl.volume = 1.0;
          document.body.appendChild(audioEl);
          dbg('audio element attached; muted=' + audioEl.muted + ' volume=' + audioEl.volume);

          audioEl.play()
            .then(() => dbg('audioEl.play() OK'))
            .catch(err => dbg('audioEl.play() FAILED: ' + err.name + ' - ' + err.message));

          audioEl.onplaying = () => dbg('audio is PLAYING');
          setStatus('🟢 Bot is speaking...', 'speaking');

          // Measure actual audio level of the incoming bot track.
          // If level stays 0, the stream is silent (TTS problem).
          // If level > 0 but you hear nothing, it's an OS/output-device problem.
          try {
            const ac = new (window.AudioContext || window.webkitAudioContext)();
            const src = ac.createMediaStreamSource(new MediaStream([track.mediaStreamTrack]));
            const analyser = ac.createAnalyser();
            analyser.fftSize = 512;
            src.connect(analyser);
            const data = new Uint8Array(analyser.frequencyBinCount);
            let peak = 0;
            const meter = setInterval(() => {
              analyser.getByteTimeDomainData(data);
              let max = 0;
              for (const v of data) max = Math.max(max, Math.abs(v - 128));
              if (max > peak) {
                peak = max;
                dbg('bot audio level (peak so far): ' + peak + '/128');
              }
            }, 200);
            setTimeout(() => { clearInterval(meter); dbg('FINAL peak level: ' + peak + '/128 (0 = silent stream)'); }, 8000);
          } catch (e) {
            dbg('level meter error: ' + e.message);
          }
        }
      });

      // If the browser blocks autoplay, show a prompt to click and unlock audio.
      room.on(LivekitClient.RoomEvent.AudioPlaybackStatusChanged, () => {
        dbg('AudioPlaybackStatusChanged: canPlaybackAudio=' + room.canPlaybackAudio);
        if (!room.canPlaybackAudio) {
          setStatus('🔇 Click anywhere to enable bot audio', '');
        }
      });

      room.on(LivekitClient.RoomEvent.TrackUnsubscribed, (track) => {
        track.detach();
        setStatus('🎤 Listening...', 'listening');
      });

      room.on(LivekitClient.RoomEvent.Disconnected, () => {
        setStatus('Disconnected', '');
        document.getElementById('connectBtn').style.display = 'inline-block';
        document.getElementById('disconnectBtn').style.display = 'none';
      });

      await room.connect(url, token, { autoSubscribe: true });
      dbg('Connected to room. canPlaybackAudio=' + room.canPlaybackAudio);

      // Unlock audio playback within the user-gesture (Connect click) context.
      // Without this, browser autoplay policy silently blocks the bot's voice.
      try {
        await room.startAudio();
        dbg('startAudio() OK. canPlaybackAudio=' + room.canPlaybackAudio);
      } catch (err) {
        dbg('startAudio() FAILED: ' + err.message);
      }

      // setMicrophoneEnabled is the canonical way to publish the mic — it
      // always tags the track as SOURCE_MICROPHONE, which the agent requires.
      // (Manual createLocalAudioTrack + publishTrack can leave source UNKNOWN.)
      await room.localParticipant.setMicrophoneEnabled(true);

      document.getElementById('connectBtn').style.display = 'none';
      document.getElementById('disconnectBtn').style.display = 'inline-block';
      setStatus('🎤 Listening... Speak now!', 'listening');
    }

    async function disconnect() {
      if (room) await room.disconnect();
      room = null;
    }

    function setStatus(msg, orbClass) {
      document.getElementById('status').textContent = msg;
      document.getElementById('orb').className = orbClass;
    }

    // Fallback: any click on the page re-attempts to unlock blocked audio.
    document.addEventListener('click', () => {
      if (room && !room.canPlaybackAudio) {
        room.startAudio().then(() => setStatus('🎤 Listening...', 'listening'));
      }
    });
  </script>
</body>
</html>"""
    return web.Response(text=html, content_type="text/html")


app = web.Application()
app.router.add_get("/", index)
app.router.add_get("/token", get_token)

if __name__ == "__main__":
    print("Opening browser at http://localhost:8080 ...")
    webbrowser.open("http://localhost:8080")
    web.run_app(app, port=8080, print=None)
