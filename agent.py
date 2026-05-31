import asyncio
import logging
import warnings
warnings.filterwarnings("ignore", message=".*HMAC key.*")

from dotenv import load_dotenv
from livekit.agents import Agent, AgentSession, JobContext, WorkerOptions, cli, AutoSubscribe
from livekit.agents.voice.room_io import RoomOptions, AudioInputOptions
from livekit.plugins import deepgram, openai, silero

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("voicebot")


def prewarm(proc):
    proc.userdata["vad"] = silero.VAD.load()
    proc.userdata["tts"] = openai.TTS(voice="alloy")
    logger.info("VAD + OpenAI TTS pre-warmed")


async def entrypoint(ctx: JobContext):
    logger.info(f"Job started — room: {ctx.room.name}")

    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)
    logger.info(f"Connected — participants: {len(ctx.room.remote_participants)}")

    greeted = False

    def _greet():
        nonlocal greeted
        if greeted:
            return
        greeted = True
        logger.info("Greeting participant...")
        session.generate_reply(
            instructions="Greet the user warmly and ask how you can help."
        )

    session = AgentSession(
        vad=ctx.proc.userdata["vad"],
        stt=deepgram.STT(model="nova-3", language="multi"),
        llm=openai.LLM(model="gpt-4o"),
        tts=ctx.proc.userdata["tts"],
    )

    @session.on("user_input_transcribed")
    def on_user_input(ev):
        if getattr(ev, "is_final", True):
            logger.info(f">>> STT heard: {ev.transcript}")

    @session.on("agent_state_changed")
    def on_agent_state(ev):
        logger.info(f"Agent state: {ev.old_state} -> {ev.new_state}")
        # Greet when session enters listening state and participant is present.
        # Covers: participant joined before session.start() completed.
        if ev.new_state == "listening" and ctx.room.remote_participants:
            asyncio.get_running_loop().call_later(0.5, _greet)

    @session.on("close")
    def on_close(ev):
        logger.info(f"Session closed: reason={ev.reason}")

    # Register BEFORE session.start() to catch participant joining during startup.
    @ctx.room.on("participant_connected")
    def on_participant_connected(participant):
        logger.info(f"Participant joined: {participant.identity}")
        # Small delay so RoomIO's _init_task can call set_participant first,
        # linking the audio stream before we trigger the greeting.
        asyncio.get_running_loop().call_later(0.5, _greet)

    await session.start(
        room=ctx.room,
        agent=Agent(
            instructions=(
                "You are a helpful and friendly voice assistant that is fluent "
                "in both Hindi and English. Always reply in the same language "
                "the user speaks in: if they speak Hindi, respond in Hindi; if "
                "they speak English, respond in English. If they mix both "
                "(Hinglish), you may mix naturally too. "
                "Keep responses concise since they will be spoken aloud. "
                "Avoid markdown or bullet points."
            )
        ),
    )

    # Fallback: participant was already in room before session.start().
    if ctx.room.remote_participants and not greeted:
        asyncio.get_running_loop().call_later(0.5, _greet)


if __name__ == "__main__":
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint,
            prewarm_fnc=prewarm,
            num_idle_processes=2,
        )
    )
